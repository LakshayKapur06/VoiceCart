"""Check the compact fallback and the generated demo offer boundary."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.demo import expanded_navigation, storefront_catalogue
from scripts.prepare_storefront import offer
from voicecart.ingestion import parse_import


class DemoCatalogueTests(unittest.TestCase):
    def test_compact_preset_keeps_original_nine_offers(self):
        bundle = parse_import(storefront_catalogue())

        self.assertEqual(len(bundle.products), 9)
        self.assertIn("v-cheap", {variant.variant_id for variant in bundle.variants})
        self.assertIn(
            "p-headphones", {product.product_id for product in bundle.products}
        )

    def test_expanded_navigation_uses_validated_catalogue_products_and_local_files(
        self,
    ):
        photo = f"abo-{'a' * 24}.webp"
        images = [{"thumb": f"/demo-media/{photo}", "large": f"/demo-media/{photo}"}]
        product, variant, metadata = offer(
            {
                "item_id": "B000000001",
                "brand": [{"language_tag": "en_US", "value": "Example"}],
            },
            "LAMP",
            "Example table lamp",
            "lighting",
            images,
        )
        source = storefront_catalogue()
        source["products"] = [product]
        source["variants"] = [variant]
        source["metadata"] = {product["product_id"]: metadata}
        source["aliases"] = {}
        bundle = parse_import(source)

        with TemporaryDirectory() as folder:
            media = Path(folder) / "media"
            media.mkdir()
            with self.assertRaisesRegex(ValueError, "Missing or invalid"):
                expanded_navigation(Path(folder), bundle)
            (media / photo).write_bytes(b"example")
            storefront = expanded_navigation(Path(folder), bundle)

        self.assertEqual(storefront.image_names, {photo})
        self.assertEqual(storefront.navigation["revision"], bundle.revision)
        self.assertEqual(storefront.navigation["count"], 1)
        self.assertEqual(storefront.navigation["departments"][0]["count"], 1)
        self.assertEqual(storefront.navigation["facets"]["brand"], ["Example"])
