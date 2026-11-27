"""Measure actual speech/models on this host; synthetic audio is labelled clearly."""

import argparse
import json
import time
import uuid
from pathlib import Path

import numpy as np

from scripts.evidence import identity, write_new
from scripts.local_model_settings import local_settings
from scripts.verify import isolated_postgres
from tests.database_support import fabricated_document, isolated_database
from voicecart.audio import Transcript, TranscriptKind
from voicecart.composition import components
from voicecart.ingestion import parse_import
from voicecart.telemetry import measurements
from voicecart.voice import PiperSynthesizer, WhisperRecognizer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--speech-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Evidence already exists; choose a new output path")
    report = {
        **identity(),
        "method": "Actual pinned models and CPU speech, synthetic Piper input; no physical microphone/speaker, cloud calls or acoustic-onset claim. Cart data, if tested, is explicitly fabricated in a disposable Docker database.",
    }
    settings = local_settings("host=127.0.0.1 dbname=TEST_NOT_CONNECTED")
    start = time.perf_counter()
    voice = PiperSynthesizer(settings.voice, settings.voice_config)
    asr = WhisperRecognizer(settings.asr)
    report["speech_load_seconds"] = time.perf_counter() - start
    phrase = "Find a black backpack under two thousand rupees."
    start = time.perf_counter()
    chunks = list(voice.synthesize(phrase))
    report["input_tts_seconds"] = time.perf_counter() - start
    rate = chunks[0].sample_rate_hz
    source = np.frombuffer(b"".join(chunk.pcm_data for chunk in chunks), dtype="<i2")
    # Linear resampling matches the browser reference. This is a synthetic
    # signal path, not a measurement of recognition in a noisy room.
    pcm = (
        np.interp(
            np.arange(int(len(source) * 16000 / rate)) * rate / 16000,
            np.arange(len(source)),
            source,
        )
        .astype("<i2")
        .tobytes()
    )
    start = time.perf_counter()
    transcript = asr.transcribe(pcm, str(uuid.uuid4()))
    report["asr_seconds"] = time.perf_counter() - start
    report["synthetic_phrase"] = phrase
    report["actual_transcript"] = transcript.text
    report["warm_speech_trials"] = []
    for _ in range(2):
        start = time.perf_counter()
        list(voice.synthesize(phrase))
        synthesized = time.perf_counter() - start
        start = time.perf_counter()
        warm = asr.transcribe(pcm, str(uuid.uuid4()))
        report["warm_speech_trials"].append(
            {
                "tts_seconds": synthesized,
                "asr_seconds": time.perf_counter() - start,
                "transcript": warm.text,
            }
        )
    if not transcript.can_authorize_action:
        raise RuntimeError("Speech model did not return a usable final transcript")
    if not args.speech_only:
        with isolated_postgres():
            database = isolated_database()
            database.migrate()
            import os

            settings = local_settings(os.environ["VOICECART_TEST_DSN"])
            _, encoder, app = components(settings)
            start = time.perf_counter()
            database.publish(parse_import(fabricated_document()), encoder=encoder)
            report["embedding_publication_seconds"] = time.perf_counter() - start
            session = app.sessions.create()
            turn = app.begin(session)
            start = time.perf_counter()
            with measurements() as trace:
                result = app.instruction(
                    session, str(uuid.uuid4()), turn, transcript.text
                )
            report["interpret_validate_search_seconds"] = time.perf_counter() - start
            report["stage_spans"] = trace.spans
            report["response_code"] = result.code
            if result.code != "results":
                raise RuntimeError(
                    "Actual spoken search did not return verified results: "
                    + result.code
                )
            # A separate explicit text instruction exercises the real model and
            # receipt path without pretending synthetic speech recognition is exact.
            turn = app.begin(session)
            start = time.perf_counter()
            added = app.instruction(
                session,
                str(uuid.uuid4()),
                turn,
                "Find the cheapest black backpack under 2000 rupees and add it to my cart.",
            )
            report["intent_cart_seconds"] = time.perf_counter() - start
            report["cart_response_code"] = added.code
            if added.receipt is None or added.receipt.variant_id != "v-cheap":
                raise RuntimeError(
                    "Actual intent model failed the explicit-add smoke: " + added.code
                )
            repeated = app.final(session, Transcript(TranscriptKind.FINAL, "add", turn))
            report["duplicate_final_operation_unchanged"] = (
                repeated.operation_id == added.operation_id
            )
            if app.cart.items(session) != {"v-cheap": 1}:
                raise RuntimeError("Expected one verified cart item")
            start = time.perf_counter()
            list(voice.synthesize(added.text))
            report["confirmation_tts_seconds"] = time.perf_counter() - start
    write_new(args.output, report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
