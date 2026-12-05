"""Regression cases for audited safety boundaries; no model or merchant calls."""

import hashlib
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from tests import test_application as application_tests
from tests.database_support import fabricated_document
from tests.test_nlu import extraction
from voicecart.admin import authorized
from voicecart.application import ShoppingApplication
from voicecart.cart import CartError
from voicecart.cart_management import CartManagement
from voicecart.cloud import DatabaseBudget
from voicecart.database import DatabaseUnavailable
from voicecart.http_security import AccessDenied
from voicecart.ingestion import ImportValidationError, parse_import
from voicecart.local_http import LocalServiceError
from voicecart.nlu import InterpretationError, validate_interpretation
from voicecart.sessions import SessionError


class QuantityOmissionTests(unittest.TestCase):
    def request(self, **changes):
        return extraction(
            intent="add",
            query=None,
            category=None,
            add_evidence="add",
            identifier={
                "kind": "variant_id",
                "value": "SKU-123",
                "evidence": "SKU-123",
            },
            **changes,
        )

    def test_explicit_quantity_cannot_be_dropped_or_replaced_by_budget(self):
        for amount in (
            "zero",
            "eleven",
            "nineteen",
            "twenty-one",
            "ninety nine",
            "100",
            "-1",
            "half",
            "a dozen",
        ):
            with self.subTest(amount=amount), self.assertRaises(InterpretationError):
                validate_interpretation(self.request(), f"add {amount} SKU-123", {})
        with self.assertRaises(InterpretationError):
            validate_interpretation(
                self.request(quantity={"value": 1, "evidence": "one"}),
                "add eleven SKU-123, one please",
                {},
            )

    def test_matching_quantity_and_identifier_digits_remain_supported(self):
        raw = self.request(quantity={"value": 21, "evidence": "twenty-one"})
        self.assertEqual(
            validate_interpretation(raw, "add twenty-one SKU-123", {}).quantity, 21
        )
        self.assertEqual(
            validate_interpretation(self.request(), "add SKU-123", {}).quantity, 1
        )

    def test_postfix_quantity_must_not_be_silently_ignored(self):
        for text in ("add SKU-123 quantity eleven", "add SKU-123 eleven times"):
            with self.subTest(text=text), self.assertRaises(InterpretationError):
                validate_interpretation(self.request(), text, {})


class DurableRecoveryTests(unittest.TestCase):
    setUpClass = classmethod(
        application_tests.ApplicationSystemTests.setUpClass.__func__
    )
    setUp = application_tests.ApplicationSystemTests.setUp

    def test_temporary_database_failure_can_recover_even_if_an_old_response_saved_it(
        self,
    ):
        turn = self.app.begin(self.session)
        request = str(uuid.uuid4())
        text = "cheapest black backpack under 2000 and add"
        original_final = self.app.final

        def return_unverified_after_commit(*args, **kwargs):
            committed = original_final(*args, **kwargs)
            self.assertEqual(committed.code, "added")
            return replace(committed, code="database_unavailable", receipt=None)

        with patch.object(
            self.app, "final", side_effect=return_unverified_after_commit
        ):
            result = self.app.instruction(self.session, request, turn, text)
        self.assertEqual(result.code, "database_unavailable")
        self.assertIsNone(self.app.requests.lookup(self.session, request)["response"])

        # Exercise the existing on-disk shape from a process predating the fix.
        self.app.requests.finish(self.session, request, result)
        recovered = self.app.instruction_status(self.session, request, cancel=True)
        self.assertEqual(recovered.code, "added")
        self.assertEqual(recovered.receipt.variant_id, "v-cheap")
        self.assertEqual(self.app.cart.items(self.session), {"v-cheap": 1})
        self.assertEqual(
            self.app.instruction(self.session, request, turn, text), recovered
        )

    def test_response_loss_and_restart_replay_original_receipt_without_inference(self):
        turn = self.app.begin(self.session)
        request = str(uuid.uuid4())
        text = "cheapest black backpack under 2000 and add"
        with (
            patch.object(
                self.app.requests,
                "finish",
                side_effect=DatabaseUnavailable("TEST lost reply"),
            ),
            self.assertRaises(DatabaseUnavailable),
        ):
            self.app.instruction(self.session, request, turn, text)
        restarted = ShoppingApplication(self.database, None)
        recovered = restarted.instruction(self.session, request, turn, text)
        self.assertEqual(recovered.code, "added")
        self.assertEqual(restarted.cart.items(self.session), {"v-cheap": 1})
        self.assertEqual(
            restarted.instruction(self.session, request, turn, text).receipt,
            recovered.receipt,
        )
        with self.assertRaises(SessionError):
            restarted.instruction(self.session, request, turn, "different content")

    def test_cancel_registered_request_fences_delayed_mutation(self):
        turn = self.app.begin(self.session)
        request = str(uuid.uuid4())
        self.app.requests.register(self.session, request, turn, "find backpack")
        self.assertEqual(
            self.app.instruction_status(self.session, request, cancel=True).code,
            "cancelled",
        )
        self.assertFalse(self.app.sessions.is_active(self.session, turn))
        self.assertEqual(self.app.cart.items(self.session), {})

    def test_repeat_survives_process_restart(self):
        result = self.app.text(self.session, "find backpack")
        self.assertEqual(
            ShoppingApplication(self.database, None).repeat(self.session), result
        )

    def test_expired_request_settles_without_cancelling_the_newer_turn(self):
        turn = self.app.begin(self.session)
        request = str(uuid.uuid4())
        self.app.requests.register(self.session, request, turn, "find backpack")
        self.assertEqual(
            self.app.instruction_status(self.session, request).code, "request_pending"
        )
        current = self.app.begin(self.session)
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE assistant_requests SET created_at=now()-interval '3 minutes' WHERE request_id=%s",
                (request,),
            )
        restarted = ShoppingApplication(self.database, None)
        self.assertEqual(
            restarted.instruction_status(self.session, request).code, "interrupted"
        )
        self.assertEqual(
            restarted.instruction_status(self.session, request).code, "interrupted"
        )
        self.assertTrue(restarted.sessions.is_active(self.session, current))
        self.assertEqual(restarted.cart.items(self.session), {})

    def test_changed_adjustment_cannot_borrow_old_receipt_during_outage(self):
        self.app.text(self.session, "cheapest black backpack under 2000 and add")
        management = CartManagement(self.database)
        operation = str(uuid.uuid4())
        management.set_quantity(self.session, operation, "v-cheap", 2, "INR")
        original = self.database.connect
        calls = 0

        @contextmanager
        def first_connection_fails():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise DatabaseUnavailable("TEST pre-transaction outage")
            with original() as connection:
                yield connection

        with (
            patch.object(self.database, "connect", first_connection_fails),
            self.assertRaises(CartError),
        ):
            management.set_quantity(self.session, operation, "v-cheap", 3, "INR")
        self.assertEqual(management.overview(self.session)["items"][0]["quantity"], 2)

    def test_filtered_snapshot_contains_only_requested_rows_and_preserves_state(self):
        complete = self.database.snapshot()
        subset = self.database.snapshot(variant_ids=["v-cheap"])
        self.assertEqual(
            [item.variant.variant_id for item in subset.items], ["v-cheap"]
        )
        self.assertEqual(subset.state, complete.state)
        self.assertEqual(self.database.snapshot(variant_ids=[]).items, ())

    def test_cloud_budget_survives_new_adapter_and_rejects_exhausted_cap(self):
        scope = "TEST-budget-" + uuid.uuid4().hex
        budget = DatabaseBudget(self.database, scope, requests=3, units=20)
        budget.reserve(7)
        budget.reserve(7)
        with self.assertRaises(LocalServiceError):
            budget.reserve(7)
        restarted = DatabaseBudget(self.database, scope, requests=3, units=20)
        restarted.reserve(6)
        with self.assertRaises(LocalServiceError):
            restarted.reserve(0)
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT requests,units FROM provider_budget WHERE scope=%s", (scope,)
            ).fetchone()
        self.assertEqual((row["requests"], row["units"]), (3, 20))

    def test_concurrent_cloud_reservations_cannot_overspend_database_cap(self):
        scope = "TEST-budget-" + uuid.uuid4().hex

        def reserve(_):
            try:
                DatabaseBudget(self.database, scope, requests=7, units=20).reserve(3)
                return True
            except LocalServiceError:
                return False

        with ThreadPoolExecutor(max_workers=4) as workers:
            outcomes = list(workers.map(reserve, range(10)))
        self.assertEqual(sum(outcomes), 6)
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT requests,units FROM provider_budget WHERE scope=%s", (scope,)
            ).fetchone()
        self.assertEqual((row["requests"], row["units"]), (6, 18))


class BoundaryContracts(unittest.TestCase):
    def test_malformed_nested_images_rejected_before_publication(self):
        for images in ("bad", [None], [{"large": 5}], [{"large": "x" * 4001}]):
            document = fabricated_document()
            document["metadata"] = {
                document["products"][0]["product_id"]: {
                    "images": images,
                    "source_url": "https://example.invalid/test-fixture",
                    "source_record_id": "TEST-only",
                }
            }
            with (
                self.subTest(images=repr(images)[:30]),
                self.assertRaises(ImportValidationError),
            ):
                parse_import(document)

    def test_integration_key_cannot_reach_admin_authority(self):
        merchant = SimpleNamespace(
            admin_hash=hashlib.sha256(b"TEST-admin").hexdigest(),
            integration_hash=hashlib.sha256(b"TEST-integration").hexdigest(),
        )
        handler = SimpleNamespace(
            headers={"Authorization": "Bearer TEST-integration"},
            server=SimpleNamespace(
                application=SimpleNamespace(merchants={"local": merchant})
            ),
        )
        authorized(handler, "local", scope="integration")
        with self.assertRaises(AccessDenied):
            authorized(handler, "local")
