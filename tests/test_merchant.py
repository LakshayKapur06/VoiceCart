"""Common adapter and real separate-database merchant isolation contracts."""

import hashlib
import http.client
import json
import os
import threading
import unittest
import uuid

from psycopg import sql
from psycopg.conninfo import make_conninfo

from tests.database_support import (
    fabricated_document,
    isolated_database,
    isolated_peer_database,
)
from voicecart.application import ShoppingApplication
from voicecart.contracts import StageProviders
from voicecart.database import Database, DatabaseUnavailable
from voicecart.ingestion import parse_import
from voicecart.merchant import AddIntent, LocalMerchantAdapter
from voicecart.server import Merchant, Server, WebApplication
from voicecart.sessions import SessionError
from voicecart.settings import Settings

TOKEN = "TEST-ONLY-MERCHANT-ONE-CREDENTIAL-DO-NOT-USE"


class MerchantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = isolated_database()
        cls.database.migrate()

    def setUp(self):
        with self.database.connect() as connection:
            connection.execute(
                "TRUNCATE sessions,variant_search,variants,products CASCADE"
            )
            connection.execute(
                "UPDATE catalogue_state SET revision='unpopulated',populated=false"
            )
        self.database.publish(parse_import(fabricated_document()))

    def test_adapter_exact_snapshot_add_replay_refresh_and_operation(self):
        app = ShoppingApplication(self.database, None)
        adapter = LocalMerchantAdapter(app)
        session = app.sessions.create()
        operation = str(uuid.uuid4())
        intent = AddIntent(operation, "v-best", 1, "INR", "fixture-1", 150000)
        first = adapter.add(session, intent)
        second = adapter.add(session, intent)
        self.assertEqual(first, second)
        self.assertEqual(adapter.cart(session)["items"][0]["quantity"], 1)
        self.assertEqual(adapter.operation(session, operation)["status"], "committed")
        self.assertEqual(adapter.lookup("p-best")["revision"], "fixture-1")
        self.assertEqual(
            adapter.refresh_offers(["v-best"])[0]["offer"]["price"]["minor_units"],
            150000,
        )
        self.assertEqual(
            adapter.operation(session, str(uuid.uuid4()))["status"], "unknown"
        )

    def test_authoritative_merchant_receipt_outlives_its_access_session(self):
        app = ShoppingApplication(self.database, None)
        adapter = LocalMerchantAdapter(app)
        session = app.sessions.create(merchant_recovery=True)
        operation = str(uuid.uuid4())
        receipt = adapter.add(
            session, AddIntent(operation, "v-best", 1, "INR", "fixture-1", 150000)
        )
        adjustment = str(uuid.uuid4())
        quantity_receipt = adapter.set_quantity(session, adjustment, "v-best", 2, "INR")
        self.assertEqual(
            adapter.merchant_operation(session, operation)["receipt"]["committed_at"],
            receipt.committed_at,
        )
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE sessions SET expires_at=now()-interval '1 hour' WHERE session_id=%s",
                (session,),
            )
        app.sessions.cleanup_expired()
        with self.assertRaises(SessionError):
            adapter.operation(session, operation)
        self.assertEqual(
            adapter.merchant_operation(session, operation)["receipt"]["variant_id"],
            "v-best",
        )
        self.assertEqual(
            adapter.merchant_operation(session, adjustment), quantity_receipt
        )
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE merchant_operation_receipts SET expires_at=now()-interval '1 hour' WHERE session_id=%s",
                (session,),
            )
        app.sessions.cleanup_expired()
        with self.assertRaises(SessionError):
            adapter.merchant_operation(session, operation)

    def test_cart_and_merchant_adapter_must_be_configured_together(self):
        merchant = Merchant(
            Settings(os.environ["VOICECART_TEST_DSN"]),
            hashlib.sha256(TOKEN.encode()).hexdigest(),
        )
        for stages in (
            StageProviders(merchant=object()),
            StageProviders(cart=object()),
        ):
            with self.assertRaisesRegex(ValueError, "both the cart stage"):
                WebApplication(
                    {"local": merchant}, b"x" * 32, providers={"local": stages}
                )

    def test_merchant_runtime_requires_a_separate_non_owner_login(self):
        with self.assertRaisesRegex(DatabaseUnavailable, "non-owner"):
            self.database.check_merchant_runtime()
        name = "vc_test_runtime_" + uuid.uuid4().hex[:12]
        with self.database.connect() as connection:
            connection.execute(
                sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(name))
            )
        runtime = Database(make_conninfo(os.environ["VOICECART_TEST_DSN"], user=name))
        runtime.check_merchant_runtime()

    def test_real_tenant_database_auth_session_and_catalogue_isolation(self):
        with isolated_peer_database() as peer:
            raw = fabricated_document()
            raw["products"][0]["name"] = "Other tenant test-only product"
            peer.publish(parse_import(raw))
            first = Merchant(
                Settings(os.environ["VOICECART_TEST_DSN"]),
                hashlib.sha256(TOKEN.encode()).hexdigest(),
            )
            second_token = "TEST-ONLY-MERCHANT-TWO-CREDENTIAL-DO-NOT-USE"
            second = Merchant(
                Settings(
                    make_conninfo(
                        os.environ["VOICECART_TEST_DSN"], dbname=peer._config["dbname"]
                    )
                ),
                hashlib.sha256(second_token.encode()).hexdigest(),
            )
            web = WebApplication(
                {"one": first, "two": second}, b"x" * 32, environment="test"
            )
            server = Server(("127.0.0.1", 0), web)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            client = http.client.HTTPConnection(*server.server_address, timeout=5)

            def request(tenant, resource, body, token):
                client.request(
                    "POST",
                    f"/api/{tenant}/merchant/{resource}",
                    body=json.dumps(body),
                    headers={
                        "Authorization": "Bearer " + token,
                        "Content-Type": "application/json",
                    },
                )
                reply = client.getresponse()
                return reply.status, json.loads(reply.read())

            try:
                self.assertEqual(request("two", "sessions", {}, TOKEN)[0], 403)
                status, result = request("one", "sessions", {}, TOKEN)
                self.assertEqual(status, 201)
                self.assertEqual(
                    request(
                        "two",
                        "cart",
                        {"session_id": result["session_id"]},
                        second_token,
                    )[0],
                    409,
                )
                self.assertEqual(
                    request("two", "lookup", {"product_id": "p-best"}, second_token)[1][
                        "product"
                    ]["name"],
                    "Other tenant test-only product",
                )
                self.assertEqual(
                    request("one", "lookup", {"product_id": "p-best"}, TOKEN)[1][
                        "product"
                    ]["name"],
                    "College backpack",
                )
            finally:
                client.close()
                server.shutdown()
                server.server_close()
                thread.join(2)
