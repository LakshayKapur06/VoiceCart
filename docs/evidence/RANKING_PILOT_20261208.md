# Product Ranker shadow pilot · December 8, 2026

**Decision. Keep VoiceCart's storefront ranking.** Both external rankers were
faster with product embeddings prepared ahead of time. On the demo cases, both
orders contained fewer of the expected catalogue attributes in the first three
positions. The ranker comparison only ran on controlled local replays.

## Standalone comparison

The [Product Ranker experiment](https://github.com/LakshayKapur06/Product-Ranker/blob/main/reports/PRECOMPUTED_PILOT.md)
used 160 fresh US Amazon ESCI test queries. Query IDs and normalized text were
checked against the ranker training, validation and previous test groups and
VoiceCart's earlier 200- and 500-query panels. Both candidate caps used the same
frozen lexical shortlist for each arm. All 160 pools reached 10 candidates and
37 reached 25. NDCG@3 compares each order to the ideal order within its shortlist.
The first C/I column counts queries with a complement or an irrelevant item first.
Timings cover ranker calls on CPU with fresh queries and prepared product vectors.

| Cap | Arm | NDCG@3 | First C/I | p50 / p95 |
|---:|---|---:|---:|---:|
| 10 | Lexical LambdaMART | 0.6748 | 25/160 | 9.6 / 18.1 ms |
| 10 | MiniLM only | 0.6712 | 22/160 | 16.8 / 28.8 ms |
| 10 | Hybrid LambdaMART | 0.6907 | 25/160 | 26.9 / 50.1 ms |
| 25 | Lexical LambdaMART | 0.6382 | 25/160 | 16.7 / 33.5 ms |
| 25 | MiniLM only | 0.6481 | 23/160 | 21.9 / 45.0 ms |
| 25 | Hybrid LambdaMART | 0.6657 | 27/160 | 37.4 / 77.8 ms |

At cap 25 the hybrid's paired NDCG@3 gain over MiniLM was +0.0177 with a
95% bootstrap interval of −0.0124 to +0.0486. The cap-10 interval also included
zero. Keep the existing model checkpoints fixed for this pilot. A future change
to checkpoint selection should use validation queries and an untouched test
panel, with first-result errors as a separate gate.

A separate scoring-only repeat on the same 24 full shortlists reduced p95
from 388 to 20 ms for MiniLM and from 383 to 38 ms for hybrid. The first three
products stayed in identical order on every measured request. Those numbers
compare encoding products on demand with preparing the exact same inputs in
advance. They exclude VoiceCart retrieval, speech and transport.

## Expanded storefront comparison

The exporter replayed the existing VoiceCart application against a disposable
PostgreSQL/pgvector instance, using the pinned local encoder and 2,000 products
from demo revision `abo-demo-4f82be9bb2a82a3e`. It captured the first 25 eligible
variants in the order returned by VoiceCart before display. Each alternative
received that exact set, with variant IDs, titles, descriptions and brands.
The comparison checked the IDs, request and revision. Only VoiceCart's
application produced the displayed list and cart receipt.

| Arm | Expected metadata signals in the 45 visible slots | Discovery ranker p50 / p95 |
|---|---:|---:|
| VoiceCart baseline | 36 | Included in VoiceCart's existing search |
| MiniLM only | 27 | 15.1 / 22.0 ms |
| Hybrid LambdaMART | 28 | 24.2 / 30.1 ms |

The 15 discovery cases had 10–25 candidates each. The remaining seven cases
exercised structured or unresolved paths and stayed outside reranking. The
attribute signals are predefined checks such as running terms, induction support
or wireless terms in catalogue text. Human relevance, buyer satisfaction and
real-user latency need separate evidence. For the original jogging query,
VoiceCart surfaced running metadata in all three slots, MiniLM in two and
hybrid in one.

All 22 replay cases satisfied their route and offer checks. Both ordinal add
attempts returned the same receipt for the displayed second item and one cart
unit in total. That single add took 260 ms. Collecting the whole synthesized
receipt took 5.83 seconds. The synthesis figure excludes the browser's actual
time to first audible output, which still needs the real-device check.

## Reproduce and review

From the VoiceCart repository root, use the [prepared demo runbook](../DEMO_RUNBOOK.md)
and start the pinned local Ollama service. The exporter owns its test database.
Keep the output under ignored local storage.

```powershell
python -m scripts.export_ranking_shadow --root .local/expanded-storefront --output .local/ranking-shadow.json
```

Follow the linked Product Ranker report to score that export. The original
per-query outputs are in `.local/product-ranker-pilot/results/`.

| Input or output | SHA-256 |
|---|---|
| Demo catalogue | `8168aef1f10d0377a396a928891371793cec3df7a23dad43d249cfcdbe599ad5` |
| Demo cases source | `fba82f187818ea2364b8082fa824ddbf932d5ed8fa2a67425b078f4ece30c3a9` |
| Frozen ESCI cohort and model manifest hashes | `5c7927a0aafa0a28739fb7c5510f67d41fe8091a6914c29880813f1d46befc3d` |
| VoiceCart shadow shortlist export | `f442ddcc99b8af38cad104cea0462e6e05d2be59e7c53e5761e084a019ee9088` |
| Paired shadow evaluation | `b95d2256612e99a8bcffb92fe268b72ce806c155c4ee9d9254b43b59c23a1a8b` |

Before revisiting promotion, independently judge the shopping cases where the
rankers disagree and add fresh queries in underrepresented categories. Require
maintained offer and cart invariants, fewer mistaken first results, improved
top-three quality and acceptable added tail latency. Keep laptop microphone,
speaker, keyboard and NVDA acceptance in the
[manual testing checklist](../TESTING_GUIDE.md#2-rehearse-real-voice-and-cart-behavior).
