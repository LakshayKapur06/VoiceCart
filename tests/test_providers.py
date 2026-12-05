"""Provider tests use scripted transport only, never real cloud credits or models."""

import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

from tests.test_nlu import VOCAB, extraction
from voicecart.cloud import (
    GROQ_PROPERTIES,
    DeepgramRecognizer,
    DeepgramSynthesizer,
    GroqInterpreter,
    HTTPSProvider,
)
from voicecart.composition import components
from voicecart.contracts import StageProviders, ValidatedIntentProvider
from voicecart.local_http import LocalServiceError
from voicecart.nlu import InterpretationError
from voicecart.policy import FallbackInterpreter, remaining, turn_deadline
from voicecart.settings import Settings


def groq_reply(**fields):
    output = dict.fromkeys(GROQ_PROPERTIES) | {"unresolved": False} | fields
    return json.dumps(
        {
            "choices": [
                {"finish_reason": "stop", "message": {"content": json.dumps(output)}}
            ]
        }
    ).encode()


class ProviderContracts(unittest.TestCase):
    def settings(self):
        return Settings("host=127.0.0.1 dbname=TEST_ONLY", profile="demo-hybrid")

    def test_cloud_request_identifies_voicecart_to_provider(self):
        opener = Mock()
        response = opener.open.return_value
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = b"{}"
        with tempfile.TemporaryDirectory() as directory:
            key_file = Path(directory) / "test-key"
            key_file.write_text("test-key-only", encoding="utf-8")
            provider = HTTPSProvider(key_file, "https://api.groq.com", opener=opener)
            provider.request("/openai/v1/chat/completions", b"{}")
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_header("User-agent"), "VoiceCart")

    def test_groq_schema_failure_does_not_try_another_model(self):
        opener = Mock()
        opener.open.side_effect = urllib.error.HTTPError(
            "https://api.groq.com/openai/v1/chat/completions",
            400,
            "Bad Request",
            {},
            io.BytesIO(b'{"error":{"code":"json_validate_failed"}}'),
        )
        with tempfile.TemporaryDirectory() as directory:
            key_file = Path(directory) / "test-key"
            key_file.write_text("test-key-only", encoding="utf-8")
            transport = HTTPSProvider(key_file, "https://api.groq.com", opener=opener)
            groq = GroqInterpreter(
                self.settings(), None, transport=transport, budget=Mock()
            )
            local = Mock()
            with self.assertRaises(InterpretationError):
                FallbackInterpreter(groq, local).interpret("find backpack", VOCAB)
            local.interpret.assert_not_called()

    def test_unused_cloud_speech_settings_do_not_load_keys_for_injected_stages(self):
        recognizer, synthesizer = Mock(), Mock()
        settings = Settings(
            "host=127.0.0.1 dbname=TEST_ONLY",
            profile="demo-hybrid",
            deepgram_key_file=Path("TEST-unused-key-file"),
            cloud_stt=True,
            cloud_tts=True,
        )
        with (
            patch("voicecart.cloud.DeepgramRecognizer") as cloud_asr,
            patch("voicecart.cloud.DeepgramSynthesizer") as cloud_tts,
        ):
            _, _, app = components(
                settings, StageProviders(recognizer=recognizer, synthesizer=synthesizer)
            )
        cloud_asr.assert_not_called()
        cloud_tts.assert_not_called()
        self.assertIs(app.providers.recognizer, recognizer)
        self.assertIs(app.providers.synthesizer, synthesizer)

    def test_windows_utf8_bom_is_not_sent_as_part_of_the_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "TEST-key"
            path.write_text("TEST-only-key-value", encoding="utf-8-sig")
            transport = HTTPSProvider(path, "https://api.groq.com", opener=Mock())
            self.assertEqual(transport._key, "TEST-only-key-value")

    def test_malformed_response_bytes_use_declared_failure_contracts(self):
        for body in (b"not json", b"\xff", b"[]"):
            transport = Mock()
            transport.request.return_value = body
            with self.subTest(body=body), self.assertRaises(InterpretationError):
                GroqInterpreter(
                    self.settings(), None, transport=transport, budget=Mock()
                ).interpret("find backpack", VOCAB)
            with self.subTest(stt_body=body), self.assertRaises(LocalServiceError):
                DeepgramRecognizer(
                    self.settings(), None, transport=transport, budget=Mock()
                ).transcribe(b"\0\0", "TEST-turn")

    def test_cloud_intent_passes_shared_validator_and_rejects_omitted_quantity(self):
        transport, budget = Mock(), Mock()
        adapter = GroqInterpreter(
            self.settings(), None, transport=transport, budget=budget
        )
        transport.request.return_value = groq_reply(intent="search", query="backpack")
        self.assertEqual(adapter.interpret("find backpack", VOCAB).kind, "search")
        budget.reserve.assert_called_once()
        first_request = json.loads(transport.request.call_args.args[1])
        self.assertEqual(first_request["reasoning_effort"], "low")
        transport.request.return_value = groq_reply(
            intent="add",
            add_evidence="add",
            identifier_kind="sku",
            identifier_value="TEST-ID",
        )
        with self.assertRaises(InterpretationError):
            adapter.interpret("add eleven TEST-ID", {})
        next_request = json.loads(transport.request.call_args.args[1])
        self.assertEqual(
            next_request["response_format"], first_request["response_format"]
        )

    def test_groq_literal_price_and_attributes_use_shared_validator(self):
        transport = Mock()
        adapter = GroqInterpreter(
            self.settings(), None, transport=transport, budget=Mock()
        )
        utterance = "Show black backpacks at most 875 rupees"
        transport.request.return_value = groq_reply(intent="search")
        intent = adapter.interpret(utterance, VOCAB)
        self.assertEqual(intent.constraints.category, "backpack")
        self.assertEqual(intent.constraints.colour, "black")
        self.assertEqual(intent.constraints.price_limit.amount.minor_units, 87500)
        self.assertEqual(intent.constraints.price_limit.operator.value, "lte")
        with self.assertRaises(InterpretationError):
            adapter.interpret(utterance + " and under 900 rupees", VOCAB)

    def test_groq_repairs_literal_imperative_but_rejects_missing_exact_reference(self):
        transport = Mock()
        adapter = GroqInterpreter(
            self.settings(), None, transport=transport, budget=Mock()
        )
        transport.request.return_value = groq_reply(
            intent="add",
            quantity_value=17,
            quantity_evidence="seventeen units",
            identifier_kind="variant_id",
            identifier_value="TEST-ID",
        )
        intent = adapter.interpret(
            "Put seventeen units of variant ID TEST-ID in my cart", VOCAB
        )
        self.assertEqual(intent.quantity, 17)
        self.assertEqual(intent.search.identifier.value, "TEST-ID")
        transport.request.return_value = groq_reply(intent="add")
        with self.assertRaises(InterpretationError):
            adapter.interpret("Add variant ID backpack-7", VOCAB)
        with self.assertRaises(InterpretationError):
            adapter.interpret("Please do not add a backpack", VOCAB)

    def test_refusal_truncation_and_malformed_output_never_authorize(self):
        for reply in (
            {"choices": []},
            {"choices": [{"finish_reason": "length", "message": {}}]},
            {"choices": [{"finish_reason": "stop", "message": {"refusal": "TEST"}}]},
        ):
            transport = Mock()
            transport.request.return_value = json.dumps(reply).encode()
            with self.subTest(reply=reply), self.assertRaises(InterpretationError):
                GroqInterpreter(
                    self.settings(), None, transport=transport, budget=Mock()
                ).interpret("backpack", VOCAB)

    def test_fallback_only_for_transport_not_semantic_rejection(self):
        primary, local = Mock(), Mock()
        provider = FallbackInterpreter(primary, local)
        primary.interpret.side_effect = InterpretationError("TEST ambiguity")
        with self.assertRaises(InterpretationError):
            provider.interpret("ambiguous", {})
        local.interpret.assert_not_called()
        primary.interpret.side_effect = LocalServiceError("TEST outage")
        provider.interpret("find", {})
        local.interpret.assert_called_once()
        with turn_deadline(0), self.assertRaises(TimeoutError):
            provider.interpret("expired", {})

    def test_hybrid_intent_reserves_time_for_its_local_fallback(self):
        primary, local = Mock(), Mock()
        samples = []

        def timeout(*args):
            samples.append(remaining())
            raise TimeoutError("TEST primary timeout")

        primary.interpret.side_effect = timeout
        local.interpret.side_effect = lambda *args: samples.append(remaining())
        with turn_deadline(4):
            FallbackInterpreter(primary, local).interpret("find backpack", VOCAB)
        self.assertLessEqual(samples[0], 2)
        self.assertGreater(samples[1], 3)

    def test_core_local_ignores_cloud_keys_and_accepts_independent_overrides(self):
        interpreter, encoder, catalogue, source, recognizer, synthesizer = (
            Mock() for _ in range(6)
        )
        stages = StageProviders(
            interpreter=interpreter,
            encoder=encoder,
            catalogue=catalogue,
            source=source,
            recognizer=recognizer,
            synthesizer=synthesizer,
        )
        _, selected, app = components(
            Settings("host=127.0.0.1 dbname=TEST_ONLY"), stages
        )
        self.assertIs(selected, encoder)
        self.assertIs(app.catalogue, catalogue)
        self.assertIs(app.source, source)
        self.assertIs(app.providers.recognizer, recognizer)
        self.assertIs(app.providers.synthesizer, synthesizer)

    def test_supplied_llm_json_is_independently_validated(self):
        adapter = ValidatedIntentProvider(
            lambda text, vocabulary: extraction(extra="TEST injection")
        )
        with self.assertRaises(InterpretationError):
            adapter.interpret("backpack", VOCAB)

    def test_speech_uses_final_transcript_and_declared_pcm(self):
        transport, budget = Mock(), Mock()
        transport.request.return_value = json.dumps(
            {"results": {"channels": [{"alternatives": [{"transcript": "backpack"}]}]}}
        ).encode()
        final = DeepgramRecognizer(
            self.settings(), None, transport=transport, budget=budget
        ).transcribe(b"\0\0" * 16000, "TEST-turn")
        self.assertEqual(final.text, "backpack")
        transport.request.return_value = b"\0\0" * 240
        chunks = list(
            DeepgramSynthesizer(
                self.settings(), None, transport=transport, budget=budget
            ).synthesize("TEST verified text")
        )
        self.assertEqual(chunks[0].sample_rate_hz, 24000)
