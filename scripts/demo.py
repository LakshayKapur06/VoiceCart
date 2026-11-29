"""Run the expanded storefront or compact fallback with a disposable cart."""

import argparse
import hashlib
import json
import os
import re
from dataclasses import replace
from pathlib import Path

from scripts.local_model_settings import local_settings
from scripts.prepare_storefront import DEFAULT_ROOT, DEPARTMENTS, write_file
from scripts.verify import isolated_postgres
from tests.database_support import fabricated_document, isolated_database
from voicecart.composition import components
from voicecart.embeddings import OllamaEncoder, validate_vector
from voicecart.ingestion import CatalogueImport, load_import, parse_import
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
        settings = local_settings(os.environ["VOICECART_TEST_DSN"])
        # Hybrid selection is opt-in; keys are file paths, never logged values.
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
        if storefront is not None and encoder is not None:
            encoder = PublicationCache(encoder, args.catalogue_dir / "embeddings")
        print(f"Publishing {len(bundle.products)} demo products…", flush=True)
        database.publish(bundle, encoder=encoder)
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
        with Server(("127.0.0.1", port), web) as server:
            print(
                f"{len(bundle.products)} products with simulated offers. Open http://127.0.0.1:{port}. Ctrl+C stops this disposable database.",
                flush=True,
            )
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
