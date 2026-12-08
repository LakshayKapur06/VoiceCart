# VoiceCart search benchmark

Measured on 8 December 2026 with local PostgreSQL/pgvector, pinned Ollama MiniLM and the private demo catalogue. The experiments cover ESCI reranking, then VoiceCart’s actual query routing, filters, synthetic speech and cart recovery.

## ESCI relevance

The cohort contains **200 held-out US queries**, **4,006 judged query–product pairs** and **4,001 unique products**. It uses the official small ranking test split, with complete judgment groups sampled using seed 1208. The labels comprise 1,878 Exact, 1,301 Substitute, 147 Complement and 680 Irrelevant. All arms use the same product text and candidate pool per query. [Amazon ESCI dataset and ranking task](https://github.com/amazon-science/esci-data)

Keyword and hybrid use VoiceCart’s discovery scorer in PostgreSQL, with its read view limited to the judged IDs for that query. Dense-only orders those IDs by pgvector cosine distance. Each judged product has the same synthetic price and available quantity. Dense and hybrid use the same freshly computed query vector. Product vectors use the pinned demo encoder and serializer. The scorer and encoder were held fixed. Repeating the run in a fresh database reproduced the rankings and relevance metrics.

| Ranking method | nDCG@3 | nDCG@10 | Complement or irrelevant first | No result |
| --- | ---: | ---: | ---: | ---: |
| Keyword only | 0.6701 | 0.6893 | 24/200 (12.0%) | 3/200 |
| Dense only | 0.6622 | 0.7155 | 28/200 (14.0%) | 0/200 |
| Hybrid | **0.6788** | **0.7222** | 27/200 (13.5%) | 0/200 |

nDCG gives more weight to highly relevant results near the top. This run uses gains of 1, 0.1, 0.01 and 0 for E, S, C and I. Missing ranks contribute zero. First-result errors and empty result lists are counted independently over all 200 queries. The three empty keyword results became an Exact, a Substitute and an Irrelevant first result under hybrid.

Hybrid improved over keyword by **0.0087 at rank three** (paired 95% bootstrap interval **−0.0173 to +0.0349**) and **0.0329 at rank ten** (**+0.0116 to +0.0552**). At rank three it improved 40 queries, was worse on 32 and tied on 128. The deeper ranking improved on this cohort. First-result quality remains mixed and the top-three difference is inconclusive.

Warm query encoding took about **19 ms median and 44 ms p95** on the repeat run, measured separately with precomputed product vectors. The fixed-pool experiment measures reranking quality. Full-catalogue candidate recall, shopper behavior and speech timing are outside its measurement.

## Prepared 2,000-product demo

The demo used revision `abo-demo-4f82be9bb2a82a3e`. The test bank covers 15 cases per mode, including eight descriptive searches, a colour filter, strict and inclusive ₹999 bounds, missing eyewear and ambiguous currency. A controlled interpreter handled the age/price ambiguity and compound cart cases by counting the hand-off and declining. Those cases verify routing behavior and write safety.

| Check | Observed result |
| --- | --- |
| Typed routing and eligibility | 15/15 passed in both modes. Returned offers matched the expected category, currency, catalogue revision and available source price, and met applicable price and colour filters. |
| Descriptive ranking | Both modes averaged **2.0 of 3** results with the specified relevance signal. Hybrid changed the top-three list or ordering on four of eight descriptions. The signals are predeclared product text matches, and fitness for the use case needs separate judgments. |
| Descriptive search latency | Median reviewed submission through in-process results was **297 ms** keyword and **331 ms** warm hybrid across eight requests. |
| A missed use case | For jogging shoes under ₹3,500, neither top three contained a running or jogging signal, although six available, under-budget offers had one in their text. |
| Synthetic speech | Real Piper and Whisper produced six usable drafts. Two matched the intended wording after punctuation normalization. Differences included “lamps” → “lands” and “rupees” → “rubies.” All six gave the expected outcome after simulated transcript review. |
| Cart outcome | A confirmed numbered add matched the displayed second offer. The receipt replay left quantity one, and Piper synthesized the receipt text. |

The demo accurately reported that its catalogue has no matching eyewear category. The physical microphone, speaker and NVDA checks remain open.

## What to change next

Keep keyword fallback and use hybrid for descriptive discovery when embeddings are available. Investigate the jogging result before widening the default routing. Evaluate fixes using top-three relevance and first-result errors alongside nDCG@10, and keep transcript review for words or amounts that could change the search or cart.

## Footwear ranking follow-up

The missed query used the terms `shoe` and `jogging`. Its six eligible running
shoes matched only `shoe` because their catalogue text said `running`. For
discovery requests with the explicit catalogue category `shoe`, the new ranking
policy counts `jog`, `jogging` and `running` as one activity. It skips the
expansion for exclusions. Budget, availability and category qualification still
apply before scoring. The literal-term minimum calculation uses the original
words from the query.

| Prepared demo check | Keyword before → after | Hybrid before → after |
| --- | ---: | ---: |
| Original jogging query, matching top-three results | 0 → 3 | 0 → 3 |
| Five new jogging phrasings, matching results across 15 top-three slots | 3 → 14 | 1 → 14 |
| Full typed routing and eligibility bank | 22/22 → 22/22 | 22/22 → 22/22 |

The tightest held-out budget admitted two matching running shoes, both of which
the updated scorer returned in the top three. The other 16 cases kept identical
top-three offers and order in each mode. They include a query already phrased
with “running” and a headphone query mentioning jogging. The same demo also
exercised reviewed synthetic speech and confirmed a single cart effect after
numbered-add replay. These are catalogue text labels on one prepared source.
[Footwear score change](../../voicecart/search.py) · [Locked cases](../../scripts/benchmark_demo_queries.py)

The original 200 ESCI queries and 500 fresh US test queries kept identical
top-three IDs, first-result labels, result counts and nDCG before and after the
change. The fresh set contains 10,012 judgments and shares neither query IDs
nor normalized query text with the original panel. ESCI requests in this
benchmark lack a hard shoe category, so the pair shows that the general
ranking is stable. The scoped improvement is measured on the demo cases above.

| Fresh ESCI cohort | nDCG@3 | nDCG@10 | Complement or irrelevant first |
| --- | ---: | ---: | ---: |
| Keyword only | 0.6173 | 0.6744 | 66/500 (13.2%) |
| Dense only | 0.6686 | 0.7131 | 59/500 (11.8%) |
| Hybrid | 0.6548 | 0.7034 | 63/500 (12.6%) |

Dense had the highest score on this held-out candidate pool. The hybrid-minus-dense
top-three difference was −0.0138 (paired 95% interval −0.0393 to +0.0113).
The two panels together support measuring the ranker against the intended
catalogue and query types before changing its default.

The browser run also exposed a cart click that could be ignored while a reloaded
page was still establishing its session. The storefront and assistant cart
buttons now become available when startup completes. The browser test holds
startup deliberately, checks the disabled state and then verifies that the
reloaded cart still has the saved quantity. [Delayed-reload regression](../../tests/browser/customer.spec.mjs)

The final verification passed 269 Python tests from source and the rebuilt
wheel, 20 Chromium browser tests and five SDK tests. The focused browser test
passed with the deliberately delayed startup. Device rehearsal and NVDA checks
remain open.

## Reproduce

Use the official ESCI Parquet files and Python with pandas and PyArrow for preparation. Use the VoiceCart environment with Docker, pinned Ollama and provisioned speech assets for evaluation.

```powershell
python -m scripts.benchmark_esci prepare PATH_TO_ESCI_PARQUET .local/search-benchmark/esci-cohort.json
.\.local\audit-venv\Scripts\python.exe -m scripts.benchmark_esci evaluate .local/search-benchmark/esci-cohort.json .local/search-benchmark/esci-results.json
.\.local\audit-venv\Scripts\python.exe -m scripts.benchmark_demo_queries .local/expanded-storefront .local/search-benchmark/demo-results.json
```

The runners create disposable databases and write per-query metrics, file hashes, model generation and timings to the local output directory. [ESCI runner](../../scripts/benchmark_esci.py) · [Demo cases and runner](../../scripts/benchmark_demo_queries.py)

Append `--footwear-holdout` to the demo command for the additional seven
cases. To select the 500-query ESCI holdout, add
`--queries 500 --exclude-cohort .local/search-benchmark/esci-cohort.json`
to the preparation command and choose a new output path.
