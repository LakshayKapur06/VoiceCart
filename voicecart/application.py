"""Deterministic search/clarify/select/add orchestration; models never own actions."""

from __future__ import annotations

import re
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Protocol

import psycopg

from voicecart.audio import Transcript, TranscriptKind
from voicecart.cart import AddCommand, CartError, CartService, OutcomeUnknown, Receipt
from voicecart.catalogue import Catalogue
from voicecart.contracts import StageProviders
from voicecart.database import Database, DatabaseUnavailable
from voicecart.domain import (
    HardConstraints,
    RetrievalRoute,
    SearchRequest,
    SearchStatus,
)
from voicecart.local_http import LocalServiceError
from voicecart.nlu import (
    Intent,
    InterpretationError,
    SearchClarification,
    numbered_add,
    structured_demo_search,
)
from voicecart.search import PostgresCatalogue
from voicecart.sessions import ResultList, SessionError, SessionStore
from voicecart.telemetry import timed

UNVERIFIED_INSTRUCTIONS = frozenset(
    (
        "outcome_unknown",
        "outcome_pending",
        "request_pending",
        "busy",
        "database_unavailable",
    )
)
# Longer than the maximum configured 120-second provider deadline. A crashed
# worker cannot keep a registered instruction pending for the entire session.
REQUEST_LEASE = timedelta(seconds=150)


def display_text(value: str, limit: int = 180) -> str:
    # Catalogue/user text must not inject terminal controls or fake status lines.
    return re.sub(
        r"\s+",
        " ",
        "".join(character for character in value if character.isprintable()),
    ).strip()[:limit]


def money_text(amount: int, currency: str) -> str:
    if currency == "INR":
        rupees, paise = divmod(amount, 100)
        return f"{rupees} rupees" + (f" and {paise} paise" if paise else "")
    return f"{amount} minor units {currency}"


class Interpreter(Protocol):
    def interpret(
        self, transcript: str, vocabulary: dict[str, dict[str, str]]
    ) -> Intent: ...


@dataclass(frozen=True)
class Response:
    code: str
    text: str
    session_id: str
    turn_id: str
    listing: ResultList | None = None
    operation_id: str | None = None
    receipt: Receipt | None = None
    search_choices: tuple[tuple[str, str], ...] = ()


class ShoppingApplication:
    def __init__(
        self,
        database: Database,
        interpreter: Interpreter | None,
        catalogue: Catalogue | None = None,
        *,
        source=None,
        cart=None,
        sessions=None,
        demo_grammar=False,
    ):
        self.database = database
        self.providers = StageProviders()
        self.interpreter = interpreter
        self.demo_grammar = demo_grammar
        self.catalogue = catalogue or PostgresCatalogue(database)
        self.source = source or database
        self.sessions = sessions or SessionStore(database)
        self.cart = cart or CartService(database)
        from voicecart.request_recovery import RequestRecovery

        self.requests = RequestRecovery(database, self.sessions)
        self._last: dict[str, Response] = {}
        self._events: dict[str, threading.Event] = {}
        self._turns: dict[str, str] = {}
        self._captures: dict[str, threading.Event] = {}
        self._guard = threading.RLock()

    def begin(self, session_id: str) -> str:
        with self._guard:
            if capture := self._captures.pop(session_id, None):
                capture.set()
            previous = self._events.get(session_id)
            if previous:
                previous.set()
            turn = self.sessions.begin_turn(session_id)
            self._events[session_id] = threading.Event()
            self._turns[session_id] = turn
            return turn

    @contextmanager
    def capture(self, session_id: str):
        """A transcript draft has its own lifetime and never replaces a shopping turn."""
        event = threading.Event()
        with self._guard:
            if previous := self._captures.get(session_id):
                previous.set()
            self._captures[session_id] = event
        try:
            yield str(uuid.uuid4()), event
        finally:
            with self._guard:
                if self._captures.get(session_id) is event:
                    del self._captures[session_id]

    def forget(self, session_id: str) -> None:
        """Release in-memory response/context when a session ends or expires."""
        with self._guard:
            if capture := self._captures.pop(session_id, None):
                capture.set()
            if event := self._events.pop(session_id, None):
                event.set()
            self._turns.pop(session_id, None)
            self._last.pop(session_id, None)

    def remember(self, response: Response) -> Response:
        with self._guard:
            if (
                response.text
                and response.code not in ("cancelled", "busy", "partial")
                and (
                    not response.turn_id
                    or self._turns.get(response.session_id) == response.turn_id
                )
            ):
                self._last[response.session_id] = response
        if response.text and response.code not in ("cancelled", "busy", "partial"):
            from psycopg.types.json import Jsonb

            from voicecart.request_recovery import json_response

            try:
                with self.database.connect() as connection:
                    connection.execute(
                        "UPDATE sessions SET last_response=%s WHERE session_id=%s AND (%s='' OR active_turn::text=%s)",
                        (
                            Jsonb(json_response(response)),
                            response.session_id,
                            response.turn_id,
                            response.turn_id,
                        ),
                    )
            except (DatabaseUnavailable, psycopg.Error):
                # Losing presentation storage cannot turn a committed cart write
                # into a failure. Its immutable receipt remains authoritative.
                pass
        return response

    def cancellation_event(self, session_id: str, turn_id: str) -> threading.Event:
        with self._guard:
            if self._turns.get(session_id) == turn_id:
                return self._events[session_id]
        event = threading.Event()
        event.set()
        return event

    def error(self, session_id: str, turn_id: str, code: str, text: str) -> Response:
        with self._guard:
            if turn_id and self._turns.get(session_id) != turn_id:
                return Response("cancelled", "", session_id, turn_id)
        return self.remember(Response(code, text, session_id, turn_id))

    def repeat(self, session_id: str) -> Response:
        from voicecart.request_recovery import decode_response

        try:
            with self.database.connect() as connection:
                row = self.sessions.require(connection, session_id)
                if row.get("last_response"):
                    return decode_response(row["last_response"])
        except (DatabaseUnavailable, psycopg.Error):
            pass
        with self._guard:
            previous = self._last.get(session_id)
        if previous is None:
            return Response(
                "nothing_to_repeat",
                "There is no response to repeat yet.",
                session_id,
                "",
            )
        return previous  # No inference, search or cart dispatch.

    def cancel(self, session_id: str) -> Response:
        with self._guard:
            if capture := self._captures.pop(session_id, None):
                capture.set()
            if event := self._events.get(session_id):
                event.set()
            self._turns.pop(session_id, None)
        self.sessions.cancel(session_id)
        return Response(
            "cancelled",
            "Stopped. Any already committed cart add remains committed.",
            session_id,
            "",
        )

    def text(self, session_id: str, text: str) -> Response:
        control = text.strip().casefold()
        if control in ("stop", "cancel", "/stop"):
            return self.cancel(session_id)
        if control in ("repeat", "repeat that", "/repeat"):
            return self.repeat(session_id)
        listing = self.sessions.current_list(session_id)
        turn = self.begin(session_id)
        return self.final(
            session_id, Transcript(TranscriptKind.FINAL, text, turn), list_id=listing
        )

    def confirmed_receipt(
        self, session_id: str, turn_id: str, receipt: Receipt, *, operation_id=None
    ) -> Response:
        if (
            not isinstance(receipt, Receipt)
            or receipt.session_id != session_id
            or receipt.turn_id != turn_id
            or (operation_id is not None and receipt.operation_id != operation_id)
        ):
            raise OutcomeUnknown()
        text = (
            f"Added {receipt.added_quantity} of {display_text(receipt.product_name)} to your local cart for "
            f"{money_text(receipt.line_price_minor, receipt.currency)}. "
            f"Quantity after this operation was {receipt.resulting_quantity}. This does not reserve stock."
        )
        return self.remember(
            Response(
                "added",
                text,
                session_id,
                turn_id,
                operation_id=receipt.operation_id,
                receipt=receipt,
            )
        )

    def instruction(
        self, session_id: str, request_id: str, turn_id: str, text: str, *, list_id=None
    ) -> Response:
        """Handle one browser instruction, keeping its identity across lost replies.

        Registration commits before inference starts. A duplicate request reads
        the old outcome rather than asking a model to perform the action again.
        """
        from voicecart.request_recovery import RequestTurnCancelled

        try:
            fresh, record = self.requests.register(
                session_id, request_id, turn_id, text, list_id=list_id
            )
        except RequestTurnCancelled:
            return Response("cancelled", "", session_id, turn_id)
        if not fresh:
            return self.instruction_status(session_id, request_id)
        result = self.final(
            session_id,
            Transcript(TranscriptKind.FINAL, text, turn_id),
            operation_id=str(record["operation_id"]),
            list_id=list_id,
        )
        if result.code not in UNVERIFIED_INSTRUCTIONS:
            self.requests.finish(session_id, request_id, result)
        return result

    def instruction_status(
        self, session_id: str, request_id: str, *, cancel=False, turn_id=None
    ) -> Response:
        """Recover presentation from a receipt; status lookup never adds an item."""
        from voicecart.request_recovery import decode_response

        record = self.requests.lookup(session_id, request_id)
        if record is None:
            if cancel:
                if turn_id is None:
                    self.cancel(session_id)
                else:
                    self.sessions.cancel_turn(session_id, turn_id)
                return Response(
                    "cancelled",
                    "The instruction was stopped before it was accepted.",
                    session_id,
                    "",
                )
            return Response(
                "request_pending",
                "The original request has no verified outcome yet. Retry its original identity or stop it.",
                session_id,
                "",
            )
        # Older records can contain a temporary database failure. Check the
        # original receipt instead of replaying that error as a final outcome.
        if (
            record["response"]
            and record["response"]["code"] not in UNVERIFIED_INSTRUCTIONS
        ):
            return decode_response(record["response"])
        original_turn = str(record["turn_id"])
        operation_id = str(record["operation_id"])
        expired = record["created_at"] + REQUEST_LEASE <= datetime.now(UTC)
        if cancel or expired:
            # The same session lock used by cart writes fences an unfinished
            # command before we decide whether it committed or was cancelled.
            self.sessions.cancel_turn(session_id, original_turn)
            self.cancellation_event(session_id, original_turn).set()
        receipt = self.cart.read_receipt(session_id, operation_id)
        if receipt is not None:
            result = self.confirmed_receipt(
                session_id, receipt.turn_id, receipt, operation_id=operation_id
            )
            self.requests.finish(session_id, request_id, result)
            return result
        if (cancel or expired) and isinstance(self.cart, CartService):
            result = Response(
                "cancelled" if cancel else "interrupted",
                "The original instruction ended without a committed add. You can start a new request.",
                session_id,
                original_turn,
            )
            self.requests.finish(session_id, request_id, result)
            return result
        return Response(
            "request_pending",
            "The original instruction is still unverified. Check the same request or stop it before a new instruction.",
            session_id,
            original_turn,
            operation_id=operation_id,
        )

    def retry(self, session_id: str, operation_id: str) -> Response:
        try:
            command = self.cart.load_command(session_id, operation_id)
            receipt = self.cart.add(command)
            return self.confirmed_receipt(session_id, command.turn_id, receipt)
        except OutcomeUnknown:
            return self.error(
                session_id,
                "",
                "outcome_unknown",
                "The previous add cannot be verified yet. Retry this same operation; do not submit a replacement add.",
            )
        except (CartError, SessionError):
            return self.error(
                session_id,
                "",
                "retry_rejected",
                "That operation is cancelled, invalid or expired. No new add was dispatched.",
            )
        except (DatabaseUnavailable, psycopg.Error):
            return self.error(
                session_id,
                "",
                "database_unavailable",
                "The database is unavailable. The previous operation still needs verification.",
            )

    @timed("application.add")
    def _add(
        self,
        session_id: str,
        turn_id: str,
        intent: Intent,
        operation_id=None,
        *,
        list_id=None,
    ) -> Response:
        pending = self.cart.pending(session_id)
        if pending:
            return self.remember(
                Response(
                    "outcome_pending",
                    "Resolve or retry the previous operation before requesting another add.",
                    session_id,
                    turn_id,
                    operation_id=pending,
                )
            )
        constraints = intent.constraints or (
            intent.search.constraints
            if intent.search
            else HardConstraints("INR", quantity=intent.quantity)
        )
        if intent.ordinal is not None:
            if list_id is None:
                raise SessionError(
                    "An acknowledged list is required for a numbered add"
                )
            offer = self.sessions.resolve(session_id, intent.ordinal, list_id=list_id)
            if intent.constraints is None and intent.search is None:
                constraints = HardConstraints(offer.currency, quantity=intent.quantity)
            command = AddCommand(
                session_id,
                turn_id,
                operation_id or str(uuid.uuid4()),
                "exact",
                SearchRequest(constraints),
                offer.variant_id,
                offer.catalogue_revision,
                offer.unit_price_minor,
                expected_list_id=list_id,
            )
        elif (
            intent.search is not None
            and intent.objective == "cheapest"
            and intent.search.route is RetrievalRoute.STRUCTURED
        ):
            command = AddCommand(
                session_id,
                turn_id,
                operation_id or str(uuid.uuid4()),
                "cheapest",
                intent.search,
            )
        elif intent.search is not None and intent.search.route is RetrievalRoute.EXACT:
            result = self.catalogue.search(intent.search)
            if len(result.matches) != 1:
                return self.present(
                    session_id,
                    turn_id,
                    intent.search,
                    "Choose an eligible variant before adding it.",
                )
            item = result.matches[0]
            if item.variant.price is None:
                raise CartError("current_price_not_verified")
            command = AddCommand(
                session_id,
                turn_id,
                operation_id or str(uuid.uuid4()),
                "exact",
                intent.search,
                item.variant.variant_id,
                result.catalogue_revision,
                item.variant.price.minor_units,
            )
        else:
            if intent.search is None:
                raise InterpretationError(
                    "Please identify a current result or exact variant."
                )
            return self.present(
                session_id,
                turn_id,
                intent.search,
                "Please choose a specific result. I cannot automatically add an unverified best or subjective cheapest match.",
            )
        with self._guard:
            cancelled = self._events.get(session_id)
        try:
            receipt = self.cart.add(command, cancelled=cancelled)
            try:
                return self.confirmed_receipt(
                    session_id, turn_id, receipt, operation_id=command.operation_id
                )
            except OutcomeUnknown:
                raise
            except (ValueError, TypeError):
                return self.remember(
                    Response(
                        "added",
                        "The local add committed. Read or retry this operation's receipt for details; do not repeat the add.",
                        session_id,
                        turn_id,
                        operation_id=receipt.operation_id,
                        receipt=receipt,
                    )
                )
        except OutcomeUnknown:
            return self.remember(
                Response(
                    "outcome_unknown",
                    "The cart outcome cannot be verified. Use Retry with this operation ID; do not create a replacement add.",
                    session_id,
                    turn_id,
                    operation_id=command.operation_id,
                )
            )

    @timed("application.presentation")
    def present(
        self, session_id: str, turn_id: str, request: SearchRequest, prefix: str = ""
    ) -> Response:
        self.sessions.invalidate_results(session_id, turn_id)
        result = self.catalogue.search(request)
        if not self.sessions.is_active(session_id, turn_id):
            return Response("cancelled", "", session_id, turn_id)
        if not result.matches:
            text = (
                "No eligible products were found in the complete declared catalogue."
                if result.can_claim_no_match
                else "I cannot verify an eligible match from the available catalogue data. Please refine the request or refresh the source."
            )
            return self.error(
                session_id,
                turn_id,
                "no_match" if result.can_claim_no_match else "incomplete",
                text,
            )
        listing = self.sessions.publish_results(session_id, turn_id, result)
        if listing is None:
            return self.error(
                session_id,
                turn_id,
                "incomplete",
                "No presentable verified offer is available.",
            )
        parts = [prefix] if prefix else []
        if request.route is RetrievalRoute.DISCOVERY:
            parts.append(
                "Related candidates follow. Subjective suitability is unverified; lowest price refers only to evaluated literal-term matches."
            )
        elif result.status is SearchStatus.INCOMPLETE:
            parts.append(
                "Catalogue information is incomplete; a global cheapest claim cannot be verified."
            )
        if result.cheapest_qualifying_match is None:
            parts.append(
                "A qualifying lowest-price option could not be verified for this query."
            )
        for index, offer in enumerate(listing.offers, 1):
            details = ", ".join(
                display_text(value) for value in (offer.colour, offer.size) if value
            )
            role = ", lowest price in the stated scope" if offer.cheapest else ""
            parts.append(
                f"{index}. {display_text(offer.product_name)}{', ' + details if details else ''}, {money_text(offer.unit_price_minor, offer.currency)}{role}."
            )
        parts.append(
            "After the complete list is read, select by its result number. Stop interrupts speech; Repeat reads the response again."
        )
        return self.remember(
            Response("results", " ".join(parts), session_id, turn_id, listing)
        )

    @timed("application.final")
    def final(
        self,
        session_id: str,
        transcript: Transcript,
        *,
        operation_id=None,
        list_id=None,
    ) -> Response:
        turn_id = transcript.turn_id
        try:
            if not self.sessions.is_active(session_id, turn_id):
                return Response("cancelled", "", session_id, turn_id)
            if transcript.kind is TranscriptKind.PARTIAL:
                return Response("partial", "", session_id, turn_id)
            if not transcript.can_authorize_action:
                return self.error(
                    session_id,
                    turn_id,
                    "no_speech",
                    "No usable speech was heard. Please try again.",
                )
            if not self.sessions.claim_final(session_id, turn_id):
                previous = self.repeat(session_id)
                return (
                    previous
                    if previous.turn_id == turn_id
                    else Response(
                        "busy",
                        "This final turn is already being handled.",
                        session_id,
                        turn_id,
                    )
                )
            control = transcript.text.strip().casefold()
            if control in ("repeat", "repeat that", "say that again"):
                return replace(self.repeat(session_id), turn_id=turn_id)
            if control in ("stop", "cancel", "never mind"):
                return self.cancel(session_id)
            state = self.source.inspect()
            if not state["populated"]:
                return self.error(
                    session_id,
                    turn_id,
                    "catalogue_not_populated",
                    "The product catalogue has not been populated. Ask the owner to import the real catalogue; no demo products are loaded.",
                )
            if state["valid_until"] is None or state["valid_until"] <= datetime.now(
                UTC
            ):
                return self.error(
                    session_id,
                    turn_id,
                    "catalogue_stale",
                    "Catalogue prices and availability have expired. Refresh the source before an add can be verified.",
                )
            intent = numbered_add(transcript.text)
            vocabulary = None
            clarification = None
            if intent is None and self.demo_grammar:
                vocabulary = self.source.vocabulary()
                parsed = structured_demo_search(transcript.text, vocabulary)
                if isinstance(parsed, SearchClarification):
                    clarification = parsed
                else:
                    intent = parsed
            if intent is None and clarification is None:
                if self.interpreter is None:
                    return self.error(
                        session_id,
                        turn_id,
                        "model_unconfigured",
                        "Local language inference is not configured. Set a verified local model and digest before using natural-language shopping.",
                    )
                intent = self.interpreter.interpret(
                    transcript.text,
                    vocabulary if vocabulary is not None else self.source.vocabulary(),
                )
            if not self.sessions.is_active(session_id, turn_id):
                return Response("cancelled", "", session_id, turn_id)
            if self.source.inspect()["revision"] != state["revision"]:
                return self.error(
                    session_id,
                    turn_id,
                    "catalogue_updating",
                    "The catalogue changed while interpreting. Please repeat the request against the current source.",
                )
            if clarification is not None:
                self.sessions.invalidate_results(session_id, turn_id)
                return self.remember(
                    Response(
                        "clarify",
                        clarification.message,
                        session_id,
                        turn_id,
                        search_choices=clarification.choices,
                    )
                )
            if intent is None:
                raise InterpretationError("No validated search or action was returned")
            if intent.kind == "cancel":
                return self.cancel(session_id)
            if intent.kind == "repeat":
                return self.repeat(session_id)
            if intent.explicit_add:
                return self._add(
                    session_id, turn_id, intent, operation_id, list_id=list_id
                )
            if intent.search is None:
                raise InterpretationError("What product should I search for?")
            return self.present(session_id, turn_id, intent.search)
        except SessionError:
            return self.error(
                session_id,
                turn_id,
                "reference_unavailable",
                "Search again and read or replay the complete current list before choosing a result number. No new add was confirmed.",
            )
        except InterpretationError:
            return self.error(
                session_id,
                turn_id,
                "clarify",
                "I cannot safely resolve that request or result reference. Please clarify the product, amount, quantity or current result number.",
            )
        except CartError as exc:
            code = exc.code
            text = (
                "The offer or eligibility changed. Search again before adding."
                if "offer_changed" in code
                else "The add was not confirmed. Check the current product, quantity and available stock before retrying."
            )
            return self.error(session_id, turn_id, "add_rejected", text)
        except (TypeError, ValueError):
            return self.error(
                session_id,
                turn_id,
                "response_error",
                "The response could not be prepared safely. Please rephrase; no new add was confirmed.",
            )
        except (LocalServiceError, TimeoutError):
            return self.error(
                session_id,
                turn_id,
                "inference_unavailable",
                "Local inference is unavailable or timed out. No new cart add was confirmed. Please retry when the runtime is ready.",
            )
        except (DatabaseUnavailable, psycopg.Error):
            return self.error(
                session_id,
                turn_id,
                "database_unavailable",
                "The database is unavailable. This is not a no-match result. If an add was pending, retry its original operation ID to verify the outcome.",
            )
