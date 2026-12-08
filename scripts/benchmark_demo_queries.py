"""Check reviewed voice and typed queries on the prepared 2,000-product demo."""

from __future__ import annotations

import argparse
import json
import os
import re
import uuid
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from statistics import mean, median
from time import perf_counter

import numpy as np

from scripts.benchmark_esci import digest, save
from scripts.demo import PublicationCache
from scripts.local_model_settings import local_settings
from scripts.verify import isolated_postgres
from tests.database_support import isolated_database
from voicecart.composition import components
from voicecart.ingestion import load_import
from voicecart.nlu import InterpretationError
from voicecart.policy import turn_deadline
from voicecart.search import PostgresCatalogue
from voicecart.telemetry import measurements


@dataclass(frozen=True)
class Case:
    key: str
    text: str
    expected: str = "results"
    category: str | None = None
    cap: int | None = None
    inclusive: bool = False
    colour: str | None = None
    signal: str | None = None
    speech: bool = False
    interpreter: bool = False


RUNNING_SIGNAL = r"\b(?:jogging|running)\b"

# These text signals are transparent metadata labels, not human judgments of fitness.
CASES = (
    Case(
        "desk_lamp",
        "Find lamps under 2,500 rupees for a small desk.",
        category="lamp",
        cap=250000,
        signal=r"\b(?:desk lamp|table lamp|task light)\b",
        speech=True,
    ),
    Case(
        "college_bag",
        "Find backpacks for college under 1,800 rupees.",
        category="backpack",
        cap=180000,
        signal=r"\b(?:laptop|notebook|school|college)\b",
        speech=True,
    ),
    Case(
        "wireless_listening",
        "Find headphones under 3,000 rupees for listening on the move.",
        category="headphone",
        cap=300000,
        signal=r"\b(?:wireless|bluetooth)\b",
    ),
    Case(
        "picnic_speaker",
        "Find speakers for a picnic under 2,500 rupees.",
        category="speaker",
        cap=250000,
        signal=r"\b(?:portable|outdoor|waterproof)\b",
        speech=True,
    ),
    Case(
        "jogging_shoe",
        "Find shoes for jogging under 3,500 rupees.",
        category="shoe",
        cap=350000,
        signal=RUNNING_SIGNAL,
    ),
    Case(
        "induction_pan",
        "Find frying pans under 1,800 rupees for an induction cooktop.",
        category="frying pan",
        cap=180000,
        signal=r"\binduction\b",
        speech=True,
    ),
    Case(
        "cabin_bag",
        "Find suitcases for air travel under 4,500 rupees.",
        category="suitcase",
        cap=450000,
        signal=r"\b(?:cabin|carry[ -]on)\b",
    ),
    Case(
        "compact_desk",
        "Find desks under 12,000 rupees for a small room.",
        category="desk",
        cap=1200000,
        signal=r"\b(?:compact|small|space[ -]saving)\b",
    ),
    Case(
        "black_bag",
        "Find black backpacks under 1,800 rupees.",
        category="backpack",
        cap=180000,
        colour="black",
    ),
    Case(
        "inclusive_budget",
        "Find backpacks at most 999 rupees.",
        category="backpack",
        cap=99900,
        inclusive=True,
    ),
    Case(
        "exclusive_budget",
        "Find backpacks under 999 rupees.",
        expected="no_match",
        category="backpack",
        cap=99900,
    ),
    Case(
        "ambiguous_eyewear",
        "Goggles for summer under 2,500 rupees.",
        expected="clarify",
        speech=True,
    ),
    Case(
        "ambiguous_currency",
        "Find backpacks under 2,500 rubies.",
        expected="clarify",
        speech=True,
    ),
    Case(
        "ambiguous_age_or_price",
        "Find lamps for children under five.",
        expected="clarify",
        interpreter=True,
    ),
    Case(
        "compound_cart_request",
        "Find backpacks for college and add one.",
        expected="clarify",
        interpreter=True,
    ),
)


FOOTWEAR_HOLDOUT = (
    Case(
        "morning_jogging",
        "Find shoes for early morning jogging under 3,000 rupees.",
        category="shoe",
        cap=300000,
        signal=RUNNING_SIGNAL,
    ),
    Case(
        "light_jogging",
        "Show shoes under 2,700 rupees for light jogging.",
        category="shoe",
        cap=270000,
        signal=RUNNING_SIGNAL,
    ),
    Case(
        "affordable_jogging",
        "Find shoes for jogging under 2,200 rupees.",
        category="shoe",
        cap=220000,
        signal=RUNNING_SIGNAL,
    ),
    Case(
        "short_jog",
        "Find shoes for a short jog under 2,500 rupees.",
        category="shoe",
        cap=250000,
        signal=RUNNING_SIGNAL,
    ),
    Case(
        "park_jogging",
        "Find shoes for jogging in the park under 3,000 rupees.",
        category="shoe",
        cap=300000,
        signal=RUNNING_SIGNAL,
    ),
    Case(
        "running_control",
        "Find shoes for running under 3,000 rupees.",
        category="shoe",
        cap=300000,
        signal=RUNNING_SIGNAL,
    ),
    Case(
        "nonshoe_jogging_control",
        "Find headphones for jogging under 3,000 rupees.",
        category="headphone",
        cap=300000,
        signal=r"\b(?:wireless|fitness|sport)\b",
    ),
)


class DeclineGeneralIntent:
    """Count requests routed to general intent without involving Qwen or a write."""

    calls = 0

    def interpret(self, _text, _vocabulary):
        self.calls += 1
        raise InterpretationError("Controlled routing probe")


def normalized_draft(text: str) -> list[str]:
    # Ignore display punctuation but keep every spoken word, unit and amount.
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    return re.findall(r"\w+", text.casefold())


def score_case(app, revision, case, mode, reviewed, catalogue):
    session = app.sessions.create()
    turn = app.begin(session)
    before = app.interpreter.calls
    start = perf_counter()
    with turn_deadline(20), measurements() as trace:
        result = app.instruction(session, str(uuid.uuid4()), turn, reviewed)
    elapsed = (perf_counter() - start) * 1000
    vector_calls = [
        span["outcome"] for span in trace.spans if span["stage"] == "embedding.encode"
    ]
    row = {
        "status": result.code,
        "ms": elapsed,
        "interpreter_calls": app.interpreter.calls - before,
        "embedding_calls": vector_calls,
        "violations": [],
    }
    bad = row["violations"]
    if result.code != case.expected:
        bad.append(f"Expected {case.expected}, received {result.code}")
    if row["interpreter_calls"] != int(case.interpreter):
        bad.append("Unexpected interpretation route")
    if vector_calls != (["ok"] if mode == "hybrid" and case.signal else []):
        bad.append("Unexpected embedding route or failed encode")
    if app.cart.items(session):
        bad.append("A read-only or unresolved request changed the cart")
    if case.key == "ambiguous_eyewear":
        if result.search_choices or "no matching eyewear category" not in result.text:
            bad.append("Clarification misrepresented the demo catalogue")
    offers = result.listing.offers if result.listing else ()
    if bool(offers) != (case.expected == "results"):
        bad.append("Unexpected presence or absence of an actionable list")
    for offer in offers:
        product, variant = catalogue[offer.variant_id]
        if (
            case.category != product.category
            or (case.colour is not None and offer.colour != case.colour)
            or offer.currency != "INR"
            or offer.catalogue_revision != revision
        ):
            bad.append(
                f"Offer {offer.variant_id} violated category, colour, currency or revision"
            )
        if (
            variant.available is not True
            or variant.price is None
            or offer.unit_price_minor != variant.price.minor_units
        ):
            bad.append(
                f"Offer {offer.variant_id} did not match an available catalogue price"
            )
        if case.cap is not None and offer.unit_price_minor > case.cap - int(
            not case.inclusive
        ):
            bad.append(f"Offer {offer.variant_id} violated the budget")
    row["top_3"] = [offer.variant_id for offer in offers[:3]]
    if case.signal:
        row["metadata_hits@3"] = sum(
            bool(
                re.search(
                    case.signal,
                    product.name + " " + product.description,
                    re.IGNORECASE,
                )
            )
            for product, _ in (catalogue[offer.variant_id] for offer in offers[:3])
        )
    return row


def recognize(app, text):
    voice, recognizer = app.providers.synthesizer, app.providers.recognizer
    if voice is None or recognizer is None:
        raise RuntimeError("The demo benchmark requires provisioned Piper and Whisper")
    start = perf_counter()
    chunks = list(voice.synthesize(text))
    generation_ms = (perf_counter() - start) * 1000
    rate = chunks[0].sample_rate_hz
    pcm = np.frombuffer(b"".join(chunk.pcm_data for chunk in chunks), dtype="<i2")
    resampled = np.interp(
        np.arange(len(pcm) * 16000 // rate) * rate / 16000, np.arange(len(pcm)), pcm
    )
    start = perf_counter()
    draft = recognizer.transcribe(resampled.astype("<i2").tobytes(), str(uuid.uuid4()))
    asr_ms = (perf_counter() - start) * 1000
    return {
        "raw": draft.text,
        "usable": draft.can_authorize_action,
        "matched": normalized_draft(draft.text) == normalized_draft(text),
        "reviewed": text,
        "synthetic_input_generation_ms": generation_ms,
        "recognition_ms": asr_ms,
    }


def ordinal_receipt(app, db):
    session = app.sessions.create()
    with turn_deadline(20):
        result = app.text(session, CASES[0].text)
    listing = result.listing
    if listing is None or len(listing.offers) < 2:
        raise RuntimeError("Expected two lamp results for the ordinal test")
    if not app.sessions.mark_presented(session, listing.list_id, listing.turn_id):
        raise RuntimeError("Could not acknowledge the lamp result list")
    args = (session, str(uuid.uuid4()), app.begin(session), "Add the second item")
    start = perf_counter()
    added = app.instruction(*args, list_id=listing.list_id)
    add_ms = (perf_counter() - start) * 1000
    target = listing.offers[1]
    replay = app.instruction(*args, list_id=listing.list_id)
    if (
        added.receipt is None
        or added.receipt != replay.receipt
        or added.receipt.variant_id != target.variant_id
        or added.receipt.unit_price_minor != target.unit_price_minor
        or added.receipt.catalogue_revision != db.inspect()["revision"]
        or app.cart.items(session) != {target.variant_id: 1}
    ):
        raise RuntimeError("The ordinal did not produce one authoritative cart effect")
    start = perf_counter()
    audio = list(app.providers.synthesizer.synthesize(added.text))
    if not audio:
        raise RuntimeError("Receipt synthesis did not return audio")
    return {
        "variant_id": target.variant_id,
        "quantity_after_replay": 1,
        "add_ms": add_ms,
        "receipt_synthesis_ms": (perf_counter() - start) * 1000,
    }


def run(root: Path, output: Path, cases: tuple[Case, ...] = CASES):
    catalogue_path = root / "catalogue.json"
    bundle = load_import(catalogue_path)
    if len(bundle.products) != 2000:
        raise ValueError("Use the prepared 2,000-product demo for these fixtures")
    product_map = {product.product_id: product for product in bundle.products}
    variants = {
        variant.variant_id: (product_map[variant.product_id], variant)
        for variant in bundle.variants
    }
    records = []
    with isolated_postgres():
        db = isolated_database()
        db.migrate()
        settings = replace(
            local_settings(os.environ["VOICECART_TEST_DSN"]), demo_grammar=True
        )
        _, encoder, app = components(settings)
        if encoder is None:
            raise RuntimeError(
                "The prepared demo requires the pinned encoder for comparison"
            )
        with turn_deadline(600):
            db.publish(bundle, encoder=PublicationCache(encoder, root / "embeddings"))
            encoder.encode(["lamp small desk"], query=True)
        app.interpreter = DeclineGeneralIntent()
        scorers = {
            "lexical": PostgresCatalogue(db),
            "hybrid": PostgresCatalogue(db, encoder),
        }
        for index, case in enumerate(cases):
            row = {"case": asdict(case), "typed": {}}
            modes = ("lexical", "hybrid") if index % 2 == 0 else ("hybrid", "lexical")
            for mode in modes:
                app.catalogue = scorers[mode]
                row["typed"][mode] = score_case(
                    app, bundle.revision, case, mode, case.text, variants
                )
            if case.speech:
                row["speech"] = recognize(app, case.text)
                if row["speech"]["usable"]:
                    # Simulate explicit review against the known intended query.
                    app.catalogue = scorers["hybrid"]
                    row["speech"]["after_review"] = score_case(
                        app,
                        bundle.revision,
                        case,
                        "hybrid",
                        row["speech"]["reviewed"],
                        variants,
                    )
            records.append(row)
            print(
                case.key,
                {mode: result["status"] for mode, result in row["typed"].items()},
                flush=True,
            )
        app.catalogue = scorers["hybrid"]
        receipt = ordinal_receipt(app, db)
    speech_trials = [record["speech"] for record in records if "speech" in record]
    failures = [
        {"case": row["case"]["key"], "mode": mode, "violations": result["violations"]}
        for row in records
        for mode, result in row["typed"].items()
        if result["violations"]
    ] + [
        {
            "case": row["case"]["key"],
            "mode": "speech",
            "violations": row["speech"]
            .get("after_review", {})
            .get("violations", ["No usable draft"]),
        }
        for row in records
        if "speech" in row
        and (not row["speech"]["usable"] or row["speech"]["after_review"]["violations"])
    ]
    descriptive = [row for row in records if row["case"]["signal"]]
    report = {
        "catalogue_sha256": digest(catalogue_path),
        "catalogue_revision": bundle.revision,
        "products": len(bundle.products),
        "encoder_generation": encoder.spec.generation,
        "policy": PostgresCatalogue.POLICY_VERSION,
        "typed_per_mode": len(records),
        "descriptive_queries": len(descriptive),
        "descriptive": {
            mode: {
                "mean_metadata_hits@3": mean(
                    row["typed"][mode]["metadata_hits@3"] for row in descriptive
                ),
                "median_ms": median(row["typed"][mode]["ms"] for row in descriptive),
            }
            for mode in ("lexical", "hybrid")
        },
        "speech_trials": len(speech_trials),
        "speech_matched_before_review": sum(row["matched"] for row in speech_trials),
        "receipt": receipt,
        "failures": failures,
        "cases": records,
    }
    save(output, report)
    print(
        json.dumps(
            {key: value for key, value in report.items() if key != "cases"}, indent=2
        )
    )
    if failures:
        raise SystemExit(
            "The demo benchmark found a regression; see the per-case results"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--footwear-holdout", action="store_true")
    args = parser.parse_args()
    cases = CASES + FOOTWEAR_HOLDOUT if args.footwear_holdout else CASES
    run(args.catalogue, args.output, cases)


if __name__ == "__main__":
    main()
