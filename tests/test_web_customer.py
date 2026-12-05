"""Real HTTP/customer/cart system tests; synthetic offers only in guarded SQL."""

import hashlib
import http.client
import io
import json
import os
import threading
import unittest
import uuid
import wave

from tests.database_support import fabricated_document, isolated_database
from tests.test_application import ScriptedInterpreter
from voicecart.cart_management import CartManagement
from voicecart.ingestion import parse_import
from voicecart.server import Merchant, Server, WebApplication
from voicecart.settings import Settings


class CustomerHTTPTests(unittest.TestCase):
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
        app = WebApplication(
            {
                "local": Merchant(
                    Settings(os.environ["VOICECART_TEST_DSN"]),
                    hashlib.sha256(b"TEST-ONLY-KEY").hexdigest(),
                )
            },
            b"x" * 32,
        )
        self.server = Server(("127.0.0.1", 0), app)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.client = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.cookie = ""

    def tearDown(self):
        self.client.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)

    def request(self, resource, body=None):
        self.client.request(
            "POST" if body is not None else "GET",
            "/api/local/" + resource,
            body=json.dumps(body) if body is not None else None,
            headers={"Content-Type": "application/json", "Cookie": self.cookie},
        )
        reply = self.client.getresponse()
        status = reply.status
        if reply.getheader("Set-Cookie"):
            self.cookie = reply.getheader("Set-Cookie").split(";")[0]
        payload = reply.read()
        return status, payload if reply.getheader(
            "Content-Type"
        ) == "audio/wav" else json.loads(payload)

    def test_search_add_replay_quantity_remove_and_resume(self):
        status, session = self.request("sessions", {})
        self.assertEqual(status, 201)
        self.assertEqual(
            self.request("sessions", {})[1]["session_id"], session["session_id"]
        )
        status, result = self.request(
            "search", {"query": "backpack", "category": "backpack", "currency": "INR"}
        )
        self.assertEqual(status, 200)
        item = result["items"][0]
        body = {
            "operation_id": str(uuid.uuid4()),
            "variant_id": item["variant_id"],
            "quantity": 1,
            "currency": "INR",
            "revision": item["revision"],
            "unit_price_minor": item["price_minor"],
        }
        self.assertEqual(self.request("cart/add", body)[1]["code"], "added")
        self.assertEqual(self.request("cart/add", body)[1]["code"], "added")
        self.assertEqual(self.request("cart")[1]["items"][0]["quantity"], 1)
        changed = {**body, "quantity": 2}
        self.assertEqual(self.request("cart/add", changed)[0], 409)
        self.assertEqual(
            self.request(
                "cart/quantity",
                {
                    "operation_id": body["operation_id"],
                    "variant_id": item["variant_id"],
                    "quantity": 0,
                    "currency": "INR",
                },
            )[0],
            409,
        )
        update = {
            "operation_id": str(uuid.uuid4()),
            "variant_id": item["variant_id"],
            "quantity": 2,
            "currency": "INR",
        }
        self.assertEqual(self.request("cart/quantity", update)[1]["quantity"], 2)
        self.assertEqual(self.request("cart/quantity", update)[1]["quantity"], 2)
        update = {**update, "operation_id": str(uuid.uuid4()), "quantity": 0}
        self.assertEqual(self.request("cart/quantity", update)[1]["quantity"], 0)
        self.assertEqual(self.request("cart")[1]["items"], [])
        self.assertGreaterEqual(len(self.request("operations")[1]["operations"]), 3)
        self.assertEqual(
            CartManagement(self.database).receipt(
                session["session_id"], update["operation_id"]
            )["status"],
            "committed",
        )

    def test_unauthenticated_invalid_quantity_and_unknown_voice(self):
        self.assertEqual(self.request("cart")[0], 403)
        self.request("sessions", {})
        self.assertEqual(
            self.request(
                "cart/quantity",
                {
                    "operation_id": str(uuid.uuid4()),
                    "variant_id": "v-best",
                    "quantity": True,
                    "currency": "INR",
                },
            )[0],
            400,
        )
        self.assertEqual(self.request("transcribe", {"pcm_base64": "AAAAAA=="})[0], 503)
        self.assertEqual(self.request("search", {"query": "x", "limit": 101})[0], 400)

    def test_registered_final_cancelled_before_arrival_cannot_execute(self):
        self.request("sessions", {})
        status, registration = self.request("turns", {})
        self.assertEqual(status, 201)
        self.request("cancel", {})
        status, result = self.request(
            "query",
            {"turn_id": registration["turn_id"], "text": "add a black backpack"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["code"], "cancelled")
        self.assertEqual(self.request("cart")[1]["items"], [])

    def test_discovery_cannot_silently_drop_a_text_price_boundary(self):
        self.request("sessions", {})
        body = {"query": "backpack under 20 rupees", "currency": "INR"}
        self.assertEqual(self.request("search", body)[0], 400)
        self.assertEqual(
            self.request("search", {**body, "under_minor": 2000, "inclusive": True})[0],
            400,
        )
        self.assertEqual(
            self.request("search", {**body, "under_minor": "2000", "inclusive": False})[
                0
            ],
            200,
        )

    def test_store_filters_apply_before_pagination_and_preserve_cart_authority(self):
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE variants SET available=false, stock_quantity=0 WHERE variant_id='v-best'"
            )
        self.request("sessions", {})
        filters = {
            "category": "backpack",
            "currency": "INR",
            "colour": "Black",
            "size": "Medium",
            "sort": "price-desc",
            "limit": 1,
        }
        status, result = self.request("search", filters)
        self.assertEqual(status, 200)
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["items"][0]["variant_id"], "v-best")
        self.assertFalse(result["items"][0]["can_add"])
        status, result = self.request("search", {**filters, "in_stock": True})
        self.assertEqual(status, 200)
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["variant_id"], "v-cheap")
        self.assertEqual(
            self.request(
                "search", {**filters, "minimum_minor": "60000", "in_stock": True}
            )[1]["total"],
            0,
        )
        for invalid in (
            {"in_stock": "true"},
            {"sort": "unknown"},
            {"minimum_minor": "50001", "under_minor": "50000"},
        ):
            self.assertEqual(self.request("search", {**filters, **invalid})[0], 400)

    def test_readback_uses_displayed_text_and_authoritative_cart_without_mutation(self):
        from voicecart.audio import AudioChunk

        spoken = []

        class ScriptedSynthesizer:
            def synthesize(self, text):
                spoken.append(text)
                yield AudioChunk(
                    pcm_data=b"\x01\x00" * 10, sample_rate_hz=16000, channels=1
                )

        self.server.application.synthesizers["local"] = ScriptedSynthesizer()
        self.assertEqual(self.request("transcript/speak", {"text": "test"})[0], 403)
        self.assertEqual(self.request("cart/speak", {})[0], 403)
        self.request("sessions", {})
        _, search = self.request("search", {"query": "backpack"})
        previous = self.request("repeat", {})[1]
        self.assertEqual(self.request("transcript/speak", {"text": " "})[0], 400)
        status, audio = self.request("transcript/speak", {"text": "add a red bag"})
        self.assertEqual(status, 200)
        with wave.open(io.BytesIO(audio)) as wav:
            self.assertEqual((wav.getframerate(), wav.getnframes()), (16000, 10))
        self.assertEqual(len(spoken), 1)
        self.assertIn("I heard: add a red bag.", spoken[0])
        self.assertEqual(
            self.request("results/speak", {"text": "1. A matching backpack."})[0], 200
        )
        self.assertEqual(spoken[-1], "1. A matching backpack.")
        self.assertEqual(self.request("cart/speak", {})[0], 200)
        self.assertEqual(spoken[-1], "Your verified cart is empty.")
        self.assertEqual(self.request("repeat", {})[1], previous)
        self.assertEqual(self.request("cart")[1]["items"], [])

        item = next(row for row in search["items"] if row["variant_id"] == "v-cheap")
        operation = {
            "operation_id": str(uuid.uuid4()),
            "variant_id": item["variant_id"],
            "quantity": 2,
            "currency": "INR",
            "revision": item["revision"],
            "unit_price_minor": item["price_minor"],
        }
        self.assertEqual(self.request("cart/add", operation)[1]["code"], "added")
        previous = self.request("repeat", {})[1]
        self.assertEqual(self.request("cart/speak", {"offset": -1})[0], 400)
        status, audio = self.request("cart/speak", {"offset": 0})
        self.assertEqual(status, 200)
        with wave.open(io.BytesIO(audio)) as wav:
            self.assertEqual((wav.getframerate(), wav.getnframes()), (16000, 10))
        self.assertIn("2 of Backpack, 1000 rupees.", spoken[-1])
        self.assertIn("Verified subtotal: 1000 rupees.", spoken[-1])
        self.assertEqual(self.request("repeat", {})[1], previous)
        self.assertEqual(self.request("cart")[1]["items"][0]["quantity"], 2)

    def test_long_cart_audio_pages_all_lines_and_identifies_unverified_prices(self):
        from voicecart.web_api import cart_readback

        cart = {
            "items": [
                {
                    "name": f"Bag {number}",
                    "quantity": 1,
                    "currency": None,
                    "line_total_minor": None,
                }
                for number in range(14)
            ],
            "subtotals_minor": {},
            "totals_complete": False,
        }
        first, offset = cart_readback(cart, 0)
        self.assertEqual(offset, 12)
        self.assertIn("Some prices are unverified", first)
        self.assertIn("Read more cart items", first)
        last, offset = cart_readback(cart, offset)
        self.assertIsNone(offset)
        self.assertIn("Cart lines 13 through 14.", last)
        self.assertIn("Bag 13, price unverified.", last)

    def test_audio_draft_preserves_the_turn_waiting_for_list_acknowledgement(self):
        from voicecart.audio import Transcript, TranscriptKind

        class ScriptedRecognizer:
            def transcribe(self, pcm, turn, *, cancelled):
                return Transcript(TranscriptKind.FINAL, "Add second", turn)

        web = self.server.application
        self.request("sessions", {})
        web.apps["local"].interpreter = ScriptedInterpreter()
        web.recognizers["local"] = ScriptedRecognizer()
        _, turn = self.request("turns", {})
        _, result = self.request("query", {**turn, "text": "find backpack"})
        listing = result["listing"]
        self.assertIsNotNone(listing)
        self.assertEqual(self.request("transcribe", {"pcm_base64": "AAAAAA=="})[0], 200)
        status, response = self.request(
            "ack", {"list_id": listing["list_id"], "turn_id": listing["turn_id"]}
        )
        self.assertEqual(status, 200)
        self.assertTrue(response["acknowledged"])
        self.assertEqual(self.request("cart")[1]["items"], [])

    def test_browse_pagination_requires_stable_revision_and_currency_for_price_sort(
        self,
    ):
        self.request("sessions", {})
        status, page = self.request("search", {"query": "backpack", "limit": 1})
        self.assertEqual(status, 200)
        self.assertEqual(self.request("search", {"sort": "price-desc"})[0], 400)
        filters = {
            "query": "backpack",
            "limit": 1,
            "offset": 1,
            "page_revision": page["revision"],
            "page_ranking": page["page_ranking"],
        }
        next_page = self.request("search", filters)[1]
        self.assertNotEqual(
            next_page["items"][0]["variant_id"], page["items"][0]["variant_id"]
        )
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE catalogue_state SET revision='test-new-page-revision'"
            )
        status, changed = self.request("search", filters)
        self.assertEqual(status, 409)
        self.assertEqual(changed["code"], "browse_changed")

    def test_cancelled_asr_final_cannot_reappear_or_mutate(self):
        from dataclasses import replace
        from pathlib import Path

        from voicecart.audio import Transcript, TranscriptKind
        from voicecart.voice import FileArtifact

        entered = threading.Event()
        cancelled_seen = threading.Event()

        class BlockingRecognizer:
            def transcribe(self, pcm, turn, *, cancelled):
                entered.set()
                if cancelled.wait(3):
                    cancelled_seen.set()
                return Transcript(TranscriptKind.FINAL, "STALE TEST TRANSCRIPT", turn)

        web = self.server.application
        web.merchants["local"].settings = replace(
            web.merchants["local"].settings,
            asr=FileArtifact(Path("TEST-ONLY-NOT-LOADED"), "a" * 64),
        )
        web.recognizers["local"] = BlockingRecognizer()
        self.request("sessions", {})
        cookie = self.cookie
        result = []

        def transcribe():
            client = http.client.HTTPConnection(*self.server.server_address, timeout=5)
            try:
                client.request(
                    "POST",
                    "/api/local/transcribe",
                    body=json.dumps({"pcm_base64": "AAAAAA=="}),
                    headers={"Cookie": cookie, "Content-Type": "application/json"},
                )
                reply = client.getresponse()
                result.append((reply.status, json.loads(reply.read())))
            finally:
                client.close()

        thread = threading.Thread(target=transcribe)
        thread.start()
        self.assertTrue(entered.wait(2))
        self.assertEqual(self.request("cancel", {})[0], 200)
        thread.join(4)
        self.assertTrue(cancelled_seen.is_set())
        self.assertEqual(result[0][0], 409)
        self.assertNotIn("STALE TEST TRANSCRIPT", str(result))
        self.assertEqual(self.request("cart")[1]["items"], [])

    def test_unknown_historical_inventory_never_enables_add(self):
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE variants SET available=NULL,stock_quantity=NULL,price_freshness='stale'"
            )
        self.request("sessions", {})
        result = self.request("search", {"query": "backpack", "currency": "INR"})[1]
        self.assertFalse(any(row["can_add"] for row in result["items"]))
        row = result["items"][0]
        body = {
            "operation_id": str(uuid.uuid4()),
            "variant_id": row["variant_id"],
            "quantity": 1,
            "currency": "INR",
            "revision": row["revision"],
            "unit_price_minor": row["price_minor"],
        }
        self.assertEqual(self.request("cart/add", body)[0], 409)
        self.assertEqual(self.request("cart")[1]["items"], [])
