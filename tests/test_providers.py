"""Provider tests use scripted transport only, never real cloud credits or models."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tests.test_nlu import VOCAB, extraction
from voicecart.cloud import (
    DeepgramRecognizer,
    DeepgramSynthesizer,
    GroqInterpreter,
    HTTPSProvider,
)
from voicecart.composition import components
from voicecart.contracts import StageProviders, ValidatedIntentProvider
from voicecart.local_http import LocalServiceError
from voicecart.nlu import InterpretationError
from voicecart.policy import FallbackInterpreter, turn_deadline
from voicecart.settings import Settings


class ProviderContracts(unittest.TestCase):
    def settings(self):
        return Settings("host=127.0.0.1 dbname=TEST_ONLY", profile="demo-hybrid")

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
        transport.request.return_value = json.dumps(
            {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(extraction())},
                    }
                ]
            }
        ).encode()
        self.assertEqual(adapter.interpret("find backpack", VOCAB).kind, "search")
        budget.reserve.assert_called_once()
        raw = extraction(
            intent="add",
            query=None,
            category=None,
            add_evidence="add",
            identifier={"kind": "sku", "value": "TEST-ID", "evidence": "TEST-ID"},
        )
        transport.request.return_value = json.dumps(
            {
                "choices": [
                    {"finish_reason": "stop", "message": {"content": json.dumps(raw)}}
                ]
            }
        ).encode()
        with self.assertRaises(InterpretationError):
            adapter.interpret("add eleven TEST-ID", {})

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
