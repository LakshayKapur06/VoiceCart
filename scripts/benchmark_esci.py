"""Evaluate VoiceCart discovery against fixed Amazon ESCI candidate pools."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
from collections import Counter
from functools import partial
from pathlib import Path
from statistics import mean, median
from time import perf_counter

GAINS = {"E": 1.0, "S": 0.1, "C": 0.01, "I": 0.0}
SEED = 1208


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path: Path, result: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


def prepare(
    source: Path, output: Path, count: int, exclude_cohort: Path | None = None
) -> None:
    import pandas as pd

    examples = source / "shopping_queries_dataset_examples.parquet"
    products = source / "shopping_queries_dataset_products.parquet"
    frame = pd.read_parquet(
        examples,
        columns=["query_id", "query", "product_id", "esci_label"],
        filters=[
            ("split", "=", "test"),
            ("small_version", "=", 1),
            ("product_locale", "=", "us"),
        ],
    )
    # Choose complete query groups before looking at any ranking outputs.
    eligible = set(frame.loc[frame.esci_label.isin(["E", "S"]), "query_id"].unique())
    if exclude_cohort is not None:
        previous = json.loads(exclude_cohort.read_text(encoding="utf-8"))
        eligible.difference_update(query["id"] for query in previous["queries"])
    selected = sorted(random.Random(SEED).sample(sorted(eligible), count))
    cohort = frame[frame.query_id.isin(selected)].drop_duplicates()
    if cohort.duplicated(["query_id", "product_id"]).any():
        raise ValueError("Conflicting judgments for the same query and product")
    queries = []
    for query_id, group in cohort.groupby("query_id", sort=True):
        if group["query"].nunique() != 1:
            raise ValueError(f"Query {query_id} has inconsistent text")
        labels = dict(zip(group.product_id, group.esci_label, strict=True))
        if set(labels.values()) - GAINS.keys():
            raise ValueError(f"Unknown relevance label in query {query_id}")
        queries.append(
            {"id": int(query_id), "text": group["query"].iloc[0], "labels": labels}
        )
    needed = set(cohort.product_id)
    fields = [
        "product_id",
        "product_title",
        "product_description",
        "product_bullet_point",
        "product_brand",
        "product_color",
    ]
    product_frame = pd.read_parquet(
        products,
        columns=fields,
        filters=[("product_locale", "=", "us"), ("product_id", "in", sorted(needed))],
    )
    indexed = (
        product_frame[product_frame.product_id.isin(needed)]
        .fillna("")
        .sort_values("product_id")
    )
    if indexed.product_id.duplicated().any() or set(indexed.product_id) != needed:
        raise ValueError("Expected one US listing per selected product ID")
    records = []
    for sku, title, description, bullets, brand, colour in indexed.itertuples(
        index=False, name=None
    ):
        # Fit the existing bounded search serializer with the same text in all arms.
        name = " ".join(title.replace("\x00", "").split())[:350]
        body = " ".join(
            " ".join((brand, colour, bullets, description)).replace("\x00", "").split()
        )[:3300]
        if not name:
            raise ValueError(f"Missing product title for {sku}")
        records.append({"product_id": sku, "name": name, "description": body})
    save(
        output,
        {
            "source_sha256": {file.name: digest(file) for file in (examples, products)},
            "selection": {
                "locale": "us",
                "split": "test",
                "small_version": 1,
                "seed": SEED,
                "eligible_queries": len(eligible),
                **(
                    {"excluded_cohort_sha256": digest(exclude_cohort)}
                    if exclude_cohort
                    else {}
                ),
            },
            "queries": queries,
            "products": records,
        },
    )
    print(
        f"Selected {len(queries)} queries and {len(records)} unique products.",
        flush=True,
    )


def dcg(labels: list[str], k: int) -> float:
    return sum(GAINS[label] / math.log2(i + 2) for i, label in enumerate(labels[:k]))


def metrics(order: list[str], labels: dict[str, str]) -> dict:
    ranked = [labels[sku] for sku in order]
    ideal = sorted(labels.values(), key=GAINS.__getitem__, reverse=True)
    return {
        **{f"ndcg@{k}": dcg(ranked, k) / dcg(ideal, k) for k in (3, 10)},
        "first": ranked[0] if ranked else None,
        "top_3": order[:3],
        "returned": len(order),
    }


def percentile(values: list[float], p: float) -> float:
    return sorted(values)[math.ceil(len(values) * p) - 1]


def summary(trials: list[dict], arm: str) -> dict:
    stats = [trial[arm] for trial in trials]
    times = [run["rank_ms"] for run in stats]
    first = Counter(run["first"] or "missing" for run in stats)
    return {
        **{f"ndcg@{k}": mean(run[f"ndcg@{k}"] for run in stats) for k in (3, 10)},
        "first_counts": dict(first),
        "first_complement_or_irrelevant_rate": (first["C"] + first["I"]) / len(stats),
        "missing_rate": first["missing"] / len(stats),
        "rank_p50_ms": median(times),
        "rank_p95_ms": percentile(times, 0.95),
    }


def paired_delta(trials: list[dict], left: str, right: str, metric: str) -> dict:
    values = [row[left][metric] - row[right][metric] for row in trials]
    rng = random.Random(SEED)
    draws = [mean(rng.choices(values, k=len(values))) for _ in range(2000)]
    return {
        "mean": mean(values),
        "bootstrap_95": [percentile(draws, 0.025), percentile(draws, 0.975)],
    }


def evaluate(cohort_path: Path, output: Path) -> None:
    from scripts.demo import PublicationCache
    from scripts.local_model_settings import local_settings
    from scripts.verify import isolated_postgres
    from tests.database_support import isolated_database
    from voicecart.composition import components
    from voicecart.database import Database
    from voicecart.domain import HardConstraints, RetrievalRoute, SearchRequest
    from voicecart.embeddings import vector_literal
    from voicecart.ingestion import parse_import
    from voicecart.policy import turn_deadline
    from voicecart.search import PostgresCatalogue

    class JudgedPoolDatabase(Database):
        """Expose only this query's judged products to the real discovery scorer."""

        candidate_ids: list[str]

        def snapshot_in(
            self, connection, *, variant_ids=None, product_id=None, category=None
        ):
            if (
                variant_ids is not None
                or product_id is not None
                or category is not None
            ):
                raise RuntimeError(
                    "The ESCI evaluation uses discovery over one judged pool"
                )
            return super().snapshot_in(connection, variant_ids=self.candidate_ids)

    class QueryEmbedding:
        """Use the same freshly encoded vector in both semantic arms."""

        def __init__(self, spec):
            self.spec = spec

        def encode(self, texts, *, query=False):
            if not query or texts != [self.text]:
                raise RuntimeError(
                    "The benchmark vector is only valid for its own query"
                )
            return [self.vector]

    cohort = json.loads(cohort_path.read_text(encoding="utf-8"))
    variants = [
        {
            "variant_id": row["product_id"],
            "product_id": row["product_id"],
            "price": {"minor_units": 10000, "currency": "INR"},
            "available": True,
            "stock_quantity": 1,
            "price_freshness": "current",
        }
        for row in cohort["products"]
    ]
    fixture = parse_import(
        {
            "schema_version": 1,
            "revision": "esci-judged-pools",
            "previous_revision": "unpopulated",
            "coverage": "partial",
            "source": "ESCI OFFLINE TEST ONLY; uniform synthetic offers",
            "valid_until": "2099-01-01T00:00:00+00:00",
            "products": cohort["products"],
            "variants": variants,
        }
    )
    trials = []
    with isolated_postgres():
        db = isolated_database()
        db.migrate()
        dsn = os.environ["VOICECART_TEST_DSN"]
        _, encoder, _ = components(local_settings(dsn))
        if encoder is None:
            raise RuntimeError("The pinned MiniLM encoder is required")
        with turn_deadline(1800):
            encoder.encode(["warm search benchmark"], query=True)
            db.publish(
                fixture,
                encoder=PublicationCache(encoder, output.parent / "esci-embeddings"),
            )
        if db.inspect()["generation"] != encoder.spec.generation:
            raise RuntimeError("Stored vectors do not match the benchmark encoder")
        print(f"Published {len(variants)} unique products.", flush=True)
        pool = JudgedPoolDatabase(dsn)
        frozen = QueryEmbedding(encoder.spec)
        lexical = PostgresCatalogue(pool)
        hybrid = PostgresCatalogue(pool, frozen)
        for index, item in enumerate(cohort["queries"]):
            query, labels = item["text"], item["labels"]
            pool.candidate_ids = sorted(labels)
            request = SearchRequest(
                HardConstraints("INR"), RetrievalRoute.DISCOVERY, semantic_query=query
            )
            frozen.text = query
            start = perf_counter()
            with turn_deadline(30):
                frozen.vector = encoder.encode([query], query=True)[0]
            encode_ms = (perf_counter() - start) * 1000

            def production_order(scorer, request):
                result = scorer.search(request)
                return [item.variant.variant_id for item in result.ranked_matches]

            def dense_order(expected_count):
                with db.connect() as connection:
                    rows = connection.execute(
                        """SELECT variant_id FROM variant_search
                           WHERE variant_id=ANY(%s::text[]) AND generation=%s AND embedding IS NOT NULL
                           ORDER BY embedding <=> %s::vector, variant_id""",
                        (
                            pool.candidate_ids,
                            encoder.spec.generation,
                            vector_literal(frozen.vector),
                        ),
                    ).fetchall()
                    ids = [row["variant_id"] for row in rows]
                    if len(ids) != expected_count:
                        raise RuntimeError("A judged product was missing an embedding")
                    return ids

            row = {"id": item["id"], "pairs": len(labels), "query_encode_ms": encode_ms}
            arms = [
                ("lexical", partial(production_order, lexical, request)),
                ("dense", partial(dense_order, len(labels))),
                ("hybrid", partial(production_order, hybrid, request)),
            ]
            for name, rank in arms[index % 3 :] + arms[: index % 3]:
                start = perf_counter()
                order = rank()
                rank_ms = (perf_counter() - start) * 1000
                if len(order) != len(set(order)) or set(order) - labels.keys():
                    raise RuntimeError("Ranking escaped the judged candidate pool")
                row[name] = metrics(order, labels) | {"rank_ms": rank_ms}
            trials.append(row)
            if len(trials) % 25 == 0:
                print(
                    f"Ranked {len(trials)}/{len(cohort['queries'])} queries.",
                    flush=True,
                )
    encodings = [trial["query_encode_ms"] for trial in trials]
    report = {
        "cohort_sha256": digest(cohort_path),
        "selection": cohort["selection"],
        "source_sha256": cohort["source_sha256"],
        "encoder_generation": encoder.spec.generation,
        "encoder_digest": encoder.spec.digest,
        "policy": PostgresCatalogue.POLICY_VERSION,
        "queries": len(trials),
        "pairs": sum(trial["pairs"] for trial in trials),
        "unique_products": len(variants),
        "query_encode_p50_ms": median(encodings),
        "query_encode_p95_ms": percentile(encodings, 0.95),
        "arms": {
            name: summary(trials, name) for name in ("lexical", "dense", "hybrid")
        },
        "hybrid_minus_lexical_ndcg@3": paired_delta(
            trials, "hybrid", "lexical", "ndcg@3"
        ),
        "hybrid_minus_lexical_ndcg@10": paired_delta(
            trials, "hybrid", "lexical", "ndcg@10"
        ),
        "hybrid_minus_dense_ndcg@3": paired_delta(trials, "hybrid", "dense", "ndcg@3"),
        "trials": trials,
    }
    save(output, report)
    print(
        json.dumps(
            {key: value for key, value in report.items() if key != "trials"}, indent=2
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    preparation = commands.add_parser(
        "prepare", help="Select judged pools from the official Parquet files"
    )
    preparation.add_argument("source", type=Path)
    preparation.add_argument("output", type=Path)
    preparation.add_argument("--queries", type=int, default=200)
    preparation.add_argument("--exclude-cohort", type=Path)
    evaluation = commands.add_parser(
        "evaluate", help="Rank the frozen cohort in disposable PostgreSQL"
    )
    evaluation.add_argument("cohort", type=Path)
    evaluation.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.source, args.output, args.queries, args.exclude_cohort)
    else:
        evaluate(args.cohort, args.output)


if __name__ == "__main__":
    main()
