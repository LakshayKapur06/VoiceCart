"""Explicit fabricated catalogue + real models in a disposable, labelled demo."""

import argparse
import hashlib
import os

from scripts.local_model_settings import local_settings
from scripts.verify import isolated_postgres
from tests.database_support import fabricated_document, isolated_database
from voicecart.composition import components
from voicecart.ingestion import parse_import
from voicecart.server import Merchant, Server, WebApplication


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fixtures",
        action="store_true",
        required=True,
        help="Explicitly accept labelled fabricated products, never merchant inventory",
    )
    args = parser.parse_args()
    if not args.fixtures:
        return
    with isolated_postgres():
        database = isolated_database()
        database.migrate()
        settings = local_settings(os.environ["VOICECART_TEST_DSN"])
        # Hybrid selection is opt-in; keys are file paths, never logged values.
        from dataclasses import replace
        from pathlib import Path

        if os.environ.get("VOICECART_PROFILE") == "demo-hybrid":
            settings = replace(
                settings,
                profile="demo-hybrid",
                groq_key_file=Path(os.environ["VOICECART_GROQ_KEY_FILE"])
                if os.environ.get("VOICECART_GROQ_KEY_FILE")
                else None,
                deepgram_key_file=Path(os.environ["VOICECART_DEEPGRAM_KEY_FILE"])
                if os.environ.get("VOICECART_DEEPGRAM_KEY_FILE")
                else None,
                cloud_stt=os.environ.get("VOICECART_CLOUD_STT") == "1",
                cloud_tts=os.environ.get("VOICECART_CLOUD_TTS") == "1",
            )
        _, encoder, _ = components(settings)
        database.publish(parse_import(fabricated_document()), encoder=encoder)
        secret = os.urandom(48)
        admin = os.urandom(48).hex()
        web = WebApplication(
            {"local": Merchant(settings, hashlib.sha256(admin.encode()).hexdigest())},
            secret,
            environment="test",
        )
        with Server(("127.0.0.1", 8089), web) as server:
            print(
                "FABRICATED demonstration catalogue, real models and SQL. Open http://127.0.0.1:8089. Ctrl+C stops this disposable database. No checkout or live merchant inventory.",
                flush=True,
            )
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
