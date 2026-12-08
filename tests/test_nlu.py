"""Fabricated extraction fixtures and a real loopback HTTP boundary, not model quality evidence."""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from voicecart.domain import PriceOperator, RetrievalRoute
from voicecart.local_http import LocalJSONClient, LocalServiceError, strict_json
from voicecart.nlu import (
    InterpretationError,
    OllamaInterpreter,
    SearchClarification,
    numbered_add,
    rupees_to_minor,
    structured_demo_search,
    validate_interpretation,
)

VOCAB = {
    "category": {"backpack": "backpack", "backpacks": "backpack"},
    "colour": {"black": "black", "blue": "blue"},
    "size": {"medium": "medium"},
}


def extraction(**changes):
    fields = dict(
        intent="search",
        query="backpack",
        category={"value": "backpack", "evidence": "backpack"},
        colour=None,
        size=None,
        price=None,
        quantity=None,
        identifier=None,
        ordinal=None,
        objective="best_match",
        add_evidence=None,
        unresolved=[],
    )
    fields.update(changes)
    return fields


class InterpretationTests(unittest.TestCase):
    def test_demo_grammar_handles_known_category_bound_but_never_an_add(self):
        intent = structured_demo_search("Find backpacks under 2,500 rupees.", VOCAB)
        self.assertIsNotNone(intent)
        self.assertEqual(intent.search.route, RetrievalRoute.STRUCTURED)
        self.assertEqual(
            intent.search.constraints.price_limit.amount.minor_units, 250000
        )
        self.assertFalse(intent.explicit_add)
        with self.assertRaisesRegex(
            InterpretationError, "Confirm whether the amount is in rupees"
        ):
            structured_demo_search("Find backpacks under 2,500 rubies.", VOCAB)
        for phrase in (
            "Find backpacks above 2500 rupees",
            "Find backpacks under 2500 rupees and add it",
            "Show waterproof backpacks",
            "Find backpacks under 10 dollars",
        ):
            self.assertIsNone(structured_demo_search(phrase, VOCAB), phrase)

    def test_structured_and_discovery_scopes_remain_distinct(self):
        result = validate_interpretation(extraction(), "find backpack", VOCAB)
        self.assertEqual(result.search.route, RetrievalRoute.STRUCTURED)
        result = validate_interpretation(
            extraction(query="backpack for college"), "find backpack for college", VOCAB
        )
        self.assertEqual(result.search.route, RetrievalRoute.DISCOVERY)
        # The extractor cannot drop an unsupported adjective and upgrade scope.
        result = validate_interpretation(
            extraction(), "find waterproof backpack", VOCAB
        )
        self.assertEqual(result.search.route, RetrievalRoute.DISCOVERY)
        self.assertIn("waterproof", result.search.semantic_query)

    def test_demo_descriptive_search_keeps_known_facts_and_ranks_the_purpose(self):
        vocab = dict(
            VOCAB,
            category={
                **VOCAB["category"],
                "lamp": "lamp",
                "lamps": "lamp",
                "desk": "desk",
            },
        )
        for phrase, category, colour, query in (
            (
                "Find lamps under ₹2,500 for a small desk.",
                "lamp",
                None,
                "lamp a small desk",
            ),
            (
                "Compact desk lamp for a study space under ₹2,500",
                "lamp",
                None,
                "compact desk lamp a study space",
            ),
            (
                "Show black backpacks for college under 2,500 rupees",
                "backpack",
                "black",
                "backpack college",
            ),
        ):
            with self.subTest(phrase=phrase):
                intent = structured_demo_search(phrase, vocab)
                self.assertFalse(intent.explicit_add)
                self.assertEqual(intent.search.route, RetrievalRoute.DISCOVERY)
                self.assertEqual(intent.search.semantic_query, query)
                constraints = intent.search.constraints
                self.assertEqual(constraints.category, category)
                self.assertEqual(constraints.colour, colour)
                self.assertEqual(constraints.price_limit.amount.minor_units, 250000)
                self.assertEqual(constraints.price_limit.operator, PriceOperator.LT)

        for phrase in (
            "Find lamps for children under five",
            "Find lamps under 2500 or under 3000 rupees",
            "Find lamps for desks without a cord",
            "Find lamps for desks and buy the second",
            "Find lamps for desks under 2500 rupees and add one",
            "Find lamps for desks with quantity two",
            "Find lamps for desks size medium",
            "Find lamps under 2,50 for desks",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(structured_demo_search(phrase, vocab))

    def test_demo_eyewear_clarification_only_offers_catalogue_categories(self):
        phrase = "Goggles for summer at most ₹2,500"
        no_eyewear = structured_demo_search(phrase, VOCAB)
        self.assertIsInstance(no_eyewear, SearchClarification)
        self.assertIn("no matching eyewear category", no_eyewear.message)
        self.assertEqual(no_eyewear.choices, ())

        vocab = dict(
            VOCAB, category={"sunglasses": "sunglasses", "spectacles": "spectacles"}
        )
        result = structured_demo_search(phrase, vocab)
        self.assertEqual(
            [label for label, _ in result.choices],
            ["Sunglasses", "Prescription glasses"],
        )
        for (_, query), category in zip(
            result.choices, ("sunglasses", "spectacles"), strict=True
        ):
            choice = structured_demo_search(query, vocab)
            self.assertEqual(choice.search.constraints.category, category)
            self.assertEqual(
                choice.search.constraints.price_limit.amount.minor_units, 250000
            )
            self.assertEqual(
                choice.search.constraints.price_limit.operator, PriceOperator.LTE
            )
            self.assertIn("summer", choice.search.semantic_query)
            self.assertFalse(choice.explicit_add)

    def test_integer_money_and_strict_inclusive_bounds(self):
        for phrase, amount, operator in (
            ("under 2,000", "2000", "lt"),
            ("at most two thousand", "two thousand", "lte"),
        ):
            raw = extraction(
                price={"amount": amount, "operator": operator, "evidence": phrase}
            )
            result = validate_interpretation(
                raw, f"find backpack {phrase} rupees", VOCAB
            )
            self.assertEqual(
                result.search.constraints.price_limit.amount.minor_units, 200000
            )
            self.assertEqual(
                result.search.constraints.price_limit.operator, PriceOperator(operator)
            )
        self.assertEqual(rupees_to_minor("1,50,000.25"), 15000025)
        for invalid in (
            "12,34",
            "1.001",
            "NaN",
            "-1",
            "one million",
            "one two",
            "one hundred hundred",
            "two thousand one lakh",
        ):
            with (
                self.subTest(invalid=invalid),
                self.assertRaises((ValueError, TypeError)),
            ):
                rupees_to_minor(invalid)

    def test_critical_field_loss_and_operator_drift_are_rejected(self):
        price = {"amount": "2000", "operator": "lt", "evidence": "under 2000"}
        for changed in (
            None,
            {**price, "operator": "lte"},
            {**price, "amount": "20000"},
        ):
            with self.subTest(changed=changed), self.assertRaises(InterpretationError):
                validate_interpretation(
                    extraction(price=changed), "backpack under 2000", VOCAB
                )
        with self.assertRaises(InterpretationError):
            validate_interpretation(extraction(), "cheapest backpack", VOCAB)
        with self.assertRaises(InterpretationError):
            validate_interpretation(extraction(), "black backpack", VOCAB)

    def test_negation_cannot_authorize_add_or_invert_colour(self):
        raw = extraction(intent="search_and_add", add_evidence="add")
        for text in (
            "find backpack but don't add",
            "never add backpack",
            "find backpack without adding to cart",
        ):
            with self.subTest(text=text), self.assertRaises(InterpretationError):
                validate_interpretation(raw, text, VOCAB)
        raw = extraction(colour={"value": "blue", "evidence": "blue"})
        with self.assertRaises(InterpretationError):
            validate_interpretation(raw, "backpack not blue", VOCAB)

    def test_bool_extra_keys_and_fabricated_evidence_are_rejected(self):
        for raw in (
            extraction(extra="execute sql"),
            extraction(quantity={"value": True, "evidence": "one"}),
            extraction(category={"value": "backpack", "evidence": "shirt"}),
            extraction(unresolved=["size"]),
        ):
            with self.subTest(raw=raw), self.assertRaises(InterpretationError):
                validate_interpretation(raw, "find backpack", VOCAB)

    def test_quantity_and_total_budget_semantics(self):
        raw = extraction(
            intent="search_and_add",
            add_evidence="add",
            quantity={"value": 2, "evidence": "two"},
            price={"amount": "100.01", "operator": "lt", "evidence": "under 100.01"},
        )
        result = validate_interpretation(
            raw, "add two backpack under 100.01 total", VOCAB
        )
        self.assertEqual(result.search.constraints.price_limit.amount.minor_units, 5001)
        with self.assertRaises(InterpretationError):
            validate_interpretation(raw, "add two backpack under 100.01", VOCAB)
        raw["quantity"] = None
        with self.assertRaises(InterpretationError):
            validate_interpretation(raw, "add two backpack under 100.01 each", VOCAB)

    def test_exact_identifier_and_ordinal_require_literal_evidence(self):
        raw = extraction(
            intent="add",
            query=None,
            category=None,
            add_evidence="add",
            identifier={
                "kind": "sku",
                "value": "SKU-BLK-101",
                "evidence": "SKU-BLK-101",
            },
        )
        result = validate_interpretation(raw, "add SKU-BLK-101", VOCAB)
        self.assertEqual(result.search.identifier.value, "SKU-BLK-101")
        raw["identifier"]["value"] = "SKU-BLK-10"
        with self.assertRaises(InterpretationError):
            validate_interpretation(raw, "add SKU-BLK-101", VOCAB)
        raw = extraction(
            intent="add",
            query=None,
            category=None,
            add_evidence="add",
            ordinal={"value": 2, "evidence": "second"},
        )
        result = validate_interpretation(raw, "add second", VOCAB)
        self.assertEqual(result.ordinal, 2)
        self.assertIsNone(result.search)
        with self.assertRaises(InterpretationError):
            validate_interpretation(raw, "add the first or second product", VOCAB)

    def test_direct_numbered_add_requires_one_complete_command(self):
        for text, ordinal in (
            ("Add the second product to the cart.", 2),
            ("  PLEASE, put the 1st item into my cart!  ", 1),
            ("add third, please", 3),
        ):
            with self.subTest(text=text):
                result = numbered_add(text)
                self.assertEqual(result.ordinal, ordinal)
                self.assertEqual(result.quantity, 1)
        for text in (
            "do not add the first product",
            "add the first or second product",
            "add the first and second products",
            "add the second product if it is blue",
            "add two of the second product",
            "add the 2rd item",
        ):
            with self.subTest(text=text):
                self.assertIsNone(numbered_add(text))

    def test_action_evidence_cannot_be_a_substring_of_address(self):
        raw = extraction(
            intent="add",
            query=None,
            category=None,
            add_evidence="add",
            identifier={"kind": "sku", "value": "SKU-BEST", "evidence": "SKU-BEST"},
        )
        with self.assertRaises(InterpretationError):
            validate_interpretation(raw, "SKU-BEST address", VOCAB)

    def test_unknown_currency_and_ambiguous_bounds_need_clarification(self):
        for text in (
            "backpack under 20 dollars",
            "backpack under 1000 at most 1500",
            "backpack budget 1500",
        ):
            with self.subTest(text=text), self.assertRaises(InterpretationError):
                validate_interpretation(extraction(), text, VOCAB)

    def test_control_requests_are_narrow_and_do_not_reuse_search_state(self):
        result = validate_interpretation(extraction(intent="cancel"), "cancel", VOCAB)
        self.assertEqual(result.kind, "cancel")
        self.assertIsNone(result.search)
        with self.assertRaises(InterpretationError):
            validate_interpretation(
                extraction(intent="repeat"), "repeat add backpack", VOCAB
            )


class LocalTransportTests(unittest.TestCase):
    def test_external_url_credentials_paths_and_nonfinite_timeouts_rejected(self):
        for url in (
            "https://example.com",
            "http://192.168.1.1:11434",
            "http://user:pass@localhost",
            "http://localhost/api",
            "http://localhost?x=1",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                LocalJSONClient(url)
        with self.assertRaises(ValueError):
            LocalJSONClient(timeout=float("nan"))
        for data in ('{"x":1,"x":2}', '{"x":NaN}'):
            with self.assertRaises(ValueError):
                strict_json(data)


class OllamaProtocolIntegrationTests(unittest.TestCase):
    """Actual HTTP requests to a scripted server; no actual neural model runs."""

    @classmethod
    def setUpClass(cls):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                data = {"models": [{"name": "fixture-model", "digest": "a" * 64}]}
                self.reply(data)

            def do_POST(self):
                self.server.payload = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"]))
                )
                self.reply(self.server.result)

            def reply(self, data):
                body = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.client = LocalJSONClient(
            f"http://127.0.0.1:{cls.server.server_port}", timeout=2
        )

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(2)

    def setUp(self):
        self.server.result = {
            "done": True,
            "done_reason": "stop",
            "response": json.dumps(extraction()),
        }

    def test_actual_transport_schema_and_independent_validation(self):
        interpreter = OllamaInterpreter(self.client, "fixture-model", "a" * 64)
        self.assertEqual(interpreter.interpret("find backpack", VOCAB).kind, "search")
        self.assertFalse(self.server.payload["stream"])
        self.assertFalse(self.server.payload["format"]["additionalProperties"])
        self.assertEqual(self.server.payload["options"]["num_predict"], 768)

    def test_embedding_http_shape_and_generation_are_checked(self):
        from voicecart.embeddings import EncoderSpec, OllamaEncoder

        self.server.result = {"embeddings": [[3, 4]]}
        spec = EncoderSpec("fixture-model", "a" * 64, 2)
        encoder = OllamaEncoder(self.client, spec)
        self.assertEqual(encoder.encode(["college backpack"]), [(0.6, 0.8)])
        self.assertFalse(self.server.payload["truncate"])
        self.server.result = {"embeddings": [[1]]}
        with self.assertRaises(LocalServiceError):
            encoder.encode(["backpack"])

    def test_explicit_metadata_encoder_prefix_preserves_small_token_budget(self):
        from voicecart.embeddings import EncoderSpec, OllamaEncoder

        self.server.result = {"embeddings": [[3, 4]]}
        encoder = OllamaEncoder(
            self.client,
            EncoderSpec(
                "fixture-model",
                "a" * 64,
                2,
                serializer="metadata-prefix-256utf8bytes-v1",
            ),
        )
        encoder.encode(["document " * 1000])
        self.assertLessEqual(len(self.server.payload["input"][0].encode()), 256)
        self.assertFalse(self.server.payload["truncate"])

    def test_wrong_digest_or_truncated_generation_never_returns_plan(self):
        with self.assertRaises(LocalServiceError):
            OllamaInterpreter(self.client, "fixture-model", "b" * 64).interpret(
                "find backpack", VOCAB
            )
        for result in (
            {"done": False},
            {"done": True, "done_reason": "length", "response": "{}"},
        ):
            self.server.result = result
            with self.assertRaises(LocalServiceError):
                OllamaInterpreter(self.client, "fixture-model", "a" * 64).interpret(
                    "find backpack", VOCAB
                )

    def test_malformed_model_json_and_extra_fields_never_returns_plan(self):
        for response in (
            "not json",
            json.dumps(extraction(extra="SQL")),
            '{"intent":"search","intent":"add"}',
        ):
            self.server.result["response"] = response
            with self.assertRaises(InterpretationError):
                OllamaInterpreter(self.client, "fixture-model", "a" * 64).interpret(
                    "find backpack", VOCAB
                )


class LiteralSchemaTests(unittest.TestCase):
    def test_evidence_enums_are_independent_and_base_schema_is_unchanged(self):
        from voicecart.nlu import SCHEMA, extraction_schema

        schema = extraction_schema(
            "red bags under 1,000 rupees",
            {"category": {"bags": "bag"}, "colour": {"red": "red"}},
        )
        fields = schema["properties"]
        self.assertEqual(fields["category"]["properties"]["evidence"]["enum"], ["bags"])
        self.assertEqual(fields["category"]["properties"]["value"]["enum"], ["bag"])
        self.assertEqual(
            fields["price"]["anyOf"][0]["properties"]["amount"]["enum"], ["1,000"]
        )
        self.assertNotIn(
            "enum",
            SCHEMA["properties"]["category"]["anyOf"][0]["properties"]["evidence"],
        )
