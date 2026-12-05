"""Run the expanded storefront or compact fallback with a disposable cart."""

import argparse
import hashlib
import json
import os
import re
import time
import uuid
from dataclasses import replace
from pathlib import Path

from scripts.local_model_settings import local_settings
from scripts.prepare_storefront import DEFAULT_ROOT, DEPARTMENTS, write_file
from scripts.verify import isolated_postgres
from tests.database_support import fabricated_document, isolated_database
from voicecart.composition import components
from voicecart.embeddings import OllamaEncoder, validate_vector
from voicecart.ingestion import CatalogueImport, load_import, parse_import
from voicecart.local_http import LocalServiceError
from voicecart.policy import turn_deadline
from voicecart.server import DemoStorefront, Merchant, Server, WebApplication

DEPARTMENT_COVERS = {
    "furniture": "chair",
    "home": "vase",
    "lighting": "lamp",
    "kitchen": "frying pan",
    "office": "headphone",
    "footwear": "shoe",
    "bags": "backpack",
}


class PublicationCache(OllamaEncoder):
    """Cache prepared embeddings so a fresh demo database can boot quickly."""

    def __init__(self, encoder: OllamaEncoder, folder: Path):
        super().__init__(encoder.client, encoder.spec)
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def encode(
        self, texts: list[str], *, query: bool = False
    ) -> list[tuple[float, ...]]:
        if query:
            return super().encode(texts, query=True)
        identity = hashlib.sha256(
            json.dumps([self.spec.generation, texts]).encode()
        ).hexdigest()
        path = self.folder / f"{identity}.json"
        if path.is_file():
            try:
                data = json.loads(path.read_bytes())
                if isinstance(data, list) and len(data) == len(texts):
                    return [
                        validate_vector(vector, self.spec.dimensions) for vector in data
                    ]
            except (OSError, ValueError):
                pass
        vectors = super().encode(texts)
        write_file(path, json.dumps(vectors, allow_nan=False).encode())
        return vectors


def expanded_navigation(folder: Path, bundle: CatalogueImport) -> DemoStorefront:
    media = (folder / "media").resolve(strict=True)
    image_names = set()
    departments: dict[str, dict] = {}
    selected_covers = set()
    brands, colours, sizes = set(), set(), set()
    for product in bundle.products:
        row = bundle.metadata[product.product_id]
        identifier = row["department"]
        label = DEPARTMENTS[identifier][0]
        if row.get("demo_offer") is not True or not row["images"]:
            raise ValueError(
                "Each expanded listing needs a demo offer and a local image"
            )
        row_images = row["images"]
        for image in row_images:
            for url in image.values():
                matched = re.fullmatch(
                    r"/demo-media/(abo-[a-f0-9]{24}\.webp)", url or ""
                )
                if matched is None:
                    raise ValueError("Invalid expanded demo image")
                image_names.add(matched[1])
        department = departments.setdefault(
            identifier,
            {
                "id": identifier,
                "label": label,
                "count": 0,
                "image": row_images[0]["thumb"],
                "detail": row_images[0]["large"],
            },
        )
        department["count"] += 1
        if (
            identifier not in selected_covers
            and product.category == DEPARTMENT_COVERS[identifier]
        ):
            department.update(
                image=row_images[0]["thumb"], detail=row_images[0]["large"]
            )
            selected_covers.add(identifier)
        if row["brand"]:
            brands.add(row["brand"])
    for variant in bundle.variants:
        if variant.colour:
            colours.add(variant.colour)
        if variant.size:
            sizes.add(variant.size)
    for name in image_names:
        asset = media / name
        if (
            asset.is_symlink()
            or not asset.is_file()
            or not 0 < asset.stat().st_size <= 1024 * 1024
        ):
            raise ValueError(f"Missing or invalid expanded demo image: {name}")
    return DemoStorefront(
        media,
        frozenset(image_names),
        {
            "revision": bundle.revision,
            "count": len(bundle.products),
            "departments": [
                departments[name] for name in DEPARTMENTS if name in departments
            ],
            "facets": {
                "brand": sorted(brands, key=str.casefold),
                "colour": sorted(colours),
                "size": sorted(sizes),
            },
        },
    )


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
    demo = parser.add_mutually_exclusive_group()
    demo.add_argument(
        "--fixtures",
        action="store_true",
        help="Run the original nine-product fallback",
    )
    demo.add_argument(
        "--expanded", action="store_true", help="Run the prepared ABO demo (default)"
    )
    parser.add_argument("--catalogue-dir", type=Path, default=DEFAULT_ROOT)
    parser.add_argument(
        "--lexical",
        action="store_true",
        help="Start without embeddings when local inference is unavailable",
    )
    parser.add_argument(
        "--preflight",
        action="store_true",
        help="Check local speech, a reviewed list, and its cart receipt, then exit",
    )
    parser.add_argument(
        "--port",
        type=int,
        help="Loopback port (8089 for compact, 8093 for expanded)",
    )
    args = parser.parse_args()
    port = args.port if args.port is not None else (8089 if args.fixtures else 8093)
    if not 1 <= port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not args.fixtures:
        try:
            bundle = load_import(args.catalogue_dir / "catalogue.json")
            storefront = expanded_navigation(args.catalogue_dir, bundle)
        except (OSError, ValueError) as exc:
            parser.error(
                f"Expanded catalogue unavailable. Run python -m scripts.prepare_storefront. {exc}"
            )
    else:
        bundle = parse_import(storefront_catalogue(port))
        storefront = None
    with isolated_postgres():
        database = isolated_database()
        database.migrate()
        settings = replace(
            local_settings(os.environ["VOICECART_TEST_DSN"]), demo_grammar=True
        )
        if args.lexical:
            settings = replace(settings, encoder=None)
        # Hybrid selection is opt-in; keys are file paths, never logged values.
        if not args.preflight and os.environ.get("VOICECART_PROFILE") == "demo-hybrid":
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
        if storefront is not None and encoder is not None:
            encoder = PublicationCache(encoder, args.catalogue_dir / "embeddings")
        print(f"Publishing {len(bundle.products)} demo products…", flush=True)
        try:
            with turn_deadline(30):
                database.publish(bundle, encoder=encoder)
        except (LocalServiceError, TimeoutError):
            if encoder is None:
                raise
            # Model work finishes before publication writes anything. Retry
            # only the catalogue preparation so browse and exact adds stay usable.
            print(
                "Embeddings unavailable. Starting with lexical catalogue search.",
                flush=True,
            )
            settings = replace(settings, encoder=None)
            database.publish(bundle)
        secret = os.urandom(48)
        admin = os.urandom(48).hex()
        web = WebApplication(
            {
                ("expanded" if storefront else "local"): Merchant(
                    settings, hashlib.sha256(admin.encode()).hexdigest()
                )
            },
            secret,
            environment="test",
            demo_store=storefront,
        )
        if args.preflight:
            preflight(web.apps["expanded" if storefront else "local"], bool(storefront))
            return
        with Server(("127.0.0.1", port), web) as server:
            print(
                f"{len(bundle.products)} products with simulated offers. Open http://127.0.0.1:{port}. Ctrl+C stops this disposable database.",
                flush=True,
            )
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


def preflight(app, expanded):
    """Real local stages with synthetic sound and a disposable catalogue/cart."""
    import numpy as np

    voice = app.providers.synthesizer
    recognizer = app.providers.recognizer
    if voice is None or recognizer is None:
        raise RuntimeError("Preflight requires provisioned Whisper and Piper assets")
    phrase = (
        "Find lamps under 2,500 rupees."
        if expanded
        else "Find backpacks under 2500 rupees."
    )
    start = time.perf_counter()
    chunks = list(voice.synthesize(phrase))
    rate = chunks[0].sample_rate_hz
    sample = np.frombuffer(b"".join(chunk.pcm_data for chunk in chunks), dtype="<i2")
    signal = np.interp(
        np.arange(len(sample) * 16000 // rate) * rate / 16000,
        np.arange(len(sample)),
        sample,
    )
    draft = recognizer.transcribe(signal.astype("<i2").tobytes(), str(uuid.uuid4()))
    speech = time.perf_counter() - start
    # Confirm the synthetic signal without treating its draft as approval.
    if not draft.can_authorize_action:
        raise RuntimeError("Preflight could not produce a usable transcript")
    session = app.sessions.create()
    turn = app.begin(session)
    start = time.perf_counter()
    result = app.instruction(session, str(uuid.uuid4()), turn, draft.text)
    search = time.perf_counter() - start
    listing = result.listing
    if (
        listing is None
        or len(listing.offers) < 2
        or not app.sessions.mark_presented(session, listing.list_id, turn)
    ):
        raise RuntimeError(
            f"Preflight did not confirm a list with at least two offers: {result.code}"
        )
    add_turn = app.begin(session)
    request_id = str(uuid.uuid4())
    start = time.perf_counter()
    arguments = (session, request_id, add_turn, "Add the second product to the cart.")
    added = app.instruction(*arguments, list_id=listing.list_id)
    if (
        added.receipt is None
        or added.receipt.variant_id != listing.offers[1].variant_id
    ):
        raise RuntimeError(
            f"Preflight did not verify the selected variant: {added.code}"
        )
    replay = app.instruction(*arguments, list_id=listing.list_id)
    if replay.receipt != added.receipt or app.cart.items(session) != {
        added.receipt.variant_id: 1
    }:
        raise RuntimeError("Preflight replay did not reproduce exactly one effect")
    cart_audio = list(voice.synthesize(added.text))
    if not cart_audio:
        raise RuntimeError("Preflight produced no cart readback audio")
    print(
        json.dumps(
            {
                "synthetic_draft": draft.text,
                "draft_with_input_generation_s": round(speech, 3),
                "search_s": round(search, 3),
                "add_replay_and_synthesis_s": round(time.perf_counter() - start, 3),
                "offers": len(listing.offers),
                "added_variant": added.receipt.variant_id,
                "quantity": added.receipt.added_quantity,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
