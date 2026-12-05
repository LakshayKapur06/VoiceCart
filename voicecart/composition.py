"""One construction point shared by CLI, web and in-process merchant integrations."""

from typing import Any

from voicecart.application import ShoppingApplication
from voicecart.contracts import StageProviders
from voicecart.database import Database
from voicecart.embeddings import OllamaEncoder
from voicecart.local_http import LocalJSONClient
from voicecart.nlu import OllamaInterpreter
from voicecart.policy import FallbackInterpreter, SpeechStage
from voicecart.search import PostgresCatalogue


class LazySpeech:
    """Loading a large speech model waits until it is actually used."""

    def __init__(self, factory):
        import threading

        self.factory, self.value = factory, None
        self.lock = threading.Lock()

    def load(self):
        with self.lock:
            if self.value is None:
                self.value = self.factory()
            return self.value

    def transcribe(self, *args, **kwargs):
        return self.load().transcribe(*args, **kwargs)

    def synthesize(self, text):
        yield from self.load().synthesize(text)


def components(settings, providers=None):
    stages = providers or StageProviders()
    database = Database(settings.database_url)
    client = LocalJSONClient(
        settings.ollama_url, timeout=settings.timeout_seconds, max_bytes=1048576
    )
    local_intent = (
        OllamaInterpreter(client, settings.nlu_model, settings.nlu_digest)
        if settings.nlu_model and settings.nlu_digest
        else None
    )
    encoder = stages.encoder or (
        OllamaEncoder(client, settings.encoder) if settings.encoder else None
    )
    interpreter = stages.interpreter or local_intent
    from voicecart.voice import PiperSynthesizer, WhisperRecognizer

    recognizer: Any = (
        LazySpeech(lambda: WhisperRecognizer(settings.asr)) if settings.asr else None
    )
    synthesizer: Any = (
        LazySpeech(lambda: PiperSynthesizer(settings.voice, settings.voice_config))
        if settings.voice and settings.voice_config
        else None
    )
    if settings.profile == "demo-hybrid":
        from voicecart.cloud import (
            DeepgramRecognizer,
            DeepgramSynthesizer,
            GroqInterpreter,
        )

        if settings.groq_key_file and stages.interpreter is None:
            interpreter = FallbackInterpreter(
                GroqInterpreter(settings, database), local_intent
            )
        if settings.deepgram_key_file:
            if settings.cloud_stt and stages.recognizer is None:
                recognizer = SpeechStage(
                    DeepgramRecognizer(settings, database), recognizer, kind="asr"
                )
            if settings.cloud_tts and stages.synthesizer is None:
                synthesizer = SpeechStage(
                    DeepgramSynthesizer(settings, database), synthesizer, kind="tts"
                )
    elif interpreter:
        interpreter = FallbackInterpreter(interpreter)
    stages.recognizer = stages.recognizer or (
        SpeechStage(recognizer, kind="asr")
        if recognizer and not isinstance(recognizer, SpeechStage)
        else recognizer
    )
    stages.synthesizer = stages.synthesizer or (
        SpeechStage(synthesizer, kind="tts")
        if synthesizer and not isinstance(synthesizer, SpeechStage)
        else synthesizer
    )
    catalogue = stages.catalogue or PostgresCatalogue(database, encoder)
    app = ShoppingApplication(
        database,
        interpreter,
        catalogue,
        source=stages.source,
        cart=stages.cart,
        sessions=stages.sessions,
        demo_grammar=settings.demo_grammar,
    )
    app.providers = stages
    return database, encoder, app
