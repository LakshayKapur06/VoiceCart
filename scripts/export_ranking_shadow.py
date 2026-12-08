"""Replay controlled demo queries and export the untouched storefront shortlists."""

from __future__ import annotations

import argparse
import os
import re
from dataclasses import replace
from pathlib import Path

from scripts.benchmark_esci import digest, save
from scripts.demo import PublicationCache
from scripts.local_model_settings import local_settings
from scripts.verify import isolated_postgres
from tests.database_support import isolated_database
from voicecart.composition import components
from voicecart.domain import RetrievalRoute
from voicecart.ingestion import load_import
from voicecart.policy import turn_deadline
from voicecart.search import PostgresCatalogue


class ObservedCatalogue(PostgresCatalogue):
    """Keep a single result for comparison without affecting app presentation."""

    last_result = None

    def search(self, request, *, ranking_policy=None):
        result = super().search(request, ranking_policy=ranking_policy)
        self.last_result = result
        return result


def shortlist(result, displayed, revision, metadata, signal):
    if not result or result.request.route is not RetrievalRoute.DISCOVERY:
        return {}
    if not result.matches:
        return {}
    ordered = (result.ranked_matches or result.matches)[:25]
    original = {item.variant.variant_id: item for item in result.matches}
    ids = [item.variant.variant_id for item in ordered]
    if (
        result.catalogue_revision != revision
        or len(set(ids)) != len(ids)
        or ids[:3] != displayed
        or any(original.get(item.variant.variant_id) != item for item in ordered)
    ):
        raise ValueError("Shadow shortlist does not match the current eligible list")
    return {
        "catalogue_revision": result.catalogue_revision,
        "query": result.request.semantic_query,
        # The ranking model only receives text and a variant ID. Authoritative offer
        # data and the customer's session, transcript, and cart stay in VoiceCart.
        "candidates": [
            {
                "id": item.variant.variant_id,
                "title": item.product.name,
                "body": item.product.description,
                "brand": metadata[item.product.product_id].get("brand") or "",
            }
            for item in ordered
        ],
        "metadata_hits": [
            item.variant.variant_id
            for item in ordered
            if signal
            and re.search(
                signal,
                item.product.name + " " + item.product.description,
                re.IGNORECASE,
            )
        ],
    }


def run(root: Path, output: Path) -> None:
    # NumPy and voice tooling belong to the local benchmark environment.
    from scripts.benchmark_demo_queries import (
        CASES,
        FOOTWEAR_HOLDOUT,
        DeclineGeneralIntent,
        ordinal_receipt,
        score_case,
    )

    path = root / "catalogue.json"
    bundle = load_import(path)
    if len(bundle.products) != 2000:
        raise ValueError("Expected the expanded demo catalogue")
    products = {product.product_id: product for product in bundle.products}
    variants = {
        variant.variant_id: (products[variant.product_id], variant)
        for variant in bundle.variants
    }
    trials = []
    with isolated_postgres():
        db = isolated_database()
        db.migrate()
        settings = replace(
            local_settings(os.environ["VOICECART_TEST_DSN"]), demo_grammar=True
        )
        _, encoder, app = components(settings)
        if encoder is None:
            raise RuntimeError("Comparison requires the pinned VoiceCart encoder")
        with turn_deadline(600):
            db.publish(bundle, encoder=PublicationCache(encoder, root / "embeddings"))
            encoder.encode(["lamp small desk"], query=True)
        app.interpreter = DeclineGeneralIntent()
        observer = ObservedCatalogue(db, encoder)
        app.catalogue = observer
        for case in CASES + FOOTWEAR_HOLDOUT:
            observer.last_result = None
            row = score_case(app, bundle.revision, case, "hybrid", case.text, variants)
            if row["violations"]:
                raise RuntimeError(f"{case.key}: {row['violations']}")
            trials.append(
                {
                    "key": case.key,
                    "status": row["status"],
                    "top3": row["top_3"],
                    "baseline_search_ms": row["ms"],
                    **shortlist(
                        observer.last_result,
                        row["top_3"],
                        bundle.revision,
                        bundle.metadata,
                        case.signal,
                    ),
                }
            )
        receipt = ordinal_receipt(app, db)
    save(
        output,
        {
            "schema": 1,
            "catalogue_revision": bundle.revision,
            "catalogue_sha256": digest(path),
            "case_source_sha256": digest(
                Path(__file__).with_name("benchmark_demo_queries.py")
            ),
            "encoder_generation": encoder.spec.generation,
            "policy": observer.POLICY_VERSION,
            "ordinal_receipt": receipt,
            "trials": trials,
        },
    )
    print(
        f"Verified {len(trials)} demo cases and an ordinal receipt; saved to {output}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parsed = parser.parse_args()
    run(parsed.root, parsed.output)
