"""Durable request identity; a lost reply is never permission for a fresh add."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict
from datetime import datetime

from psycopg.types.json import Jsonb

from voicecart.cart import Receipt
from voicecart.sessions import Offer, ResultList, SessionError, uuid_text


class RequestTurnCancelled(SessionError):
    """The instruction never entered execution because its turn was retired."""


def decode_response(payload):
    # Import here because the application uses this store during construction.
    from voicecart.application import Response

    fields = dict(payload)
    if fields.get("listing"):
        listing = fields["listing"]
        fields["listing"] = ResultList(
            listing["list_id"],
            listing["turn_id"],
            tuple(Offer(**offer) for offer in listing["offers"]),
        )
    if fields.get("receipt"):
        receipt = dict(fields["receipt"])
        if isinstance(receipt["committed_at"], str):
            receipt["committed_at"] = datetime.fromisoformat(receipt["committed_at"])
        fields["receipt"] = Receipt(**receipt)
    if "search_choices" in fields:
        fields["search_choices"] = tuple(
            tuple(choice) for choice in fields["search_choices"]
        )
    return Response(**fields)


def json_response(response):
    # Receipt timestamps become ISO strings; money remains integer minor units.
    return json.loads(json.dumps(asdict(response), default=str))


class RequestRecovery:
    def __init__(self, database, sessions):
        self.database, self.sessions = database, sessions

    def register(self, session, request, turn, text, *, list_id=None):
        uuid_text(request)
        uuid_text(turn)
        contents = [turn, text]
        if list_id is not None:
            contents.append(uuid_text(list_id))
        fingerprint = hashlib.sha256(json.dumps(contents).encode()).hexdigest()
        operation = str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"voicecart:{session}:{request}")
        )
        with self.database.connect() as connection:
            current = self.sessions.require(connection, session, lock=True)
            row = connection.execute(
                "SELECT * FROM assistant_requests WHERE session_id=%s AND request_id=%s",
                (session, request),
            ).fetchone()
            if row:
                if row["fingerprint"] != fingerprint:
                    raise SessionError(
                        "Request identity conflicts with its original content"
                    )
                return False, row
            if str(current["active_turn"]) != turn:
                raise RequestTurnCancelled("This turn was cancelled or superseded")
            row = connection.execute(
                "INSERT INTO assistant_requests(session_id,request_id,turn_id,fingerprint,operation_id) VALUES (%s,%s,%s,%s,%s) RETURNING *",
                (session, request, turn, fingerprint, operation),
            ).fetchone()
            return True, row

    def lookup(self, session, request):
        uuid_text(request)
        with self.database.connect() as connection:
            self.sessions.require(connection, session)
            return connection.execute(
                "SELECT * FROM assistant_requests WHERE session_id=%s AND request_id=%s",
                (session, request),
            ).fetchone()

    def finish(self, session, request, response):
        from voicecart.application import UNVERIFIED_INSTRUCTIONS

        with self.database.connect() as connection:
            self.sessions.require(connection, session)
            connection.execute(
                """UPDATE assistant_requests SET response=%s WHERE session_id=%s AND request_id=%s
                   AND (response IS NULL OR response ->> 'code'=ANY(%s))""",
                (
                    Jsonb(json_response(response)),
                    session,
                    request,
                    list(UNVERIFIED_INSTRUCTIONS),
                ),
            )
