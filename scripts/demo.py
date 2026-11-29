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


def storefront_catalogue(port=8089):
    document = fabricated_document(revision="storefront-demo-1")
    document["source"] = "Fabricated VoiceCart storefront catalogue"
    products = document["products"]
    variants = document["variants"]
    variants[0]["colour"] = "olive"
    variants[2]["colour"] = "tan"
    examples = (
        (
            "headphones",
            "Studio Wireless Headphones",
            "electronics",
            349900,
            "navy",
            "Over-ear headphones with a foldable headband",
        ),
        (
            "sneakers",
            "Everyday Court Sneakers",
            "footwear",
            249900,
            "ivory",
            "Low-top sneakers with a gum rubber sole",
        ),
        (
            "bottle",
            "Insulated Steel Bottle",
            "home",
            79900,
            "sage",
            "Reusable stainless steel bottle",
        ),
        (
            "lamp",
            "Adjustable Desk Lamp",
            "home",
            189900,
            "cream",
            "Adjustable reading lamp for a desk",
        ),
        (
            "hoodie",
            "Weekend Cotton Hoodie",
            "clothing",
            129900,
            "charcoal",
            "Midweight cotton layer for everyday wear",
        ),
        (
            "speaker",
            "Pocket Bluetooth Speaker",
            "electronics",
            199900,
            "grey",
            "Compact portable speaker",
        ),
    )
    for slug, name, category, price, colour, description in examples:
        products.append(
            {
                "product_id": "p-" + slug,
                "name": name,
                "category": category,
                "description": description,
            }
        )
        variants.append(
            {
                "variant_id": "v-" + slug,
                "product_id": "p-" + slug,
                "sku": "DEMO-" + slug.upper(),
                "colour": colour,
                "price": {"minor_units": price, "currency": "INR"},
                "available": True,
                "stock_quantity": 8,
                "price_freshness": "current",
            }
        )
    document["aliases"]["category"].update(
        {
            "headphones": "electronics",
            "speaker": "electronics",
            "sneakers": "footwear",
            "hoodie": "clothing",
        }
    )
    document["metadata"] = {
        product["product_id"]: {
            "source_url": f"http://127.0.0.1:{port}/",
            "source_record_id": product["product_id"],
            "brand": "VoiceCart Demo",
            "images": [{"large": f"/media/{product['product_id'][2:]}.webp"}],
        }
        for product in products
    }
    return document


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fixtures",
        action="store_true",
        required=True,
        help="Explicitly accept labelled fabricated products, never merchant inventory",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8089,
        help="Loopback port for the fixture storefront",
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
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
        database.publish(parse_import(storefront_catalogue(args.port)), encoder=encoder)
        secret = os.urandom(48)
        admin = os.urandom(48).hex()
        web = WebApplication(
            {"local": Merchant(settings, hashlib.sha256(admin.encode()).hexdigest())},
            secret,
            environment="test",
        )
        with Server(("127.0.0.1", args.port), web) as server:
            print(
                f"FABRICATED demonstration catalogue, real models and SQL. Open http://127.0.0.1:{args.port}. Ctrl+C stops this disposable database. No checkout or live merchant inventory.",
                flush=True,
            )
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
