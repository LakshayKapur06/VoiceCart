> Updated November 17: current outcomes are in IMPLEMENTATION_STATUS.md and
> COMPONENT_VERIFICATION.md. TEST_CASES.md is now a compact inventory of executed
> methods linked to their source assertions. Older detailed lab records were
> preserved in the verified local documentation archive. Historical counts below
> remain dated examples, not the current release result. Local Docker boot/health
> and Windows speech inference have now run; public TLS, GPU, physical devices,
> representative users and external merchant acceptance remain open.

# VoiceCart testing guide and practical/viva notes

This guide maps techniques to the actual project. [TEST_CASES.md](TEST_CASES.md) contains the current executed method inventory and source assertions; the archived historical lab-format records preserve their richer original metadata. [CFG_ANALYSIS.md](CFG_ANALYSIS.md) contains actual source line numbers, nodes/edges, three complexity calculations and structural independent paths. Historical S1–S7 counts are distinct from continued execution.

## 1. Run the automated gates

Run from the repository root in PowerShell with Docker Desktop's Linux engine
ready. Use the [README setup](../README.md) to create the venv and provision speech
and Ollama before the live voice tests. The automated gates can run without models
or provider keys.

```powershell
$vcPython = '.\.local\audit-venv\Scripts\python.exe'
$vcRun = Join-Path '.local\acceptance' (Get-Date -Format 'yyyyMMdd-HHmmss')
& $vcPython -m pip install -e '.[dev]'
npm.cmd ci
npx.cmd playwright install chromium
& $vcPython scripts/verify.py --postgres --package --audit --coverage --output-dir $vcRun
& $vcPython -m scripts.run_browser
npx.cmd tsc --strict --noEmit --module nodenext --target es2022 sdk/typecheck.mts
npm.cmd audit --audit-level=low
```

Run one command at a time and stop on a nonzero exit code. Inspect the first
failing `CHECK:` and its error above the final exit code. If using installed
Chrome, set `$env:VOICECART_BROWSER_CHANNEL = 'chrome'` before the browser command.
`scripts.run_browser` uses a temporary loopback port so the fixture demo can keep running.

`verify.py` checks the source, the installed wheel, real PostgreSQL integrations,
types, dependency advisories and coverage. `scripts.run_browser` runs Chromium and
Node SDK scenarios against real HTTP and a runner-owned database. It supplies a
scripted interpreter and simulated capture, so use the next section for production
model and device behavior. The database guard refuses an owner database. A run
with service tests skipped does not pass the full gate.

## 2. Rehearse real voice and cart behavior

Rehearse the [main demonstration](DEMO_RUNBOOK.md) on `127.0.0.1:8093` with
the [Groq intent profile](CLOUD_SETUP.md#4-run-the-live-demo-with-groq-and-local-speech)
and pinned local Whisper/Piper speech. Use the lamps and numbered-add phrases
from the runbook. Then run the controlled nine-product cases below with
`python -m scripts.demo --fixtures` on `127.0.0.1:8089`. For a paired local-intent
run, stop the chosen demo with Ctrl+C, set `$env:VOICECART_PROFILE = 'core-local'`,
and launch it again. Qwen then uses the same catalogue and speech models.
Each launch starts a fresh disposable database. Keep the normal merchant stack
out of fault testing.

| Test in the browser | Pass condition |
|---|---|
| Open **Use VoiceCart** with the keyboard, start and end voice input, listen to the readback, then edit and replay the draft using **Read transcript aloud** or **Alt+R** | Focus moves to the editable transcript. Both versions are read aloud. Recording, playback, editing and discarding leave the cart unchanged. Try this with the screen hidden and NVDA running. |
| Run the keyboard path with **Alt+V**, **Alt+S** twice, **Ctrl+Enter**, **Alt+R**, **Alt+L**, **Alt+1**, **Enter**, **Alt+C**, then **Alt+R** | Hear and review the transcript and result list before each confirmation. Number focus alone leaves the cart unchanged. Enter adds the focused product once. In the cart, readback describes the verified items, quantities and subtotals. Try the same path with the visible buttons. |
| Find backpacks in VoiceCart and confirm the list. In separate reviewed recordings, say “Add the second product to the cart” and “Add the first product to the cart.” | Each command adds one unit of the corresponding confirmed offer. A missing, expired, or out-of-range reference adds nothing. If an add response is lost, use **Retry same operation** or **Stop and check request** before issuing another add. |
| In **Use VoiceCart**, enable **Speak responses** and submit the reviewed instruction `Add variant ID v-cheap` | Exactly one fixture backpack is added. Cart quantity is one. The on-screen receipt and meaningful spoken confirmation agree on item and quantity. |
| Repeat the response, reload, and reopen the cart | The confirmation remains truthful and the same cart still has quantity one. Replay with the original operation ID is covered by the automated HTTP/SDK suites. |
| Close VoiceCart and search `backpack` with currency INR and a maximum price of ₹500. Then combine department, colour, size, stock and sorting controls. | **Below** excludes the ₹500 fixture. **At most** includes it. The filters combine before pagination. Old results clear when each new search starts. **Clear filters** retains the search text. |
| Submit a negated instruction, an ambiguous choice, an invalid quantity of 0 or 100, or an unacknowledged result ordinal | No cart write. The UI asks for clarification or explains the supported recovery. |
| Stop during transcription, interpretation or playback. Deny microphone permission and try keyboard-only and NVDA navigation. | Stale results do not reappear. Stop does not reverse an already verified add. Typed search/cart remain usable and the user can understand the list and receipt. |
| Test unavailable cloud intent and unavailable local intent in a disposable run | The configured fallback or explicit recovery appears. Transport failure may use Qwen within the remaining deadline. An ambiguous instruction does not get retried through another model. |

Check a clean first launch, a normal restart, an actual microphone and speakers,
quiet and moderate-noise input, and the exact demo phrases. Use the
[manual acceptance matrix](../IMPLEMENTATION_PLAN.md#manual-acceptance-after-implementation)
for import, stale stock/price, uncertain writes, and merchant sandbox checks.
An incorrect or duplicate cart write, a false success receipt or a result that
silently drops an explicit filter blocks acceptance even if the turn was fast. A safe rejection
of a valid request is a functional miss to record separately.

## 3. Measure speed and compare providers

Use 20–30 matched pairs for a rehearsal comparison if the provider budget permits.
Keep the machine, browser, catalogue revision, audio, reviewed text and speech
settings fixed when comparing intent. Alternate which profile runs first across
the matched trials. Record the first turn after restart separately from warm
turns. Record actual provider use, including fallback, and keep failures,
timeouts, unexpected clarifications and missing audio in the denominator.

1. Use one recording that captures your voice, screen and speaker output on the
   same clock. Mark last speech, Stop/upload, visible transcript, reviewed submit,
   verified text/receipt and first meaningful audible words. Keep review time and
   the length of the spoken reply separate. A chime, speech button press or full
   WAV download cannot stand in for audible confirmation.
2. Use browser Network timings for `transcribe`, `query` and `speak`. Use app
   timings to divide `query` further into intent, lookup and cart verification.
   Network timings are useful for diagnosis without treating them as acoustic
   timings. Do not add parent and child spans that cover the same interval.
3. Compare raw STT before corrections using the same audio clips. Count wrong or
   missing IDs, amount/operator, quantity and negation. For intent, run the same
   reviewed text through each provider separately. Use the unchanged
   `tests/nlu_eval_v2.json` prompts plus fresh quantity and reference cases. The
   [local evaluator](NLU_EVALUATION_20261103.md#reproduce) supports the current
   Ollama service with `--url http://127.0.0.1:11434`. Compare exact matches and
   critical slots, record unexpected calls/writes, and retain the per-case data.
4. Save a row per attempt with profile/model, revision, expected/actual transcript
   and outcome, cart quantity/receipt, the timestamps above, and failure reason.
   Use authorized recordings or labelled fixtures. Report sample count, median
   and slowest successful turn, plus failure and target-pass counts over all
   attempts. This small rehearsal sample is not evidence for a production tail SLA.

The existing latency target is **less than 1.5 seconds from the end of speech to
the first meaningful audible response**. Report raw elapsed time as well as
the separate review interval. A transcript-to-text, submit-to-receipt or HTTP WAV
measurement answers a different question. In the November 28 Windows fixture run,
one cold voice add took 6.84 s and three warm adds took 4.12–4.33 s from PCM upload
to full WAV, with instant fixture review and pre-corrected IDs. This confirms the
software path and leaves acoustic acceptance open. For model promotion, require
at least baseline accuracy on the same bank and critical slots, zero wrong-action
proposals on the measured bank, and a material speed improvement. See the
[comparison gate and current benchmark](CLOUD_SETUP.md#5-comparison-and-promotion-gate).

## Black-box design: partitions and boundaries

Equivalence partitions group inputs with the same expected behavior; boundaries distinguish adjacent inputs where behavior changes. Representative cases below are executable, not generic examples.

| Interface / actual implementation | Valid classes and representative inputs | Invalid/unknown classes | Executable evidence |
|---|---|---|---|
| Money / PriceLimit, domain.py | INR 0, 1, 2^63−1; 99/100/101 under a 100 bound | negative, max+1, bool, float, wrong currency | test_syllabus money decision table; test_domain/test_catalogue |
| NLU, nlu.py | literal category/colour/size, under vs at most, explicit exact ID/current ordinal, quantity 1–99 | negated add, fabricated evidence, omitted literal constraints, malformed/extra/duplicate JSON, unsupported currency, quantity 0/100 | test_nlu and frozen nlu_holdout.json; actual model evidence preserves safe failure |
| Query/filter/pagination, browse.py | empty browsing query, bounded text, known category/brand/currency; page offset 0, limit 1–100 | wrong types, query >1000, limit 0/101, negative offset, invalid currency, nonboolean inclusive | test_dataset/test_web_customer; browser filters/empty-state checks |
| IDs/session, sessions.py | canonical UUID, live session; TTL 60/86400 | malformed UUID, TTL 0/59/86401, other session, exactly expired or later | test_syllabus exact microsecond expiry; test_cart isolation/reference tests |
| Quantity/cart | add 1, committed replay, target quantity 2, target 0 removes | 0 add, bool/nonint, >99, unavailable/unknown/stale/insufficient stock, changed offer/ID fingerprint | test_web_customer/test_cart/test_merchant |
| Catalogue import | full valid snapshot, optional unknown facts, source hashes/provenance, duplicate-free IDs | duplicate SKU/product/variant, orphan, unknown fields, stale expiry/revision, oversized input | test_persistence/test_dataset/test_admin |
| File/import size | exactly 128 MiB admitted to validation; 128 MiB+1 rejected before read | fake large list lengths reject max count before iteration | test_syllabus mocked filesystem metadata; no huge allocation claimed |
| Authentication | valid tenant/role/capability/admin bearer | absent/wrong/tampered/expired role or token, wrong tenant, trusted-host omission | test_http_foundation/test_admin/test_merchant |
| Merchant API | pinned local adapter, observed exact offer, original operation ID, bounded refresh IDs | wrong credential/session, insecure SDK URL, missing operation ID, cross-tenant record | Python contracts, actual Node SDK integration and TS expected-error checks |

Minimum/maximum money is tested without floating-point comparisons. Browser decimal price entry uses BigInt, sends exact minor-unit strings and preserves large JSON integers. Unknown prices/attributes/variants and empty catalogues remain distinct from a verified no-match. Parser input bounds are tested as contracts, not interpreted as measured catalogue capacity.

## Decision tables converted into tests

The tables are selective decision coverage, not an assertion that every Cartesian combination has been tested.

| Rule | Conditions | Expected effect | Actual test mapping |
|---|---|---|---|
| E1 | Active, required attributes match, current currency/price, available and enough known stock | Qualified | test_catalogue full-source/eligibility and test_web_customer add |
| E2 | Required attribute mismatches or price exceeds strict/inclusive bound | Rejected | test_catalogue and test_syllabus LT/LTE rows 99/100/101 |
| E3 | Missing required attribute/price/freshness/availability or potentially matching parent has no variants | Unknown; block stronger completeness claim | test_catalogue missing/unknown/parent coverage, test_persistence |
| E4 | Same query, relevant higher-price item vs irrelevant cheap accessory | Relevance and minimum roles remain distinct; hard filters precede rank | test_ranking and exhaustive 62-product test_persistence counterexample |
| I1 | Final transcript + exact schema + literal semantics + search-only | Search, no write | test_application search/partial/duplicate-final and test_nlu |
| I2 | Explicit add + no negation + exact eligible or complete structured cheapest | Prepare guarded command | test_application and test_cart exact/cheapest |
| I3 | Negated add, dropped amount/operator/attribute, fabricated substring evidence, ambiguity | Clarify/reject; no mutation | test_nlu critical/negation/address regression; frozen model failure retained |
| I4 | Subjective discovery/ambiguous variant/unpresented or stale ordinal | Require a current presented choice | test_application unacknowledged/other-session and test_cart list tests |
| C1 | New valid session/turn/offer/ID | Atomic cart increment + immutable receipt, verify then confirm | test_cart transaction/concurrency/recovery and real HTTP add |
| C2 | Same operation and fingerprint already committed | Return original receipt, no increment | test_cart/test_web_customer and Node replay |
| C3 | Same ID with different session/payload/operation namespace | Reject identity conflict | test_cart/test_web_customer and tenant/adapter tests |
| C4 | Changed revision/price/stock, expired session or superseded turn | No new confirmed write | test_cart/session/offer/concurrency paths |
| C5 | Uncertain connection/commit | Retain same ID; authoritative lookup/retry, never blind replacement | test_cart injected uncertain-outcome recovery |
| C6 | Increase target quantity vs reduce/remove | Increase revalidates total current stock; reduce/remove commits target-state receipt | test_web_customer and CartManagement contract |
| A1 | Committed verified receipt + TTS/playback failure | Preserve truthful text/receipt; repeat does not add | test_application template-after-commit and test_voice_delivery |
| A2 | Partial/stale/cancelled ASR or interrupted output | No commerce action; stale final/list cannot reappear | test_audio, real HTTP blocking-ASR cancellation, fake-media browser race |
| M1 | Local adapter current facts/committed merchant outcome | Confirm local authoritative receipt | test_merchant and Node actual local integration |
| M2 | Historical Amazon price/unknown stock | Read-only discovery, no live global-minimum/add claim | actual DATA_SQL evidence and test_dataset/test_web_customer |
| D1 | Authenticated admin + valid expected revision/full snapshot | Atomic create/edit/deactivate/import + actual history | test_admin and admin browser workflow |
| D2 | Bad role/token/duplicate input/stale publication | Reject, previous catalogue unchanged | test_admin and two-database credential isolation |

## Cause-effect graphs

Causes are real inputs/state; effects are asserted outcomes. AND nodes require all incoming causes. Unknown facts are not silently converted to false or true.

```mermaid
flowchart LR
 F[Final usable transcript] --> V[Schema and independent literal validation]
 N[No negated action] --> A[Explicit add authorization]
 V --> A
 A --> S{Selection verifiable?}
 S -->|Exact or complete structured minimum| C[Guarded command]
 S -->|Ambiguous or subjective| Q[Clarification / presented choice]
```

I1–I4 above are its executable decision table. Tests cover finalized/partial, negation, malformed semantics, exact selection and ambiguity; current model quality is separately measured, not assumed from schema tests.

```mermaid
flowchart LR
 H[Hard attribute match] --> K[Eligibility]
 P[Current correct-currency price within boundary] --> K
 S[Known availability and required stock] --> K
 K -->|All proven| Y[Qualified]
 K -->|A known contradiction| R[Rejected]
 K -->|Any unresolved required fact| U[Unknown / incomplete claim]
```

E1–E4 map to qualification/ranking tests. A stronger minimum needs complete sufficiently current source coverage, not a semantic shortlist.

```mermaid
flowchart LR
 I[Stable operation identity] --> T[Transaction guard]
 L[Live session and current authorized turn] --> T
 O[Revalidated observed offer] --> T
 T --> W[Atomic cart and receipt commit]
 W --> B[Fresh authoritative receipt lookup]
 B --> C[Confirmed text / optional speech]
 I -->|Committed replay| B
 I -->|Fingerprint conflict| X[Reject]
```

C1–C6 map to actual PostgreSQL mutation/concurrency/replay/recovery tests, including cross-namespace and cross-tenant scope.

```mermaid
flowchart LR
 E[Interrupted list or unreviewed transcript] --> Q[Explicit review / acknowledgement]
 Q -->|Current presented reference| A[Authorized selection]
 Q -->|Stale or incomplete| R[Search/replay and clarify]
 P[Playback failure after commit] --> T[Text preserves verified outcome]
 T --> N[Repeat without another mutation]
```

A1/A2 and I4 are tested through scripted device faults, real HTTP cancellation and browser review. Queued PCM does not prove audible receipt.

```mermaid
flowchart LR
 U[Unknown operation outcome] --> I[Keep original ID]
 I --> L[Lookup authoritative receipt]
 L -->|Found| C[Report original committed result]
 L -->|Prepared and authorized| R[Retry same command]
 L -->|Unavailable / unverified| W[Wait / repair service]
 W --> I
```

C2/C3/C5 and merchant contracts exercise the recovery decisions. Matching two implementations is not sufficient without an independent expected receipt/quantity oracle.

## White-box CFG and coverage

[CFG_ANALYSIS.md](CFG_ANALYSIS.md) is generated from 13 selected functions across application/NLU/search/ranking/cart/sessions/audio/voice/catalogue/ingestion/database/merchant/security. It records exact line numbers, nodes/edges/decisions, actual loops/early exits/context cleanup and declared exception handlers. Short-circuit Boolean terms are split. Nested callable/comprehension bodies are separately scoped; arbitrary implicit faults inside external libraries are not invented as explicit branches.

For each connected graph: V(G)=E−N+2P with P=1; count predicate equivalents plus one (binary decisions count once); count actual planar-embedding faces including the exterior. Edge subdivisions preserve distinct opposite/back edges while enumerating regions. The script verifies all three values agree and constructs an edge-independent basis with rank V(G). Each function lists concrete input banks and linked executable tests. Structural basis candidates can be infeasible; measured branch coverage is reported separately. **Full independent-path execution is not claimed** and unexecuted paths remain Not Run. This distinction is essential in a viva: cyclomatic complexity is a structural test-design guide, not proof of feasible/complete path coverage.

Actual statement/branch counts, covered/missing lines and missing branch arcs per file are in evidence/COVERAGE_20261102.json. `coverage report` and `coverage html` inspect them. Subprocess patching combines actual CLI child-process coverage. Native C++/ONNX/PortAudio internals and JS are outside Python coverage; browser/Node/real-model evidence is separate. No arbitrary 100% claim or omitted failing branch is used to improve the number. Remaining model/device/configuration/error branches are explicit areas for further tests.

## Loop testing

- Spoken-number parsing: zero/one/two/multiple words, scales, malformed adjacent words, early rejection and forbidden repeated scales (test_syllabus/test_nlu).
- Ingestion/embedding batches: 0/1/2/32/33 records, then second-batch failure; publication remains the original revision (test_syllabus). Parser upper-count/file-size boundaries are simulated without claiming a 250k-row load.
- Hash streaming: empty, one byte, exactly one 1 MiB chunk, one chunk plus one byte, invalid digest and mismatch (test_syllabus).
- Candidate/ranking loops: empty/one/many qualified items, duplicate/drop/injection policies, exhaustive 62-product counterexample, 2000-variant actual load (test_catalogue/test_ranking/test_persistence/stress).
- Pagination and rate-window loops: first/next/empty page, bounds and a 5000-key eviction workload (test_dataset/test_http_foundation/browser).
- Audio queues/callback loops: partial/final, stale/duplicate/cancel callbacks, repeated output, drain/abort/failure and late browser transcript (test_audio/test_voice_delivery/browser). Native device/human noise and long-session hardware soak are Not Run.

## Interface and integration strategies

Bottom-up: domain/oracle→real SQL ingestion/search→persistent sessions/cart. Top-down: application/API→scripted NLU or controlled ASR fault→assert no unsafe write, then actual local-model smoke separately. Drivers: isolated PostgreSQL runner, browser fixture server, Node SDK and stress script. Stubs: synthetic encoder/protocol/device fault adapters only inside tests; never installed as a production merchant/model. Incremental integration: each S8–S13 change preserved and reran prior suites. Regression includes package installation/SQL assets, real HTTP, customer/admin UI and tenant contracts.

Interfaces tested: frontend/backend schemas and decimal money; PostgreSQL publication/rollback/snapshots; bounded loopback inference and model digests; NLU/application literal authority; hard filters/ranking permutation; ranking/cart revalidation; PCM/ASR and TTS/drain; source/metadata/encoder publication; merchant auth/session/receipt; actual event/environment analytics. Exceptions/timeouts/uncertainty are asserted as explicit outcomes. No mock passing is counted as physical device or external merchant acceptance.

Back-to-back: deterministic in-memory/SQL qualification/minimum oracle, ranking policies on identical qualified fixtures, adapter/core receipts and actual reference/challenger model evidence. Each comparison also checks an independent expected outcome; two equal wrong answers are not correctness. Earlier three-case model smoke and the new frozen twelve-case holdout are different datasets/configurations and not pooled into an invented accuracy score.

## Stress, installation, smoke and acceptance

`stress.py` actually publishes 2000 labelled test variants, then runs 128 complete structured searches with 8 workers. LOAD_20261102.json records every workload parameter, elapsed/mean/median/exploratory P95, failures and client CPU/RSS. P99 is not estimated from this sample. This is not production capacity or full audio load. Concurrent sessions/cart/replays, repeated callbacks and injected service/commit failures are covered by source contracts; representative model contention/physical audio/long-session device soak remain separate gates.

The standard installation gate builds a fresh wheel, installs it into an isolated environment, verifies the import path and exercises PostgreSQL and packaged assets. The browser runner exercises separate compact and expanded fixtures using a disposable Docker database. Use `python -m scripts.demo --preflight` for an independent run with the prepared 2,000-product catalogue and pinned speech models. Record the exact profile used, including whether the preflight used synthetic audio. Release configuration changes still need an actual staging boot, credential and restore checks before public use.

Smoke commands: `voicecart --help`, `voicecart init-db`, `voicecart db-status`, native /health, source/wheel critical regressions, the customer/browser path and Node local merchant path. Normal initialization seeds no products. Real dataset discovery is separately exercised with 298 admitted historical rows, all non-actionable until current merchant facts exist.

Automated acceptance completed: text search/details/current-offer add/quantity/removal/replay/reload, admin guarded management/import/metrics, merchant local contract/isolation, keyboard/dialog/mobile and axe checked states. Actual fake-media/scripted-ASR browser tests prove review/cancellation UI only. **Not Run:** physical microphone/speaker/noise/echo/rupee/SKU comprehension, actual screen-reader speech and representative blind/low-vision user tasks; live external merchant integration; commercial redistribution clearance; real Docker platform; calibrated end-of-speech→meaningful audible latency. Acceptance requires their recorded results before a release claim.

Viva focus: explain why an LLM proposes intent while Python owns facts/writes; why unknown stock is not available; why LT and LTE differ at one minor unit; why a semantic top-K cannot prove a minimum; why committed receipt lookup precedes confirmation; why retries retain operation IDs; why branch coverage differs from path/human/device coverage; why a historical USD price is not a current INR offer; why physically isolated test/tenant databases prevent fixture/analytics leakage.

## Recorded continuation results

193 Python methods passed in source and 193 in a freshly installed wheel; no service skips under the full PostgreSQL driver. Combined coverage includes CLI children: 3210/3968 statements (80.90%) and 918/1332 branches (68.92%). Missing statements/arcs and 62 excluded lines remain visible in the raw report. Five Chromium customer/admin/keyboard/axe/scripted-capture/delayed-response tests and two actual local SDK Node tests passed; TS strict declaration checks passed. These counts exclude the seven Not Run manual/external acceptance cases and do not turn the separate 11/12 actual NLU quality result into a pass.

## Additive practical and current evidence — 3 November 2026

Use [PROFESSOR_PRACTICAL_PACK](../IMPLEMENTATION_PLAN.md) for exact fifteen-step presentation, concrete black-box tables, real money_text/rupees_to_minor CFGs/three complexity methods, feasible versus structural basis inputs, loop cases, verified commands and viva answers. [Quick checklist](../IMPLEMENTATION_PLAN.md) and [human register](../IMPLEMENTATION_PLAN.md) separate a witnessed practical from real device/user acceptance. [Additive report](../IMPLEMENTATION_PLAN.md) indexes fresh215-method evidence and retained failed runs. S14/S15/November2 counts above are historical; do not compare percentages without the exact source denominator.

Verification/CFG/test-report/load scripts now default to UTC run directories and accept --output-dir, refusing existing evidence outputs. Their direct-script entry points and module entry points are supported; run from repo root. Use python -m scripts.run_tests for named SQL methods; it owns disposable service state. Missing --postgres means skips and is not equivalent to the full accepted run. New current JSON retains commit/source fingerprint/runtime/command/outcome/warnings; same-agent repetition is not independent certification.
