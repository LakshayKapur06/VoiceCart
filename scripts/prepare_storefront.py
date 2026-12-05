"""Prepare a deterministic ABO catalogue and sized, local photos for the demo."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from itertools import zip_longest
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from voicecart.ingestion import parse_import

SOURCE = "https://amazon-berkeley-objects.s3.us-east-1.amazonaws.com"
PROJECT = "https://amazon-berkeley-objects.s3.amazonaws.com/index.html"
DEFAULT_ROOT = Path(".local/expanded-storefront")
DEPARTMENTS = {
    "furniture": (
        "Furniture",
        330,
        15999,
        "CHAIR SOFA TABLE STOOL_SEATING OTTOMAN BED HEADBOARD CABINET BENCH DRESSER BED_FRAME BEAN_BAG_CHAIR",
    ),
    "home": (
        "Home & décor",
        310,
        1799,
        "RUG WALL_ART PILLOW HOME_MIRROR FLAT_SHEET STORAGE_BOX BASKET CANDLE CLOCK VASE CLOTHES_HANGER",
    ),
    "lighting": (
        "Lighting",
        250,
        2299,
        "LAMP LIGHT_FIXTURE LIGHT_BULB HOME_LIGHTING_ACCESSORY STRING_LIGHT HOME_LIGHTING_AND_LAMPS",
    ),
    "kitchen": (
        "Kitchen & dining",
        300,
        1499,
        "KITCHEN DRINKING_CUP SAUTE_FRY_PAN JAR FLATWARE DUTCH_OVENS FOOD_SERVICE_SUPPLY",
    ),
    "office": (
        "Office & tech",
        250,
        1999,
        "OFFICE_PRODUCTS COMPUTER_ADD_ON KEYBOARDS HEADPHONES SPEAKERS ELECTRONIC_ADAPTER CHARGING_ADAPTER DESK STORAGE_BINDER WRITING_INSTRUMENT MULTIPORT_HUB",
    ),
    "footwear": ("Footwear", 300, 2999, "SHOES BOOT SANDAL"),
    "bags": ("Bags & travel", 260, 2499, "BACKPACK HANDBAG LUGGAGE SUITCASE WALLET"),
}
TYPE_LABELS = {
    "SHOES": "shoe",
    "STOOL_SEATING": "stool",
    "SAUTE_FRY_PAN": "frying pan",
    "DRINKING_CUP": "cup",
    "KEYBOARDS": "keyboard",
    "DUTCH_OVENS": "dutch oven",
    "HEADPHONES": "headphone",
    "SPEAKERS": "speaker",
}
PRICE_ANCHORS = {
    "SOFA": 34999,
    "BED": 29999,
    "CHAIR": 8999,
    "TABLE": 12999,
    "DESK": 11999,
    "LAMP": 1999,
    "LIGHT_BULB": 399,
    "DRINKING_CUP": 499,
    "BACKPACK": 1499,
    "WALLET": 699,
    "SUITCASE": 4499,
    "HEADPHONES": 2499,
    "WRITING_INSTRUMENT": 399,
    "SHOES": 2999,
}
IMAGE_PATH = re.compile(r"[0-9a-f]{2}/[0-9a-f]+\.(?:jpg|jpeg|png)")


def download(path: str, limit: int) -> bytes:
    from time import sleep

    for attempt in range(3):
        try:
            with urlopen(f"{SOURCE}/{path}", timeout=30) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError(f"ABO asset exceeds the byte limit: {path}")
            return data
        except OSError:
            if attempt == 2:
                raise
            sleep(attempt + 1)
    raise AssertionError("Download attempts exhausted")


def write_file(path: Path, content: bytes) -> None:
    with NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as output:
        partial = Path(output.name)
        output.write(content)
    try:
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def source_file(cache: Path, path: str) -> Path:
    target = cache / path.rsplit("/", 1)[-1]
    if not target.is_file():
        write_file(target, download(path, 12 * 1024 * 1024))
    return target


def english(entries):
    if isinstance(entries, list):
        values = [
            entry["value"]
            for entry in entries
            if isinstance(entry, dict)
            and isinstance(entry.get("value"), str)
            and entry.get("language_tag", "").startswith("en")
        ]
        return " ".join(values[0].split()) if values else ""
    return ""


def key(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def image_key(path: str, width: int) -> str:
    return f"abo-{key(f'webp-1/{width}/{path}').hex()[:24]}.webp"


def make_images(media: Path, path: str, thumb_only=False, *, refresh=False):
    from PIL import Image, ImageOps

    widths = (288,) if thumb_only else (384, 960)
    pointer = media / (image_key(path, widths[0]) + ".json")
    if not refresh:
        try:
            names = json.loads(pointer.read_bytes())
            if (
                isinstance(names, list)
                and len(names) == len(widths)
                and all(
                    isinstance(name, str)
                    and re.fullmatch(r"abo-[a-f0-9]{24}\.webp", name)
                    and (media / name).is_file()
                    and not (media / name).is_symlink()
                    for name in names
                )
            ):
                return tuple(f"/demo-media/{name}" for name in names)
        except (OSError, ValueError):
            pass
    # A gallery alternate uses ABO's small file. The main photo starts from
    # the original so the product grid and detail view can use different sizes.
    resource = f"images/{'small' if thumb_only else 'original'}/{path}"
    try:
        raw = download(resource, 5 * 1024 * 1024)
    except (OSError, ValueError):
        if thumb_only:
            raise
        raw = download(f"images/small/{path}", 500 * 1024)
    with Image.open(io.BytesIO(raw)) as original:
        if original.width * original.height > 30_000_000:
            raise ValueError("ABO image exceeds the decode budget")
        oriented = ImageOps.exif_transpose(original).convert("RGBA")
    canvas = Image.new("RGB", oriented.size, "white")
    canvas.paste(oriented, mask=oriented.getchannel("A"))
    names = []
    for width in widths:
        scaled = canvas.copy()
        scaled.thumbnail((width, width), Image.Resampling.LANCZOS)
        output = io.BytesIO()
        scaled.save(output, format="WEBP", quality=79, method=4)
        encoded = output.getvalue()
        name = "abo-" + hashlib.sha256(encoded).hexdigest()[:24] + ".webp"
        write_file(media / name, encoded)
        names.append(name)
    write_file(pointer, json.dumps(names).encode())
    return tuple(f"/demo-media/{name}" for name in names)


def source_rows(files):
    seen = set()
    for file in files:
        with gzip.open(file, "rt", encoding="utf-8") as rows:
            for line in rows:
                row = json.loads(line)
                identifier = row.get("item_id")
                title = english(row.get("item_name"))
                kinds = row.get("product_type") or []
                kind = kinds[0].get("value") if kinds else None
                if (
                    isinstance(identifier, str)
                    and re.fullmatch(r"[A-Z0-9]{10}", identifier)
                    and identifier not in seen
                    and title
                    and kind
                    and row.get("main_image_id")
                ):
                    seen.add(identifier)
                    yield row, kind, title


def select_candidates(rows, images):
    groups = defaultdict(lambda: defaultdict(list))
    by_type = {
        kind: name
        for name, (_, _, _, types) in DEPARTMENTS.items()
        for kind in types.split()
    }
    for row, kind, title in rows:
        department = by_type.get(kind)
        if department and row["main_image_id"] in images:
            groups[department][kind].append((row, kind, title, department))
    for department in DEPARTMENTS:
        # Walk product types in rotation to keep the sample from turning into
        # hundreds of almost identical listings in the largest source type.
        typed = deque(
            deque(sorted(items, key=lambda item: key(item[0]["item_id"])))
            for _, items in sorted(groups[department].items())
        )
        ordered = []
        while typed:
            pool = typed.popleft()
            ordered.append(pool.popleft())
            if pool:
                typed.append(pool)
        yield department, ordered


def offer(row, kind, title, department, photos):
    identifier = row["item_id"]
    seed = int.from_bytes(key(identifier)[:4])
    label, _, anchor, _ = DEPARTMENTS[department]
    category = TYPE_LABELS.get(kind, kind.lower().replace("_", " "))
    # Real attributes stay sourced. Only price and inventory belong to the
    # simulated merchant so the production validator can exercise cart rules.
    price = (
        max(1, PRICE_ANCHORS.get(kind, anchor) * (70 + seed % 61) // 5000) * 50 - 1
    ) * 100
    stock = 0 if seed % 29 == 0 else 1 if seed % 17 == 0 else 20
    colour = english(row.get("color"))
    simple_colour = colour.casefold()
    if simple_colour not in (
        "black",
        "white",
        "red",
        "blue",
        "grey",
        "gray",
        "green",
        "pink",
        "brown",
        "beige",
        "yellow",
        "purple",
        "orange",
        "silver",
        "gold",
        "cream",
        "navy",
        "tan",
        "ivory",
    ):
        simple_colour = ""
    size = english(row.get("size"))
    bullets = [
        " ".join(entry["value"].split())[:400]
        for entry in (row.get("bullet_point") or [])
        if isinstance(entry, dict)
        and isinstance(entry.get("value"), str)
        and entry.get("language_tag", "").startswith("en")
    ][:5]
    product = {
        "product_id": identifier,
        "name": title[:180],
        "category": category,
        "description": " ".join([label, category, english(row.get("brand")), *bullets])[
            :2200
        ],
    }
    variant = {
        "variant_id": f"abo-{identifier}",
        "product_id": identifier,
        "sku": f"DEMO-{identifier}",
        "price": {"minor_units": price, "currency": "INR"},
        "price_freshness": "current",
        "available": stock > 0,
        "stock_quantity": stock,
    }
    if simple_colour:
        variant["colour"] = "grey" if simple_colour == "gray" else simple_colour
    if size and len(size) <= 28:
        variant["size"] = size.casefold()
    metadata = {
        "source_url": PROJECT,
        "source_record_id": identifier,
        "source_revision": "ABO CC BY 4.0",
        "brand": english(row.get("brand"))[:90] or None,
        "department": department,
        "attributes": {
            name: value
            for name, value in (("Colour", colour[:90]), ("Size", size[:40]))
            if value
        },
        "images": photos,
        "detail_points": bullets,
        "demo_offer": True,
    }
    return product, variant, metadata


def prepare(
    source: Path, output: Path, count: int, workers: int, *, refresh_images=False
):
    source.mkdir(parents=True, exist_ok=True)
    media = output / "media"
    media.mkdir(parents=True, exist_ok=True)
    files = [
        source_file(source, f"listings/metadata/listings_{i}.json.gz") for i in range(6)
    ]
    image_index = source_file(source, "images/metadata/images.csv.gz")
    with gzip.open(image_index, "rt", encoding="utf-8", newline="") as stream:
        images = {
            row["image_id"]: row["path"]
            for row in csv.DictReader(stream)
            if IMAGE_PATH.fullmatch(row["path"])
        }

    def materialize(selection):
        row, kind, title, department = selection
        try:
            thumb, large = make_images(
                media, images[row["main_image_id"]], refresh=refresh_images
            )
        except (OSError, ValueError) as exc:
            print(
                f"Skipping unavailable main photo for {row['item_id']}: {exc}",
                flush=True,
            )
            return None
        photos = [{"thumb": thumb, "large": large}]
        alternate = next(
            (
                images[image]
                for image in row.get("other_image_id", []) or []
                if image in images and image != row["main_image_id"]
            ),
            None,
        )
        if alternate:
            try:
                (image,) = make_images(
                    media, alternate, thumb_only=True, refresh=refresh_images
                )
                photos.append({"thumb": image, "large": image})
            except (OSError, ValueError):
                pass  # A usable main photograph is already available.
        return offer(row, kind, title, department, photos)

    products, variants, metadata = [], [], {}
    allocated = 0
    remaining = count
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for department, choices in select_candidates(source_rows(files), images):
            _, share, _, _ = DEPARTMENTS[department]
            target = ((allocated + share) * count // 2000) - (allocated * count // 2000)
            allocated += share
            cursor = accepted = 0
            while accepted < target and cursor < len(choices):
                batch_size = target - accepted
                for record in pool.map(
                    materialize, choices[cursor : cursor + batch_size]
                ):
                    if record is not None:
                        product, variant, details = record
                        products.append(product)
                        variants.append(variant)
                        metadata[product["product_id"]] = details
                        accepted += 1
                cursor += batch_size
            if accepted != target:
                raise RuntimeError(
                    f"{department}: only {accepted} of {target} usable listings"
                )
            remaining -= accepted
            print(
                f"{department}: {accepted} products ready ({remaining} remaining)",
                flush=True,
            )

    categories = {p["category"] for p in products}
    by_department = defaultdict(list)
    for product in products:
        by_department[metadata[product["product_id"]]["department"]].append(product)
    # Define the home-page order without changing lexical or voice relevance.
    display_order = (
        product
        for row in zip_longest(*(by_department[group] for group in DEPARTMENTS))
        for product in row
        if product is not None
    )
    for index, product in enumerate(display_order):
        metadata[product["product_id"]]["display_order"] = index
    aliases = {
        name + "s": name
        for name in categories
        if name + "s" not in categories and not name.endswith("s")
    }
    revision = key(json.dumps([products, variants, metadata], sort_keys=True)).hex()[
        :16
    ]
    document = {
        "schema_version": 1,
        "revision": f"abo-demo-{revision}",
        "previous_revision": "unpopulated",
        "coverage": "complete",
        "source": "ABO product data with simulated VoiceCart offers",
        "valid_until": (datetime.now(UTC) + timedelta(days=365)).isoformat(),
        "products": products,
        "variants": variants,
        "metadata": metadata,
        "aliases": {"category": aliases},
    }
    parse_import(document)
    write_file(
        output / "catalogue.json", json.dumps(document, ensure_ascii=False).encode()
    )
    print(f"Prepared {len(products)} listings at {output.resolve()}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(".local/abo-source"))
    parser.add_argument("--output", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument(
        "--refresh-images",
        action="store_true",
        help="Redownload photos before producing immutable image URLs",
    )
    args = parser.parse_args()
    if not 20 <= args.count <= 2000 or not 1 <= args.workers <= 24:
        parser.error("Choose 20–2000 products and 1–24 workers.")
    prepare(
        args.source,
        args.output,
        args.count,
        args.workers,
        refresh_images=args.refresh_images,
    )


if __name__ == "__main__":
    main()
