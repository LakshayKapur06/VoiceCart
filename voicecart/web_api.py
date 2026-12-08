"""Customer HTTP contracts; every mutation delegates to authoritative services."""

from __future__ import annotations

import base64
import io
import os
import wave
from dataclasses import asdict
from urllib.parse import urlsplit

import psycopg

from voicecart.application import Response, display_text, money_text
from voicecart.browse import BrowseChanged
from voicecart.cart import CartError, OutcomeUnknown
from voicecart.cloud import GroqInterpreter
from voicecart.http_security import AccessDenied
from voicecart.nlu import BOUND, rupees_to_minor
from voicecart.policy import FallbackInterpreter
from voicecart.sessions import SessionError, uuid_text
from voicecart.voice import PiperSynthesizer, WhisperRecognizer


def minor_units(value):
    if (
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
        and len(value) <= 19
    ):
        value = int(value)
    if type(value) is not int or not 0 <= value <= 2**63 - 1:
        raise ValueError("Integer minor units required")
    return value


def cart_readback(cart, offset):
    items = cart["items"]
    if not items:
        return "Your verified cart is empty.", None
    if offset >= len(items):
        return "There are no further product lines in your verified cart.", None
    end = min(offset + 12, len(items))
    parts = [
        f"Your verified cart has {sum(item['quantity'] for item in items)} items."
        if not offset
        else f"Cart lines {offset + 1} through {end}."
    ]
    # A bounded page keeps speech-provider requests short without dropping cart lines.
    for item in items[offset:end]:
        name = display_text(item["name"], limit=100)
        amount = item["line_total_minor"]
        price = (
            money_text(amount, item["currency"])
            if amount is not None
            else "price unverified"
        )
        parts.append(f"{item['quantity']} of {name}, {price}.")
    if not offset:
        for currency, amount in list(cart["subtotals_minor"].items())[:8]:
            parts.append(f"Verified subtotal: {money_text(amount, currency)}.")
        if len(cart["subtotals_minor"]) > 8:
            parts.append("Additional currency subtotals are listed in the cart.")
        if not cart["totals_complete"]:
            parts.append("Some prices are unverified. Subtotals are incomplete.")
    next_offset = end if end < len(items) else None
    if next_offset is not None:
        parts.append("Choose Read more cart items to continue.")
    return " ".join(parts), next_offset


def cookie(handler, tenant, role, identity, ttl=3600):
    secure = (
        "; Secure"
        if os.environ.get("VOICECART_PUBLIC_ORIGIN", "").startswith("https:")
        else ""
    )
    name = ("vca_" if role == "admin" else "vcc_") + tenant
    token = (
        handler.server.application.auth.issue(tenant, identity, role, ttl=ttl)
        if ttl
        else ""
    )
    return {
        "Set-Cookie": f"{name}={token}; Path=/api/{tenant}/; HttpOnly; SameSite=Strict; Max-Age={ttl}{secure}"
    }


def session(handler, tenant):
    identity = handler.server.application.auth.from_cookie(
        handler.headers.get("Cookie"), tenant, "customer"
    )
    app = handler.server.application.apps[tenant]
    with app.database.connect() as connection:
        app.sessions.require(connection, identity)
    return identity


def assistant_response(database, response):
    payload = asdict(response)
    if response.listing is None or not response.listing.offers:
        return payload
    offers = response.listing.offers
    # Only attach current display metadata if the catalogue still matches the
    # verified offers. Media does not change price, stock or cart authorization.
    try:
        with database.connect() as connection:
            rows = connection.execute(
                """SELECT v.variant_id, p.product_id, p.category,
                      m.payload->'images' AS images, m.payload->>'brand' AS brand,
                      m.payload->'attributes' AS attributes,
                      m.payload->'detail_points' AS detail_points,
                      m.payload->>'source_record_id' AS source_record_id,
                      m.payload->>'source_revision' AS source_revision
               FROM variants v JOIN products p USING (product_id)
               LEFT JOIN product_metadata m USING (product_id)
               CROSS JOIN catalogue_state c
               WHERE c.revision=%s AND v.variant_id=ANY(%s)""",
                (offers[0].catalogue_revision, [offer.variant_id for offer in offers]),
            ).fetchall()
    except psycopg.OperationalError:
        # A media read should never erase a valid assistant response.
        return payload
    payload["display"] = {row["variant_id"]: row for row in rows}
    return payload


def browse_options(body):
    filters = {
        key: body[key]
        for key in (
            "colour",
            "size",
            "in_stock",
            "sort",
            "department",
            "page_revision",
            "page_ranking",
        )
        if key in body
    }
    for wire_key, option in (("minimum_minor", "minimum"), ("under_minor", "under")):
        if body.get(wire_key) is not None:
            filters[option] = minor_units(body[wire_key])
    return filters


def customer(handler, tenant, resource):
    web = handler.server.application
    app = web.apps[tenant]
    method = handler.command
    if resource == "sessions" and method == "POST":
        if not web.limiter.allow((handler.principal_ip, tenant, "sessions"), 20):
            return handler.reply(429, {"error": "Session rate limit"})
        try:
            identity = session(handler, tenant)
            return handler.reply(
                200,
                {
                    "session_id": identity,
                    "merchant": tenant,
                    "currency": web.merchants[tenant].currency,
                },
            )
        except (AccessDenied, SessionError):
            app.sessions.cleanup_expired()
        identity = app.sessions.create()
        return handler.reply(
            201,
            {
                "session_id": identity,
                "merchant": tenant,
                "currency": web.merchants[tenant].currency,
            },
            headers=cookie(handler, tenant, "customer", identity),
        )
    identity = session(handler, tenant)
    adapter = web.adapters[tenant]
    operation = None
    try:
        if resource == "capabilities" and method == "GET":
            settings = web.merchants[tenant].settings
            return handler.reply(
                200,
                {
                    "profile": settings.profile,
                    "environment": web.environment,
                    "intent": app.interpreter is not None or app.demo_grammar,
                    "cloud_intent": isinstance(app.interpreter, GroqInterpreter)
                    or (
                        isinstance(app.interpreter, FallbackInterpreter)
                        and isinstance(app.interpreter.primary, GroqInterpreter)
                    ),
                    "speech_input": tenant in web.recognizers
                    or settings.asr is not None,
                    "speech_output": tenant in web.synthesizers
                    or settings.voice is not None,
                    "cloud_stt": settings.profile == "demo-hybrid"
                    and settings.cloud_stt
                    and bool(settings.deepgram_key_file),
                    "cloud_tts": settings.profile == "demo-hybrid"
                    and settings.cloud_tts
                    and bool(settings.deepgram_key_file),
                    "cart_authority": "merchant" if app.providers.merchant else "local",
                    "natural_language_currency": "INR",
                    "wire_contract": 1,
                },
            )
        if resource == "turns" and method == "POST":
            if app.cart.pending(identity):
                return handler.reply(
                    409,
                    {
                        "error": "Resolve the original pending operation before a new turn."
                    },
                )
            return handler.reply(201, {"turn_id": app.begin(identity)})
        if resource == "search" and method == "POST":
            body = handler.body()
            if app.cart.pending(identity):
                return handler.reply(
                    409,
                    {
                        "error": "Resolve the original pending operation before a new search."
                    },
                )
            query = body.get("query", "")
            bounds = list(BOUND.finditer(query)) if isinstance(query, str) else []
            if bounds:
                expected_inclusive = bounds[0][1].casefold() not in (
                    "under",
                    "below",
                    "less than",
                )
                if (
                    len(bounds) != 1
                    or body.get("under_minor") is None
                    or minor_units(body["under_minor"]) != rupees_to_minor(bounds[0][2])
                    or body.get("inclusive", False) != expected_inclusive
                ):
                    return handler.reply(
                        400,
                        {
                            "error": "Set the maximum price and boundary to match your search, or choose Use VoiceCart for a spoken or typed request."
                        },
                    )
            turn = (
                uuid_text(body["turn_id"])
                if body.get("turn_id")
                else app.begin(identity)
            )
            if not app.sessions.is_active(identity, turn):
                return handler.reply(
                    409, {"error": "Search cancelled; start a new turn."}
                )
            result = adapter.search(
                body.get("query", ""),
                brand=body.get("brand", ""),
                category=body.get("category", ""),
                currency=body.get("currency"),
                inclusive=body.get("inclusive", False),
                offset=body.get("offset", 0),
                limit=body.get("limit", 24),
                **browse_options(body),
            )
            # Public product responses exclude raw source videos/payload/user identifiers.
            for item in result["items"] + (
                [result["cheapest"]] if result["cheapest"] else []
            ):
                item["metadata"] = {
                    k: v
                    for k, v in item["metadata"].items()
                    if k
                    in (
                        "brand",
                        "attributes",
                        "images",
                        "source_url",
                        "source_record_id",
                        "source_revision",
                        "historical",
                        "raw_price",
                        "price_currency",
                        "variant_semantics",
                        "department",
                        "detail_points",
                        "demo_offer",
                    )
                }
            if not app.sessions.is_active(identity, turn):
                return handler.reply(
                    409, {"error": "Search cancelled; no result was published."}
                )
            message = f"Found {result['total']} matching imported records. Prices and availability are labelled; historical data cannot authorize a cart add."
            app.remember(Response("results", message, identity, turn))
            return handler.reply(200, {**result, "message": message})
        if resource == "query" and method == "POST":
            body = handler.body()
            if (
                not isinstance(body.get("text"), str)
                or not 1 <= len(body["text"]) <= 4000
            ):
                raise ValueError("Invalid text")
            turn = uuid_text(body["turn_id"])
            return handler.reply(
                200,
                assistant_response(
                    app.database,
                    app.instruction(
                        identity,
                        body.get("request_id", turn),
                        turn,
                        body["text"],
                        list_id=body.get("list_id"),
                    ),
                ),
            )
        if resource == "query/status" and method == "POST":
            body = handler.body()
            if type(body.get("cancel", False)) is not bool:
                raise ValueError("cancel must be a boolean")
            return handler.reply(
                200,
                asdict(
                    app.instruction_status(
                        identity,
                        body["request_id"],
                        cancel=body.get("cancel", False),
                        turn_id=uuid_text(body["turn_id"])
                        if "turn_id" in body
                        else None,
                    )
                ),
            )
        if resource == "cancel" and method == "POST":
            return handler.reply(200, asdict(app.cancel(identity)))
        if resource == "repeat" and method == "POST":
            return handler.reply(200, asdict(app.repeat(identity)))
        if resource == "ack" and method == "POST":
            body = handler.body()
            return handler.reply(
                200,
                {
                    "acknowledged": app.sessions.mark_presented(
                        identity, body["list_id"], body["turn_id"]
                    )
                },
            )
        if resource == "operations" and method == "GET":
            return handler.reply(200, {"operations": adapter.operations(identity)})
        if resource == "cart" and method == "GET":
            return handler.reply(200, adapter.cart(identity))
        if resource == "cart/add" and method == "POST":
            body = handler.body()
            operation = uuid_text(body["operation_id"])
            body["unit_price_minor"] = minor_units(body["unit_price_minor"])
            quantity = body.get("quantity", 1)
            if type(quantity) is not int or not 1 <= quantity <= 99:
                raise ValueError("Quantity 1–99 required")
            from voicecart.merchant import AddIntent

            intent = AddIntent(
                operation,
                body["variant_id"],
                quantity,
                body["currency"],
                body["revision"],
                body["unit_price_minor"],
            )
            receipt = adapter.add(identity, intent)
            response = app.confirmed_receipt(
                identity, receipt.turn_id, receipt, operation_id=operation
            )
            return handler.reply(200, asdict(response))
        if resource == "cart/quantity" and method == "POST":
            body = handler.body()
            operation = body["operation_id"]
            receipt = adapter.set_quantity(
                identity,
                operation,
                body["variant_id"],
                body["quantity"],
                body["currency"],
            )
            return handler.reply(200, receipt)
        if resource == "cart/retry" and method == "POST":
            operation = handler.body()["operation_id"]
            # Ask the configured authority, not a local adapter's private fields.
            status = adapter.operation(identity, operation)
            if status.get("status") == "committed":
                return handler.reply(200, status)
            if app.providers.merchant is not None:
                return handler.reply(
                    200,
                    {
                        "code": "outcome_pending",
                        "operation_id": operation,
                        "text": "Merchant outcome is unresolved; retain the original request.",
                    },
                )
            return handler.reply(200, asdict(app.retry(identity, operation)))
        if resource == "transcribe" and method == "POST":
            body = handler.body()
            pcm = base64.b64decode(body["pcm_base64"], validate=True)
            if not 0 < len(pcm) <= 960000 or len(pcm) % 2:
                raise ValueError("Capture at most 30 seconds")
            settings = web.merchants[tenant].settings
            if settings.asr is None and tenant not in web.recognizers:
                return handler.reply(
                    503, {"error": "Local ASR is not configured. Use text input."}
                )
            with app.capture(identity) as (capture_id, cancellation):
                with web.speech_lock:
                    recognizer = web.recognizers.setdefault(tenant, None)
                    if recognizer is None:
                        recognizer = WhisperRecognizer(settings.asr)
                        web.recognizers[tenant] = recognizer
                transcript = recognizer.transcribe(
                    pcm, capture_id, cancelled=cancellation
                )
                with app.database.connect() as connection:
                    app.sessions.require(connection, identity)
                if cancellation.is_set() or transcript.turn_id != capture_id:
                    return handler.reply(
                        409,
                        {"error": "Transcription cancelled. No cart action was sent."},
                    )
            return handler.reply(
                200,
                {
                    "text": transcript.text,
                    "requires_review": True,
                    "cart_mutated": False,
                },
            )
        if (
            resource in ("speak", "transcript/speak", "results/speak", "cart/speak")
            and method == "POST"
        ):
            headers = {}
            if resource in ("transcript/speak", "results/speak"):
                draft = handler.body().get("text")
                maximum = 1000 if resource == "transcript/speak" else 3000
                if (
                    not isinstance(draft, str)
                    or len(draft) > maximum
                    or not draft.strip()
                ):
                    raise ValueError("Invalid readback text")
                # Read visible text only. Playback does not confirm or submit a turn.
                text = draft.strip()
                if resource == "transcript/speak":
                    text = f"I heard: {text}. Choose Submit transcript when you are ready, or press Control Enter."
            elif resource == "cart/speak":
                offset = handler.body().get("offset", 0)
                if type(offset) is not int or offset < 0:
                    raise ValueError("Invalid cart offset")
                text, next_offset = cart_readback(adapter.cart(identity), offset)
                if web.demo_store is not None:
                    text = "Demo prices and stock. " + text
                if next_offset is not None:
                    headers["X-VoiceCart-More"] = str(next_offset)
                if app.cart.pending(identity):
                    text += " An operation still needs verification."
            else:
                text = app.repeat(identity).text
            settings = web.merchants[tenant].settings
            if tenant not in web.synthesizers and (
                settings.voice is None or settings.voice_config is None
            ):
                return handler.reply(
                    503,
                    {
                        "error": "Speech output is unavailable. Your screen reader can read the text."
                    },
                )
            with web.speech_lock:
                synthesizer = web.synthesizers.get(tenant)
                if synthesizer is None:
                    synthesizer = PiperSynthesizer(
                        settings.voice, settings.voice_config
                    )
                    web.synthesizers[tenant] = synthesizer
            chunks = list(synthesizer.synthesize(text))
            if not chunks:
                raise ValueError("No speech")
            rate = chunks[0].sample_rate_hz
            if any(
                chunk.channels != 1
                or chunk.sample_rate_hz != rate
                or len(chunk.pcm_data) % 2
                for chunk in chunks
            ):
                raise ValueError("Speech adapter must return consistent mono PCM16")
            output = io.BytesIO()
            with wave.open(output, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(chunks[0].sample_rate_hz)
                wav.writeframes(b"".join(chunk.pcm_data for chunk in chunks))
            return handler.reply(
                200, output.getvalue(), headers=headers, content_type="audio/wav"
            )
    except BrowseChanged as exc:
        return handler.reply(409, {"error": str(exc), "code": "browse_changed"})
    except OutcomeUnknown:
        return handler.reply(
            409,
            {
                "error": "Outcome unknown. Retry the SAME operation ID.",
                "operation_id": operation,
            },
        )
    except CartError:
        return handler.reply(
            409,
            {
                "error": "The cart authority rejected this request.",
                "outcome": "rejected",
            },
        )
    except SessionError:
        return handler.reply(
            409,
            {
                "error": "Current offer/session/operation is invalid. No new mutation was confirmed; retain the original operation ID."
            },
        )
    raise ValueError("Unsupported customer operation")


def dispatch(handler):
    path = urlsplit(handler.path).path
    parts = path.strip("/").split("/")
    if len(parts) < 3 or parts[0] != "api":
        return False
    tenant = parts[1]
    if tenant not in handler.server.application.apps:
        raise AccessDenied("Unknown merchant")
    if parts[2] == "merchant":
        from voicecart.merchant_api import merchant

        merchant(handler, tenant, "/".join(parts[3:]))
    elif parts[2] == "admin":
        from voicecart.admin import admin

        admin(handler, tenant, "/".join(parts[3:]))
    else:
        customer(handler, tenant, "/".join(parts[2:]))
    return True
