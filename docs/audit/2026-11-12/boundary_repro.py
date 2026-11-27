"""Audit-only dummy inputs; no database, network, secrets or merchant writes."""

import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.evidence import test_counts
from voicecart.cart_management import CartManagement
from voicecart.database import DatabaseUnavailable
from voicecart.ingestion import parse_import
from voicecart.nlu import validate_interpretation


class UnavailableDatabase:
    def connect(self):
        raise DatabaseUnavailable("AUDIT simulated unavailable first connection")


operation = "12345678-1234-4234-8234-123456789abc"
management = CartManagement(UnavailableDatabase())
old_receipt = {
    "operation_id": operation,
    "variant_id": "AUDIT-OLD",
    "quantity": 1,
    "status": "committed",
    "kind": "set_quantity",
}
management.receipt = lambda session, op: old_receipt
recovered = management.set_quantity("AUDIT-SESSION", operation, "AUDIT-NEW", 2, "INR")
assert recovered["variant_id"] == "AUDIT-OLD"

document = {
    "schema_version": 1,
    "revision": "AUDIT-1",
    "previous_revision": "unpopulated",
    "coverage": "partial",
    "source": "FABRICATED AUDIT INPUT",
    "valid_until": "2099-01-01T00:00:00Z",
    "products": [{"product_id": "AUDIT-P", "name": "AUDIT ONLY"}],
    "variants": [{"variant_id": "AUDIT-V", "product_id": "AUDIT-P"}],
    "metadata": {
        "AUDIT-P": {
            "source_url": "https://example.invalid/audit",
            "source_record_id": "AUDIT-P",
            "images": {"wrong": "shape"},
        }
    },
}
bundle = parse_import(document)
assert isinstance(bundle.metadata["AUDIT-P"]["images"], dict)

raw_intent = dict(
    intent="add",
    query=None,
    category=None,
    colour=None,
    size=None,
    price=None,
    quantity=None,
    identifier={"kind": "variant_id", "value": "AUDIT-V", "evidence": "AUDIT-V"},
    ordinal=None,
    objective="best_match",
    add_evidence="add",
    unresolved=[],
)
quantity_observations = []
for text in ("add eleven AUDIT-V", "add zero AUDIT-V"):
    intent = validate_interpretation(raw_intent, text, {})
    assert intent.explicit_add and intent.quantity == 1
    quantity_observations.append(
        {
            "text": text,
            "accepted_quantity": intent.quantity,
            "explicit_add": intent.explicit_add,
        }
    )


class SkippedClass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise unittest.SkipTest("AUDIT intentional class skip")

    def test_never_runs(self):
        raise AssertionError("not reached")


class Passed(unittest.TestCase):
    def test_pass(self):
        pass


stream = io.StringIO()
suite = unittest.TestSuite(
    [
        unittest.defaultTestLoader.loadTestsFromTestCase(c)
        for c in (SkippedClass, Passed)
    ]
)
result = unittest.TextTestRunner(stream=stream).run(suite)
parsed = test_counts(stream.getvalue())
assert result.testsRun == 1 and len(result.skipped) == 1
assert parsed["passed"] == 0
print(
    json.dumps(
        {
            "scope": "Dummy/stubbed audit harness; no real SQL or provider traffic",
            "VC-04": {
                "observed": "Uncertainty recovery returned an old receipt for a different variant/quantity",
                "receipt": recovered,
            },
            "VC-05": {
                "observed": "Import accepted images object although frontend requires an array"
            },
            "VC-09": {
                "observed": "Evidence parser reports zero passes for one passed method plus one class setup skip",
                "unittest_testsRun": result.testsRun,
                "actual_passed_methods": 1,
                "parsed": parsed,
            },
            "VC-18": {
                "observed": "Explicit spoken quantities silently defaulted to one when extractor omitted quantity",
                "cases": quantity_observations,
            },
        },
        indent=2,
    )
)
