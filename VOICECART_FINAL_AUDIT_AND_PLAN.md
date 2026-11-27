> **Execution update — 17 November 2026:** implementation is now authorised and
> underway/completed as recorded in [the live status ledger](docs/IMPLEMENTATION_STATUS.md).
> The original November 12 audit observations and proposed sprint details below
> are retained as historical rationale, not claims that fixed defects still exist.
> [Current architecture](docs/codebase/SYSTEM_ARCHITECTURE.md),
> [manual acceptance and next sprints](IMPLEMENTATION_PLAN.md), and
> [demo setup/cloud-credit plan](docs/DEMO_RUNBOOK.md) describe the new working tree.
> Original HANDOFF/HANDOFF_PERFORMANCE content is consolidated here; redundant
> narratives were archived with verified hashes before removal.

# VoiceCart: consolidated audit, architecture and implementation plan

Review date: **12 November 2026, Asia/Kolkata**. Source baseline: **`2815758c87939c5a93565842df7a8f38ac9a75af`**, package `voicecart` 0.2.0, last delivered sprint **S21**. This is the current handoff and the plan for **S22–S28**. Application changes described below are **proposed**, not implemented by this audit.

This document consolidates `HANDOFF.md` and `HANDOFF_PERFORMANCE.md`, corrects the distinction between their S15 and S21 evidence, and supplies one implementation backlog. The old filenames are compatibility pointers. Original handoffs remain retrievable from the baseline commit. Historical evidence and sprint documents have not been rewritten.

## Navigation

- [Decision and goals](#1-decision-and-goals)
- [Git repair and review scope](#2-git-repair-and-review-scope)
- [Verification and limitations](#3-verification-and-limitations)
- [Architecture and component coverage](#4-current-architecture-and-component-coverage)
- [Findings and priorities](#5-findings-and-priorities)
- [Security and threat model](#6-security-and-threat-model)
- [Pipeline performance and replacements](#7-pipeline-performance-and-replacements)
- [Customisable target architecture](#8-customisable-target-architecture)
- [Frontend and public readiness](#9-frontend-and-public-readiness)
- [Sprint implementation plan](#10-sprint-implementation-plan-s22s28)
- [Manual acceptance](#11-manual-acceptance-after-implementation)
- [Demo and interview preparation](#12-demo-and-interview-preparation)
- [Operating handoff](#13-operating-handoff-and-continuation-contract)

## 1. Decision and goals

**Keep the deterministic commerce core and PostgreSQL reference implementation. Make providers replaceable, repair recovery defects, and deliver a measured, polished demo before expanding public hosting.** A database or framework rewrite will not remove the largest measured latency cost: intent inference.

The two immediate outcomes are:

1. A convincing video demonstrating actual voice/text shopping, clear product results, verified cart outcomes and understandable fallback behaviour.
2. An interview explanation supported by source, architecture decisions, experiments, limitations and tests.

The product direction is a **composable commerce interaction layer**. Merchants may retain their own STT, TTS, intent model, catalogue/database, embeddings, search and cart. VoiceCart contributes interaction state, validated constraints, evidence and claim scope, accessible presentation, operation identity and recovery. Installing every VoiceCart model or copying every merchant record must not be required to obtain value.

“Integrate anywhere” means a documented adapter contract and supported hosting patterns; it cannot honestly mean every arbitrary database, website, locale or platform already works. Each platform still needs authentication, data mapping and conformance verification. A site that prohibits scripts, frames or backend integration needs its owner's integration cooperation.

### Current acceptance position

| Goal | Current position | Next gate |
|---|---|---|
| Functional local prototype | Substantial source and historical SQL evidence; new recovery defects found | S22 fixes and isolated SQL/browser regression |
| Impressive live voice demo | Not ready to certify: slow intent, physical audio unmeasured, assets absent here | S23–S25, real device rehearsal and recorded timings |
| Sub-1.5-second meaningful audible response | **Unachieved/unverified** | Defined device/workload and calibrated measurement; no synthetic acknowledgement substitution |
| Merchant provider customisation | Several protocols exist, but composition still selects local concrete implementations | S23 contracts, S24 independent provider choices, S26 merchant conformance |
| Scalable service | Bounded prototype, not a capacity claim | S27 realistic catalogue/voice/mixed workload and replica tests |
| Public launch | Not accepted | S27–S28 operational, privacy, rights and human checks |

These are separate gates. A good supervised demo need not wait for a public SaaS launch, but must not pretend historical metadata is live stock or label a fixture as an external integration.

## 2. Git repair and review scope

### Observed and completed Git repair

- Initial `main` was `f58709c45bcbc0ed99e166d16fd2b50b294ffdb9`, **7 ahead / 29 behind**, with an unfinished merge, 284 index-status entries and 12 conflicted paths.
- Live `git ls-remote origin refs/heads/main` confirmed GitHub `main` was exactly `2815758c87939c5a93565842df7a8f38ac9a75af`.
- Before resetting, copied the existing tracked worktree, index and merge metadata and created/verified a complete `git bundle --all` under **`.git/codex-recovery/20261112-015504/`**. The bundle retains the former local branch history. `worktree/` retains conflict-marker files. This recovery material is private local Git metadata, not a deliverable to push.
- Executed the user-requested `git reset --hard` to the named commit. Verified clean `main...origin/main`, exact HEAD and no tracked diff against that commit before creating audit documents.
- No push, force-push or new commit was performed. Ignored local assets were not cleaned. Subsequent working-tree changes are audit/documentation artifacts, not application remediation.

For recovery, inspect `status-before.txt`, `head-before.txt`, `history.bundle` and `worktree/` in that directory. Restore selected files only after comparing them with the desired baseline. Do not copy the old index wholesale into this checkout or restart the abandoned merge accidentally. Git objects/history are also recoverable from the verified bundle into a separate location.

### Review contract

Security Sentinel mode: **standard whole-application audit**, with focused second checks of transaction/recovery and frontend candidates. Codebase Deep Audit: **report-only**. Website Readiness: **discovery**. Frontend Craft: **UI audit and design plan**. No exploit against third parties, production database, migration, public scan, model API request, deployment or cloud-account creation was performed.

Inspected the parent `C:\Users\laksh\Dev\AGENTS.md`; no repository/deeper AGENTS file was found in the inventoried tree. Source review covers the 30 Python production modules, six migrations, SDK, packaged web assets, entrypoints, dependency/build/container configuration, test architecture and operational scripts. [Baseline inventory](docs/audit/2026-11-12/BASELINE_INVENTORY.csv) classifies **all 291 tracked baseline paths**; all **75 Python files** were parsed successfully.

Coverage treatment: production boundaries received source tracing; tests received suite execution where safe plus targeted source inspection of assertions, fixtures and fault injection. Large generated case/CFG documents and historical logs/JSON were inventoried and sampled/reconciled at the relevant final/model/load records, not read line by line as if they were new source. Vendor packages and model weights were not audited internally. Private ignored owner data, credentials and model files were not opened. Git history was preserved, not comprehensively secret-scanned.

## 3. Verification and limitations

### Fresh checks in this checkout

An isolated `.local/audit-venv` was created using Miniconda Python **3.13.11**. No other project's environment was installed into or repaired. The inherited shell pointed `python` at another project's venv, so commands used the explicit VoiceCart interpreter. Frontend verification used Node **26.7.0**, npm **11.19.0** and lockfile dependencies installed with lifecycle scripts disabled.

| Check actually executed | Result and scope |
|---|---|
| `python -B -m unittest tests.test_domain tests.test_catalogue tests.test_ranking tests.test_audio -q` | **99 passed**, preliminary service-free subset; included in, not additional to, the subsequent suite |
| `python -B -m unittest discover -s tests -v` | Runner reports **149 tests**, **one failure**, **12 skip records**. Verbose log has **147 passing methods**, **one failed method**, **one skipped method**, plus **11 skipped class setups**. Do not subtract class skips from executed-method counts. |
| Ruff check, Ruff format check | Passed on production, tests and scripts; 75 Python files already formatted |
| `mypy voicecart` | Passed, 30 source files; current configuration includes ignored missing imports |
| `bandit -r voicecart -q` | Exit 0; no findings reported for that configured source scan |
| `pip check` | Passed in isolated audit environment |
| `node --check` customer/admin/SDK | Passed |
| SDK guard test using `--test-name-pattern=SDK rejects` | One selected test passed; real SDK→HTTP→SQL test **not run** |
| TypeScript strict NodeNext declaration check | Passed using locked compiler; no runtime SDK response validation implied |
| `npm audit --json` | Exit 0, zero reported advisories in the lockfile dependency audit |
| Broad `pip_audit --skip-editable` | Exit 1: ten reported advisory entries, **five distinct IDs**, all on venv bootstrap **pip 25.3**. This is an audit-toolchain issue, not ten VoiceCart runtime vulnerabilities. Voice extras were absent. |
| Narrow runtime `pip_audit --disable-pip --no-deps -r .../runtime-requirements.txt` | Exit 0, no known advisories reported for the installed `psycopg 3.3.6`, `psycopg-binary 3.3.6` and Windows `tzdata 2026.6` subset. This does not cover uninstalled voice extras, container OS packages or model artifacts. |
| Recognisable-secret heuristic | Three patterns across baseline tracked content; see SUPPLEMENTAL.json. This is not gitleaks, an entropy scan or a Git-history/ignored-file scan. |
| Function-isolated frontend recovery reproduction | Confirmed new operation replaces unresolved original; network was stubbed, no cart write |
| Stubbed Python boundary reproductions | Confirmed receipt payload mismatch recovery, metadata shape acceptance, class-skip accounting error and accepted action intents silently defaulting explicit spoken quantities to one |
| Rendered UI | Actual shipped HTML/CSS/JS in installed Chrome, intercepted **explicitly fabricated audit API fixtures**. No horizontal overflow at 1440, 768 or 320px; axe reported zero violations in these customer states and admin login. Stale assistant acknowledgement reproduced. |
| `git diff --check` | Passed at audit checkpoint; rerun after final documentation edits |

Exact primary commands, exit codes and logs: [CHECKS.json](docs/audit/2026-11-12/CHECKS.json), [unittest.log](docs/audit/2026-11-12/unittest.log), [SUPPLEMENTAL.json](docs/audit/2026-11-12/SUPPLEMENTAL.json), [FRONTEND.json](docs/audit/2026-11-12/FRONTEND.json). Reproduction harnesses are in the same directory. They are audit artifacts, not product providers or new application regression tests. The first visual harness attempt failed because axe required an explicit browser context; the harness was corrected and the successful run is recorded. No application assertion was weakened.

Advisory responses and their exact scopes are recorded in [ADVISORY_OBSERVATIONS.json](docs/audit/2026-11-12/ADVISORY_OBSERVATIONS.json). Final [document QA](docs/audit/2026-11-12/DOCUMENT_QA.json) verifies local links/JSON and an empty application/test/configuration diff against the chosen baseline. All product fixes remain future work.

### What was not freshly verified

No Docker executable, project PostgreSQL/pgvector fixture, Ollama executable, provisioned voice/model files or running application service was available in this checkout. The Unix-socket `/tmp`/pgserver fixture workflow is not a supported native Windows substitute. Full SQL integrations, the original eight end-to-end browser tests, actual SDK roundtrip, wheel installation regression, container boot/restart/restore, physical microphone/speaker, cloud-provider latency, cloud quotas/balance, GPU and human screen-reader acceptance remain **not run here**. No load test was run during this audit.

Source review is evidence of code behaviour, not proof of a deployed configuration. Mocked boundaries deliberately establish narrow defects and UI rendering; they do not establish SQL isolation, actual model quality, merchant integration or acoustic latency. The audit cannot prove absence of vulnerabilities or undiscovered bugs.

### Correct historical baseline

The old handoff's 193+193 tests and five browser checks describe **S15**, not final S21. The actual [S21 engineering record](docs/evidence/20261103_S21_engineering/RUN.json) reports **218 source + 218 wheel test executions** on macOS, with zero service skips. The earlier directory named `S21_final` contains 215+215; directory naming alone is not evidence of the latest count. [S21 browser evidence](docs/evidence/20261103_S21_browser/RUN.json) reports eight passing browser tests. SDK historical evidence reports two tests.

[S21 coverage JSON](docs/evidence/20261103_S21_engineering/COVERAGE.json): **3244/3981 statements (81.49%)**, **933/1338 branches (69.73%)**, 62 excluded lines. Its combined coverage percentage is a different denominator. These are historical measurements, not rerun coverage on Windows. CFG independence and coverage percentages do not prove execution or feasibility of every business path.

## 4. Current architecture and component coverage

### Important end-to-end paths

```mermaid
flowchart LR
  Browser[Customer / admin browser] --> HTTP[Same-origin bounded HTTP]
  SDK[Server-side merchant SDK] --> HTTP
  HTTP --> App[ShoppingApplication / turn state]
  HTTP --> Adapter[LocalMerchantAdapter]
  App --> NLU[Ollama extraction + independent validation]
  App --> Search[PostgresCatalogue]
  Adapter --> Browse[CatalogueBrowser]
  App --> Cart[CartService / CartManagement]
  Search --> PG[(Dedicated PostgreSQL + pgvector per merchant)]
  Browse --> PG
  Cart --> PG
  HTTP --> Speech[Concrete Whisper / Piper adapters]
  HTTP --> Events[Numeric events]
  Events --> PG
```

The diagram intentionally does not claim all traffic already passes through a replaceable merchant interface. Natural-language application flow directly uses local database/session/cart/search services; customer browse uses the adapter. This split matters for customisation.

1. **Browse:** create/resume signed customer session → register turn → query filters → optional embedding → consistent SQL snapshot → lexical/dense scoring and Python pagination → labelled product DTOs. Historical discovery does not authorise writes.
2. **Assistant:** registered turn and final-once claim → catalogue freshness check → full alias vocabulary → pinned Ollama schema extraction → independent literal/type/negation/amount validation → exact/structured/discovery route → results or deterministic add → receipt.
3. **Add:** caller or application allocates operation UUID → fingerprinted prepare → session/advisory/catalogue/variant locks → requalify current revision, price, quantity and expiry → cart row plus immutable receipt commit → fresh receipt read. Unknown outcomes retain original identity; cancel cannot undo a committed write.
4. **Quantity/removal:** lock session and operation → replay existing matching fingerprint or reject collision → validate increases against current catalogue → update/delete line → immutable adjustment → fresh receipt read. The uncertainty branch has the VC-04 identity defect.
5. **Voice:** browser captures/resamples bounded PCM → HTTP Whisper final transcript → explicit review/correction → selected browse/assistant path. Speech output separately synthesises the remembered response into a whole WAV; browser downloads the full blob before playback. Native CLI uses a different controller/output path.
6. **Publication:** validated full snapshot → optional embedding batches outside write transaction → compare-and-set previous revision → atomically replace products/variants/search/metadata and record import history. Normal startup seeds no catalogue.

### Component audit and coverage ledger

“Reviewed” here means the recorded source pass, not unrestricted runtime acceptance.

Coverage owner for every row: the primary coding agent. Passes were architecture/data-flow mapping, functional/contract/failure tracing, security/trust-boundary review, performance/concurrency review, test/evidence review and a separate candidate verification pass. UI had an additional rendered fixture pass. No second human or independent third-party reviewer is implied. Runtime gaps are recorded per row and in section 3.

| Component / evidence | Current responsibility and tests inspected | Assessment / planned change |
|---|---|---|
| `domain.py`, `catalogue.py`, `ranking.py` | Immutable integer-money/three-valued eligibility/claim contracts; domain, catalogue, ranking and practical tests | **Reviewed; retain.** Exhaustive eligible minimum differs from relevance. Ranking policy must return a permutation of already eligible IDs. Move storage execution behind ports without weakening these invariants. |
| `database.py`, migrations 001–006 | Parameterised SQL, checksummed migration lock, CAS publication, full snapshots, vocabulary revision cache; persistence/restore tests | **Reviewed; runtime blocked.** Strong single-store consistency choice. Full hydration, per-operation connections and full replacement limit scale. Keep PostgreSQL default; add bounded query methods and later measured pooling. |
| `ingestion.py`, `dataset.py`, download tool | Strict top-level products/variants, provenance/hash, partial historical imports; import/dataset tests | **Reviewed.** Metadata nested shape incomplete (VC-05); snapshot limit is not capacity. CLI limit 128MiB vs HTTP 2MiB is intentional but needs a documented large-source path. Do not import historical stock as current. |
| `embeddings.py`, `local_http.py`, `network.py` | Finite unit vectors, digest/generation, explicit serializer, bounded local transport, disabled proxies/redirects, allowlisted deployment hosts; vector/protocol/security tests | **Reviewed.** Good local-default controls. Concrete Ollama typing limits provider choice. Cloud transport must be a separate opt-in adapter, not relaxed local-host checks. |
| `nlu.py`, model evaluation scripts/banks | Exact JSON schema, evidence spans, quantity/negation/price/ordinal validation; protocol and scorer integrity tests | **Reviewed.** Explicit quantity omission is unsafe (VC-18); actual model quality also remains limited (VC-14). Every request rechecks tags/show and sends vocabulary. Repair validator, then add provider-neutral extraction envelope and token budget. |
| `application.py` | Deterministic orchestration; final-once, cancellation, known receipt rendering; application tests | **Reviewed; SQL runtime blocked.** Useful interface `Interpreter`, but direct concrete storage/cart access and process-local response state (VC-02/10/12). Separate orchestration from storage/provider construction incrementally. |
| `sessions.py` | Session expiry, persisted active/accepted turns, presented-list checks, cancellation and cascade cleanup; application/persistence/transaction tests | **Reviewed; runtime blocked.** Persistent fences protect writes. Repeat/cancellation event/delivery state is partly process-local; list acknowledgement and operation correlation need durable contracts. |
| `cart.py`, `cart_management.py` | Atomic add/quantity/remove, fingerprints, locks, original-ID replay, receipts, fault recovery; cart and extended transaction tests | **Reviewed; runtime blocked.** Retain transaction invariants. Fix VC-04; optimisation must avoid reading the whole catalogue for a single exact mutation. Local cart is not stock reservation. |
| `merchant.py`, `merchant_api.py` | Shared protocol, local adapter, server-facing add/lookup/refresh/receipt routes; merchant isolation and SDK integration tests | **Reviewed; runtime blocked.** Refresh rereads local DB; it is not upstream refresh. Split catalogue/cart authority and inject adapters. Merchant/customer identity is BFF responsibility. |
| `server.py`, `http_security.py`, `web_api.py`, `admin.py` | Host/Origin checks, role/tenant capabilities, framing/body limits, 24 worker slots, admin CAS updates; HTTP/admin/security/merchant tests | **Reviewed.** Local boundaries sound within stated threat model; no confirmed cross-tenant bypass found. Public operation needs stage budgets, maintained hosting, least privilege, trusted-proxy design and rotation (VC-13/15/17). |
| `audio.py`, `voice.py` | Half-duplex token fencing, explicit output ownership, bounded native output queue, artifact hashes, ASR/TTS locks; 99-test subset includes audio contracts; delivery tests ran in broad suite | **Reviewed; real model/device blocked.** Preserve truthful onset reporting. Browser and native lifecycles are separate. Web buffering and object URL cleanup need work (VC-07/08). |
| `web/index.html`, `app.js`, `style.css` | Browse/review/assistant/dialog/cart/retry/status/keyboard/mobile; customer/failure browser test source | **Reviewed and fixture-rendered.** Good semantic foundation. Fix unresolved operation replacement and stale states, compact demo hierarchy, capability-aware copy and real readiness. No redesign implementation in this audit. |
| `web/admin.html`, `admin.js` | Sign-in, snapshot editor, metrics/import/export/health; admin browser/HTTP tests | **Reviewed; login fixture-rendered.** Actual authenticated backend not rerun. Full exports and whole-snapshot edits are prototype-scale; paginate/query server-side, guard async errors and concurrent publish UI. |
| `sdk/*.mjs`, `.d.mts`, type fixture | Server-only bearer client, secure origin checks, no write auto-retry, stable ID required | **Reviewed; syntax/guard/types passed.** Real roundtrip not rerun. No published browser widget or npm package. Need typed error/outcome DTOs, capabilities, budgets and conformance (VC-17). |
| `telemetry.py`, `events.py` | Context-isolated bounded numeric spans, runtime counters, aggregate events/retention; telemetry tests and admin assertions | **Reviewed.** No raw query/audio events by design. Add provider/model/queue/turn timing metadata safely; do not sum overlapping spans. Synchronous post-response event write consumes worker time. |
| `cli.py`, `__main__.py`, settings | Explicit no-seed setup and concrete composition, text/native voice, administrative import/search/add/retry | **Reviewed.** CLI and web must share a composition root/provider policy. Current env files are templates; settings reads environment, not an automatic dotenv loader. |
| Dockerfile, Compose, ignore files, manifests | Nonroot/read-only backend, private DB volume, explicit migrations, pinned image digests, development test dependencies | **Reviewed; runtime blocked.** Docker installs base package only and no voice/model mount/profile is configured. No tracked CI workflow; bootstrap advisory and platform gates remain open. |
| `verify.py`, browser fixture server, preview, stress/model/manual scripts | Owned disposable DB guards; explicit model/device drivers; resource/timing/packaging checks | **Reviewed with targeted script tracing.** Unix development fixture, legacy bundled PG and `resource` imports are not native Windows support. Keep owner-DB refusal. Add cross-platform supported harness and CI; do not bypass guards to obtain green tests. |
| Evidence generation, CFG and test-case reports | Run provenance, source hashes, result accounting, frozen evaluation and generated teaching documents | **Reviewed at tooling contracts and relevant records.** VC-09 class skip accounting; evidence index hardcodes November 3. Use generic run manifests and portable relative path hashes; preserve historical files. CFG is structural analysis, not exhaustive path execution. |

### Architecture decisions to retain

- Integer minor units, explicit currency, unknown/stale facts and scoped claims.
- Exact identifiers distinct from subjective discovery; exhaustive eligible minimum distinct from top-k similarity.
- Model extraction separated from authoritative product facts and writes.
- Full publication CAS, consistent reads, requalification at mutation, durable fingerprint and immutable receipts.
- Same-origin browser/BFF pattern and server-only merchant credentials.
- Optional inference/embeddings and accessible text fallback.

Avoid introducing microservices, a queue broker, Redis, a vector database or a frontend framework simply to look scalable. Add a dependency only for a demonstrated contract/measurement need. A modular monolith with bounded model workers and a maintained HTTP deployment is an appropriate next step.

### Requirement/experiment traceability

The existing execution plan's E01–E11 experiments remain useful acceptance categories. Their recorded checkpoints are not automatically accepted for the new provider/deployment scope.

| Existing requirement | Preserved contract / present gap | Planned acceptance |
|---|---|---|
| E01 correctness | Integer money, LT/LTE, unknown facts, complete-source claims; new quantity omission defect | S22 raw-intent and SQL no-write tests; S26 SQL-vs-domain oracle |
| E02 NLU | Critical-slot/action checks and frozen-bank methodology; actual safe rejections and unsafe omission boundary | S22 validator repair; S24 newly frozen provider quality comparison |
| E03 ASR | Final-only transcript/review; physical accents/noise/amounts not accepted | S24 paired providers; MAN-04/05/06 |
| E04 retrieval | Hard filtering and scoped discovery; relevance not human-calibrated | S26 oracle/recall and judged relevance; S27 scale matrix |
| E05 TTS | Verified text, no fake onset; whole-buffer web delivery | S24–25 meaningful-audio/stop/comprehension; MAN-06/07 |
| E06 state | Session/turn/receipt identity; new response-loss and mismatch defects | S22 recovery/quantity tests; S27 cross-process replay |
| E07 latency | Original <1.5s meaningful acoustic goal remains unmet/unverified | S24 measurements and explicit review dwell; MAN-06 |
| E08 accessibility | Semantic UI/text fallback, checked keyboard/axe states; human AT gate open | S25 browser transitions; MAN-08/09 and representative users |
| E09 recovery/privacy | No seeding/content telemetry; effective permissions, retention and deployment gaps | S22 supported environment; S27 restore/rotation; S28 rights/privacy |
| E10 price/relevance | Lowest eligible price differs from overall relevance; no arbitrary ranking guarantee | S26 complete-minimum oracle and source/claim labels; user comprehension |
| E11 storage | PostgreSQL reference chosen for consistency; no universal speed comparison | S27 query/resource evidence; alternative store only when an actual target justifies comparison |

## 5. Findings and priorities

Status vocabulary: **Confirmed** = reproduced narrowly or directly established by source/contract; **Design risk** = current boundary that prevents a target or creates a deployment hazard, without claiming an observed exploit; **Historical quality limitation** = actual old measurement, not rerun. P0 blocks reliable mutation demonstration; P1 is required for the intended provider/demo architecture; P2 addresses operating scale/public launch. Severity is assigned to defects, not invented for design preferences.

### Prioritised ledger

| ID | Status / severity / priority | Finding | Sprint |
|---|---|---|---|
| VC-01 | Confirmed / High correctness / P0 | New UI mutation overwrites unresolved original operation | S22 |
| VC-02 | Confirmed source defect / High correctness / P0 | Assistant mutation has no durable client recovery identity when HTTP response is lost | S22 |
| VC-18 | Confirmed validator defect / High correctness / P0 | Omitted extractor quantity lets “add eleven” or “add zero” authorise one item | S22 |
| VC-03 | Confirmed platform defect / Medium / P1 | Unix secret permissions and fixture tooling are not native Windows acceptance | S22 |
| VC-04 | Confirmed stub reproduction / Medium / P0 | Adjustment recovery accepts receipt without checking intended payload fingerprint | S22 |
| VC-05 | Confirmed import contract defect / Medium / P1 | Accepted nested metadata can break browser product rendering | S22 |
| VC-06 | Confirmed browser reproduction / Low / P1 | Assistant non-list outcomes retain stale acknowledgement and summary state | S22 |
| VC-07 | Confirmed by source / Low / P2 | Interrupted/replaced browser audio leaks object URL lifetime | S25 |
| VC-08 | Design risk / P1 | Whole-response TTS buffering and serial stages delay meaningful audio | S24–25 |
| VC-09 | Confirmed / Low reporting integrity / P1 | Evidence parser miscounts class-setup skips as executed skipped methods | S22 |
| VC-10 | Design gap / P1 | Provider/merchant protocols are not independently composable end to end | S23–26 |
| VC-11 | Design risk / P1 before scale | Full catalogue hydration/scoring/pagination and full publication grow with source size | S26–27 |
| VC-12 | Design risk / P1 before replicas | Repeat, cancellation events and response memory are process-local | S23, S27 |
| VC-13 | Security/availability risk / P1 before public access | Global HTTP slots and per-IP counts do not bound per-stage cost, queue wait or total deadline | S24, S27 |
| VC-14 | Historical quality limitation / P1 | Small-model latency win loses slots; 4B also rejects valid authored cases | S24 |
| VC-15 | Deployment/supply-chain gap / P1 demo environment, P2 launch | No fresh maintained service/container/voice installation acceptance or tracked CI; toolchain pip advisories | S22, S27 |
| VC-16 | Readiness / P2 before public launch | Privacy/rights/SEO/operational decisions do not match a general public merchant service yet | S25, S28 |
| VC-17 | Integration/security design risk / P1 | SDK bearer has administrator breadth; weak response types and no external provider conformance | S23, S26–27 |

### VC-18 — explicit spoken quantity silently defaults to one

**Evidence:** `nlu.py:310`, `validate_interpretation` quantity-default/omission branch. The missing-quantity guard recognises digits and only selected words two through ten. With `quantity:null`, otherwise valid exact-ID extraction and literal add evidence, **“add eleven AUDIT-V” and “add zero AUDIT-V” both validate as `explicit_add=True, quantity=1`**. The boundary harness reproduces both using fabricated IDs and no network/SQL. `_add` passes those validated constraints into the exact-variant cart path; no downstream check can reconstruct the dropped quantity from the original transcript.

**Expected/actual and impact:** explicit unsupported/missing/conflicting quantities must produce clarification or the correctly extracted supported quantity. Instead, an extractor omission can authorise the wrong quantity, including one item for a zero-item request. This is not merely a safe false rejection or a slow-model issue. No real model was induced to emit this output and no cart write was performed; the confirmed defect is that the independent safety boundary accepts it. A correct extractor providing the explicit quantity is a compensating case, not a repair of the omission path.

**Fix:** independently detect supported cardinal/quantity phrases in the action's quantity position and require matching extracted quantity, or clarify when syntax is unsupported/ambiguous. Default one only when no explicit quantity requirement is present. Reuse the validated number parser without treating budgets, ordinals or identifier digits as quantities. Zero/negative/above-limit requests must not become positive adds. Keep strict type/stock checks and total-vs-unit budget validation.

**Regression:** exact-ID and ordinal adds with omitted quantity and zero, eleven, nineteen, twenty-one, ninety-nine, above-99, negative and ambiguous forms; corresponding correctly extracted cases; price/identifier numbers must not trigger false quantity detection. Add application tests proving rejected interpretation creates no command or receipt. Validate independently of the chosen model/provider. Include this in S22's P0 gate before any demo writes.

### VC-01 — unresolved operation replaced by a new operation

**Evidence:** `voicecart/web/app.js:14`, `mutate`, and add/update/remove handlers at lines 16/18. `mutate` guards `busy`, then assigns `pending={resource,body}` without checking an existing unresolved operation. `busy` is cleared after network failure. Add controls remain actionable and generate a new UUID. Server-side pending checks only cover prepared commands, not a previously committed command whose response the browser lost.

**Trigger / expected vs actual:** lose the response after an add commits; click Add again. Expected: preserve original identity and offer reconciliation. Actual: a second UUID can be sent, the original pending record replaced and the local cart incremented again. Scope is local cart quantity; no checkout/payment effect was demonstrated. [Audit harness](docs/audit/2026-11-12/frontend_repro.mjs) executes the actual `mutate` function with a stubbed lost response and confirms two different IDs dispatched and original pending cleared.

**Fix:** a single unresolved-operation state machine. Permit only reconciliation or replay of the identical fingerprint while unresolved; disable new mutation controls; keep read-only cart lookup available. Clear pending only on verified committed receipt or explicit definitive rejection/cancellation. A presentation refresh error after known success must not reclassify the committed operation as pending. Retain identity across reload and connection loss.

**Regression:** commit then drop response, click different Add/Update/Remove, reload, reconcile original; one mutation and original identity retained. Cover definitive rejection vs unknown outcome vs successful commit followed by cart-refresh outage. High confidence in UI defect; actual SQL drop-response reproduction remains an S22 integration check.

### VC-02 — assistant response loss loses mutation identity

**Evidence:** `application.py:206` `_add` generates UUIDs internally; `web_api.py:177` query route returns `app.final` only after completion; `web/app.js:25` `assistantSearch` persists an operation only when a response contains `code==='outcome_unknown'`. A lost successful response contains no such received ID. A repeat search registers a new turn, so final-once protection for the old turn does not prevent a new add.

**Precondition / impact:** a valid explicit assistant add commits and the browser never receives its response. The UI warns the user to check but cannot reliably reconcile that specific request from persisted state. Repeating it can generate another operation. There is recent operation history, but it is a manual compensating path, not deterministic request correlation. No live exploit or SQL mutation was performed for this candidate; the failure path is directly established by source.

**Fix:** persist a client request/turn identity before submission and a durable server mapping from `(tenant, session, request_id)` to outcome/operation before mutation. Define one stable operation identity for a mutating turn. On replay/status lookup, return the original receipt or unknown/definitive result without rerunning an accepted mutation. Do not depend on `_last` for recovery. Registering the request must not itself authorise an add.

**Regression:** inject response loss after commit, browser reload and server restart; recover the same request and original receipt, quantity unchanged. Reject altered text/fingerprint using the same request ID. Race cancel with accepted final and verify committed vs cancelled outcomes are honest.

### VC-03 — Windows permission and harness mismatch

**Evidence:** `scripts/init_secrets.py:7`, `scripts/preview.py:18`, `scripts/verify.py:69`, `tests/database_support.py:12`; benchmark/stress scripts import Unix `resource`. Fresh `test_syllabus...test_secret_provisioning_private_parent_and_container_readable_files` fails: expected directory mode `0o700`, observed `0o777` on Windows. The provisioning subprocess itself completed in this run; do not misreport an unobserved `fchmod` crash.

**Impact:** POSIX mode bits do not establish Windows ACL privacy, and the existing private Unix-socket disposable DB runner does not supply native Windows service acceptance. This blocks a reproducible local technical demo/setup claim on the user's host. No other-user file access was attempted; confidentiality impact needs ACL validation.

**Fix:** explicitly select a supported Windows deployment path (prefer Docker Desktop/WSL2 Linux for database/model service parity, with native browser/UI) and document it. If native secret provisioning is supported, use and validate Windows ACLs; keep POSIX behaviour on Unix. Add isolated fixture ownership for the supported platform, portable temporary roots/resource metrics, and platform-specific tests. Never point destructive tests at an owner DSN or weaken permission assertions to make the current test green.

**Regression:** clean selected Windows path, effective ACL check, no credential output, idempotent refusal to overwrite, container UID read-only mount, and existing Unix permission tests. Requires owner environment installation only when implementation/setup is authorised.

### VC-04 — quantity uncertainty recovery returns a mismatched receipt

**Evidence:** `cart_management.py:39`, exception recovery at line 120 and final verification at line 128; `receipt` returns JSON without stored fingerprint. Normal replay checks `old['fingerprint']`, but the connection-error branch returns any receipt for the same session/operation. [Boundary harness](docs/audit/2026-11-12/boundary_repro.py) simulates failure of the first connection and an existing receipt for variant OLD/quantity 1, then requests NEW/quantity 2 using that ID; OLD is reported as success.

**Impact / precondition:** caller reuses an operation ID with altered payload while the initial DB call fails. It can falsely report the wrong adjustment as confirmed. The reproduction does not show an incorrect SQL write or cross-session read. Normal successful-connection fingerprint rejection is a compensating control, but does not cover the error path.

**Fix:** return an internal receipt record including fingerprint/session/identity, verify it against the requested fingerprint in every recovery and postcommit path, and expose only the public receipt DTO. A mismatch is a definitive identity conflict, not success. Preserve the operation ID.

**Regression:** existing ID/different variant, quantity or currency plus initial connection failure; response loss after a matching commit still recovers. Use real isolated SQL fault injection as well as the narrow unit case.

### VC-05 — metadata validation and frontend assumptions disagree

**Evidence:** `ingestion.py:171` validates provenance/size/brand but not `images` element types or other display shapes. `web/app.js:16` calls `(item.metadata.images||[]).find(...)` and dereferences image entries. Boundary reproduction proves a provenance-valid `images` object is accepted.

**Trigger:** authorised import or upstream catalogue contains an object instead of an image array, or null image entries; shopper opts into images. Expected: invalid data rejected or safe render fallback. Actual: a TypeError can stop product rendering. This is an authenticated data-quality path, not demonstrated XSS or an anonymous import exploit.

**Fix:** validate/normalise a bounded public product DTO, image array/object/URL and attribute shapes. Keep raw owner provenance separate; frontend also tolerates unsupported optional data. Keep textContent and restricted image hosts. **Regression:** accepted DTO with empty/missing images works; wrong types/null entries/oversized arrays fail import or are explicitly normalised; browser results and text fallback remain usable.

### VC-06 — stale acknowledgement and list summary

**Evidence:** `web/app.js:25–27` sets `lastListing` and shows `ack-list` for a list but does not clear them on the no-list branch; `total`/summary are also left from the previous outcome. Rendered actual JS with fixture assistant list followed by `outcome_unknown` retained the acknowledgement button and “Verified eligible results” summary. [FRONTEND.json](docs/audit/2026-11-12/FRONTEND.json).

**Impact:** misleading or unusable selection controls and confusing screen-reader state. Backend acknowledgement/turn checks still reject invalid references; no bypass was demonstrated. **Fix:** clear current list, acknowledgement, totals and cheapest/summary state at new-turn and non-list/error transitions; preserve only explicit operation recovery state. **Regression:** results→clarification/error/unknown/cancel/new browse, keyboard focus and live-region announcements; no stale selectable list.

### VC-07 — browser audio URL lifecycle

**Evidence:** `web/app.js:19–21`: created blob URLs are revoked only in `audio.onended`; stop or replacement pauses playback, clears `audio` and does not revoke the URL. **Impact:** repeated interruptions retain blob resources for the document lifetime. Low severity; memory growth was not benchmarked. **Fix:** one playback owner with idempotent pause/revoke/abort cleanup on ended/error/replacement/stop/pagehide; guard against late callbacks clearing a newer stream. **Regression:** spy on object URL creation/revocation through every terminal path, then verify with repeated real playback. Do not claim this removes acoustic latency by itself.

### VC-09 — evidence class-skip accounting

**Evidence:** `scripts/evidence.py:85`, duplicated parsing in `record_run.py`; `unittest.testsRun` excludes skipped class setup holders but `result.skipped`/summary includes them. Existing parser subtracts all skips from testsRun. Boundary harness: one passing method plus one skipped class is reported as zero passes. The fresh broad audit log illustrates this distinction.

**Fix:** capture structured unittest result events with separate executed methods, class fixtures, subtests, skips and source/wheel executions; retain raw framework totals. Avoid trying to infer distinct method coverage from multiple text runs. Make generic evidence indexing and canonical POSIX relative-path hashing part of this change. **Regression:** class skip, method skip, setup/teardown error, failing subtest, empty suite and repeated source/wheel executions. Historical JSON stays immutable; corrections are derived records.

### Design/acceptance concerns requiring implementation

| ID | Source / why it matters | Minimal direction and verification |
|---|---|---|
| VC-08 | `web_api.py:304`, `app.js:19`: `list(synthesize(...))`, WAV construction, complete blob fetch. Native ResponseSpeaker already accepts chunks. | Start with short truthful confirmations and real stage timing. Add transport streaming only after a measured need, with turn-fenced chunks, bounded buffers and final receipt authority. Compare first meaningful audio, not only total synth time. |
| VC-10 | `cli.py:49`, `server.py:64–78`, `web_api.py:267/295` instantiate local concrete adapters; application directly owns DB/cart/session. | Explicit composition root and independent typed ports. Keep local defaults and separate cloud transports. Conformance matrix must prove mixed combinations, not just presence of Protocol classes. |
| VC-11 | `database.py:194`, `search.py:57`, `browse.py:17`, `merchant.py:65/95`, `cart.py:_execute_once`, `cart_management.py:overview`. Whole snapshots even for exact lookups/cart, exhaustive vector and lexical row transfer, Python sort/pagination, repeated full publication. | Parameterised targeted queries, server-side hard filters/order/pagination, complete exact-minimum path, measured index/query plans. Incremental/revisioned publication later. ANN only for discovery with explicit recall/claim scope. |
| VC-12 | `application.py:77–82` `_last/_events/_turns`; speech cache and limiter also process-local. Durable active turn fences exist in SQL. | Persist response/request outcome and presentation identity; read cancellation from durable state at action boundaries. Begin with one worker process or documented affinity. Before replicas, test cross-worker repeat/speak/cancel and restart recovery. |
| VC-13 | `server.py:109/113/163`, `http_security.py:85`, local HTTP and speech locks. 24 global HTTP slots, rate counters keyed by source IP; socket timeout is not an overall inference deadline. Several sequential calls can each consume a timeout; locked model work can occupy slots while waiting. | Per-tenant/stage concurrency and bounded queue admission, total monotonic turn deadline, circuit breaker, retry budget, cancellation and prioritised stop/status. Maintain safe 429/503 responses. Validate proxy IP trust; never blindly trust X-Forwarded-For. Load only an authorised disposable environment. |
| VC-14 | Actual frozen model JSON / NLU report, not a new measurement. 4B quantity exact 2/4; 0.6B slot recall 0.2326. | Separate development cases and a newly frozen quality bank; retain action/critical-slot validator. Compare cloud and local candidates on identical cases with timeouts/failures retained. No speed-only promotion. |
| VC-15 | Docker base package excludes voice extras, Compose has no voice artifact mounts/model groups; runtime acceptance not recorded here, no tracked CI. pip25.3 bootstrap has reported advisories in audit env. | Pin/patch build bootstrap separately from runtime dependencies; supported platform CI, wheel/assets check, maintained PG/container boot and restore; optional voice and cloud profiles. Do not label the toolchain finding a psycopg flaw. |
| VC-16 | Local-only copy, no completed public policy/data-rights/vendor decisions, no project LICENSE; historic dataset/voice terms unresolved. | Capability-aware disclosures and demo rights before recording; public privacy/operations/SEO gates in S28. No generic global compliance claim or unnecessary tracker/banner. |
| VC-17 | `admin.authorized`, `merchant_api`, SDK `.request`: same admin authority for merchant use, mostly Record/unknown response types; backend adapter is local only. | Separate merchant integration scope from catalogue-admin scope, typed outcomes/errors/capabilities, response/timeout limits, explicit customer/session mapping and versioned provider conformance. Keys stay server-side. |

## 6. Security and threat model

### Assets, actors and invariants

Assets: tenant catalogues/provenance, admin/integration/provider secrets, shopper cart/session state, operation receipts, microphone PCM/transcripts and model/compute quota. Actors: anonymous shopper, same-tenant shopper, another tenant, merchant BFF, administrator, operator, untrusted catalogue text/model response and dependency supply chain.

| Trust boundary / attack classes | Evidence and enforced control | Residual issue / status |
|---|---|---|
| Browser→HTTP: CSRF/CORS/host confusion, framing, resource abuse | Exact Host/Origin, Strict/HttpOnly scoped capabilities, JSON/content-length/body limit, bounded IP limiter and workers; security tests inspected | Reviewed. Same-origin policy is deliberate. Public reverse proxy/TLS/trusted IP and expensive-stage budgets need validation; do not open wildcard CORS to enable integration. |
| Customer/admin/merchant→tenant data: IDOR/roles/isolation | Role+tenant+expiry HMAC capability checks, session validation, distinct DB identity per configured merchant; tenant and route tests | Reviewed in source; real SQL not rerun. No cross-tenant bypass confirmed. Customer authentication/identity belongs in merchant BFF for real accounts. Integration key privilege breadth is VC-17. |
| User/model→commerce authority: prompt injection, hallucinated actions/facts | Exact schema/types, literal evidence, negation/budget/quantity guards, deterministic qualifying search, final-once, result acknowledgement, current fact recheck | Reviewed. Guards reduce risk; they do not prove all semantic misunderstandings impossible. Model score/confidence must never supply stock/current price or bypass permissions. |
| Cart request→commit/receipt: replay/race/uncertainty | UUID/fingerprint, per-session/advisory locks, current revision/price/stock/expiry, immutable receipts, new-connection verification | Reviewed; retained SQL tests cover important races historically. VC-01/02/04 are gaps in client/end-to-end outcome integrity. |
| Catalogue→SQL/DOM/terminal: SQL injection/XSS/control chars | Parameterised queries, validated domain types, textContent, terminal display_text, restricted image URL prefix/CSP | No confirmed injection candidate from these traced paths. Rejected XSS candidate: imported titles render via textContent, not innerHTML. Nested metadata shapes remain VC-05. |
| Operator-configured inference/DB→network: SSRF/credential forwarding | Loopback defaults, explicit service-host allowlists, no proxy/redirect local client; SDK HTTPS or loopback only and redirect refusal | Reviewed. Cloud adapter endpoints must be fixed operator config with TLS, destination policy and secret isolation. Do not accept model/base URLs from shopper payloads. |
| Secrets/files/artifacts: disclosure/tampering/supply chain | Ignored secret/model assets, digest pins, private provisioning, no values in app access logs; image digests | Windows effective ACL uncertain (VC-03). Three-pattern scan is narrow; ignored files/history not examined. Voice extras, OS/image CVEs and exact model licensing not rescanned. |
| Audio/events→privacy/retention | Audio/transcripts are not persisted as app event content; events use numeric stage/outcome data, default seven-day cleanup; session expiry cascades | In-memory text/response histories, provider processing and backup/WAL lifetime need inventory/limits. No claim that deletion immediately erases backup copies. |

### Availability and operational safeguards to add

Anonymous sessions are an intended storefront feature. Once exposed publicly, the same visitor can request costly speech/model work: a valid session is not an economic abuse control. Per-stage queue admission, tenant quota, end-to-end deadlines, circuit breakers and request/body/rate caps are engineering requirements, not optional cloud billing protection. Keep cancel/status/reconciliation available when inference is saturated. A reverse proxy may collapse all shoppers to one client IP, making the present limiter both unfair and insufficient without explicit trusted-proxy handling.

HMAC credentials are stateless. Cookie logout clears the browser copy; it does not revoke an already copied capability. Define key rotation, overlapping verification keys, token/key version and emergency revocation before public merchant operation. Separate migration/admin privileges from normal runtime DB privileges. Demonstrate backup restoration on a separate destination; do not infer it from “backup exists”.

No confirmed critical or cross-tenant exploit was established. This does not close the resource, platform, integration or deployment-dependent risks. A public launch should receive a fresh independent security review after S27 changes.

## 7. Pipeline performance and replacements

### Historical measurements consolidated from both handoffs

All timings below are **historical observations** on the earlier M1/16GiB development profile. They were not rerun on this Windows host, and these different workloads cannot be assembled into a fabricated end-to-end speedup.

| Component / experiment | Recorded individual cost | Interpretation / action |
|---|---|---|
| S7 combined interpretation/validation/search/commit | **59.1698s**, not individually separable | Never allocate this time retrospectively to named components. Historical model eviction/contention is a hypothesis. |
| November 2 first 4B holdout request | Client **32.0628s**; runtime load **2.81159s**, prompt **8.541275s**, generation **20.620773s**, runtime total **31.99555s** | Direct evidence that inference/prompt/token generation dominated that request. Nested/total counters overlap. |
| Same older 12-case bank | Mean **18.9535s**, median **18.7214s**, 11/12 expectations; H05 safely rejected | Small authored text bank, not general accuracy or speech latency. |
| S17 4B, frozen 32-case bank | Mean **6.066s**, p50 **6.549s**, first after explicit eviction **13.446s**; **26/32**, slot recall **0.7674**, quantity **2/4** | Largest later measured online stage; several valid requests still rejected. Keep reference until a challenger passes quality gate. |
| S17 0.6B, same 32-case bank | Mean **0.979s**, p50 **0.929s**, first **2.878s**; **21/32**, slot recall **0.2326**, quantity **1/4** | Faster on this profile, materially worse extraction. Not acceptable as an automatic action-capable replacement merely for a smooth video. |
| HTTP ASR, November 2 | **0.64149s** synthetic-input CPU Whisper | Actual model stage, not microphone capture/endpoint/acoustic latency. |
| S19 diagnostic HTTP ASR | **0.50193s** | One diagnostic pass after a strict identity smoke failed. Preserve both outcomes; no stable recognition claim. |
| HTTP confirmation TTS | **1.24883s** earlier / **1.26128s** diagnostic | Actual Piper whole-response synthesis. Web path adds complete WAV/blob delivery before playback. High priority after NLU. |
| SQL search-only load: 2000 variants, 128 searches, 8 workers | Earlier mean **0.18895s**, exploratory p95 **0.22057s**; later mean **0.1870s**, exploratory p95 **0.2339s**, no failures | Secondary measured cost; not voice capacity or representative production catalogue. P99 not estimated. |
| Real 298-record hybrid query | **0.0393s**, compact derived embedding profile | One query under a different workload. Do not compare directly with concurrent SQL mean as a controlled improvement. |
| Embedding publication | Older **17.2177s**; later 298-record publication **2.9040s**, different profiles | Offline ingest cost, not each user-turn cost. Query encoder time is not separated in those summary measurements. |
| Sixteen concurrent local cart workflows / 8 workers | **1.5923s aggregate elapsed**, zero failures | Not individual cart latency and not 16 real merchant purchases/reservations. |
| Endpoint delay, capture, network RTT, first PCM vs acoustic onset, queue wait, full browser turn | **Not established** | Add instrumentation and physical acceptance. No trustworthy “whole pipeline <1.5s” measurement currently exists. |

Sources: [original model holdout](docs/evidence/NLU_HOLDOUT_20261102.json), [S17 4B](docs/evidence/20261103_S17_qwen4b/NLU.json), [S17 0.6B](docs/evidence/20261103_S17_qwen06b/NLU.json), [NLU methodology](docs/NLU_EVALUATION_20261103.md), [speech diagnostic](docs/evidence/20261103_S19_voice_diagnostic/VOICE_HTTP.json), [S20 load](docs/evidence/20261103_S20_load/LOAD.json), [real semantic observation](docs/evidence/DATA_SEMANTIC_20261102.json).

### Slowest individual components and credible alternatives

Priority order is based on recorded online costs: **intent generation/prompt → full TTS delivery → ASR → SQL/search on the measured small source**. Publication is a separate offline concern. Queue wait and network can reorder this on a new host; measure them.

| Stage | Low-cost/default improvement | Optional replacement and tradeoff | Promotion test |
|---|---|---|---|
| Intent | Keep pinned 4B warm; separate readiness/digest verification from hot request with explicit invalidation policy; tokenise/count input, shorten versioned prompt and bound vocabulary; deterministic producer only for narrow unambiguous controls/known forms through the same validator | First cloud challenger: Groq hosted schema-output model; all-local challenger: compact instruct model evaluated on real shopping slots. Grammar path cannot silently reinterpret arbitrary speech. | New frozen price/quantity/negation/ordinal/ambiguity bank; invalid/unsafe action proposals rejected; p50/p95 and failures on same machine/network. |
| TTS | Short receipt-grounded initial sentence; long details remain accessible text/optional continuation; cache only static nontransaction prompts by voice/version | Deepgram Aura-2 credit-backed streaming; local Piper chunk delivery; later local alternate voice/runtime only if benchmark justifies it | First meaningful audio vs full completion, prices/SKUs/negation comprehension, stop and stale-chunk rejection. Receipt sentence only after verified commit. |
| ASR | Preload Whisper, limit capture, improve resampling/endpoint; review transcript | Groq Whisper turbo for batch final or Deepgram streaming; local faster-whisper INT8 or sherpa-onnx streaming candidate | Real short utterances, accents, quiet/noise, price/SKU/negation critical errors, partial/final distinction, device latency. |
| Query embeddings | Keep small local MiniLM or lexical-only fallback; cache by query+generation if privacy policy allows and no stock/fact cache | In-process local ONNX/sentence encoder to avoid Ollama residency/API overhead; merchant embedding/search endpoint | Same embedding space for query and documents, generation migration, recall/judged relevance, warm/cold total query cost. No automatic different-space fallback. |
| SQL/cart | Exact targeted reads, server-side filters/pagination, measured bounded connection pool; keep transaction authority | Merchant-native catalogue/cart APIs, or database adapter mapping; SQLite state only if future embedded requirement justifies new transactional conformance | Oracle equivalence for exact minimum/no-match, stale source, concurrent updates/retries; EXPLAIN plans and resource observations at approved scale. |
| Publication | Reuse embeddings by content hash+generation; stage work outside locks, cancel stale jobs early | Incremental versioned ingestion/upstream change feed once full snapshot cost is demonstrated | Atomic revision visibility, deletion/tombstone handling, rollback and query/write isolation. |

Upstream benchmarks are candidate evidence, not VoiceCart predictions. [faster-whisper's own CPU table](https://github.com/SYSTRAN/faster-whisper#small-model-on-cpu) shows results vary by precision/beam/batching; its INT8 advantage on a long file does not establish lower latency for this short-utterance path. [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) supports local streaming/nonstreaming speech across platforms, but exact model/language terms and quality need separate evaluation. [Ollama's API](https://docs.ollama.com/api/generate) exposes duration/token counters and keep-alive; record these rather than inferring a bottleneck from a spinner.

### Researched cloud options for an affordable recording session

Terms checked from official pages on the review date; account eligibility, region, model availability, caps and remaining balance still need owner-console verification immediately before implementation/recording. No provider has been called or benchmarked here.

| Candidate | Verified public allowance/constraint | Fit and decision |
|---|---|---|
| **Groq intent + optional ASR** | The retrieved Free Plan table lists `openai/gpt-oss-20b` at 30 requests/min, 1000/day, 8000 tokens/min and 200000/day. Whisper turbo: 20 requests/min, 2000/day, 7200 audio seconds/hour and 28800/day. Exact organisation limits can differ. | **First demo candidate.** A strict-output model is preferable to assuming an older 8B model is still offered. Validate the actual schema subset/refusals/truncation. [Limits](https://console.groq.com/docs/rate-limits), [structured outputs](https://console.groq.com/docs/structured-outputs). |
| **Deepgram speech** | Pricing page advertises $200 starting credit, no card required, no expiration. Retrieved PAYG rates: Nova-3 monolingual $0.0077/min, Aura-2 $0.030/1000 input characters. Features/add-ons and actual account terms may change. | **Optional speech challenger.** Use only if measured local speech/whole-buffering prevents the intended demo. Keep local Whisper/Piper. Review processor/retention terms. [Pricing](https://deepgram.com/pricing). |
| **Cerebras intent** | Current official page says a $5, 30-day free trial requires a verified payment method; no automatically renewing permanent free tier. | **Secondary only.** Older “permanently free Cerebras” lists are stale. Need owner-approved payment-method setup and actual quota/model selection; not necessary for the first demo. [Official trial/limits](https://inference-docs.cerebras.ai/support/rate-limits). |
| **All-local reference** | No API credit usage; hardware, electricity, disk and provisioning still have costs. Exact local hashes/language tested historically, not installed here. | Mandatory tested fallback; optional local ASR/TTS/encoder optimisations are measured challengers. The slow model can be bypassed by supported text/structured search when an intent deadline expires. |

Groq strict JSON constrains syntax, not truth, shopping correctness or permission. Existing independent validation must run on every provider. The public structured-output page lists strict support for the selected GPT-OSS family; normalise the VoiceCart schema to supported constructs and explicitly test unsupported-schema errors. Do not silently downgrade validation on an API error.

#### Recording budget — explicit planning arithmetic, not provider usage evidence

Reserve **120 complete turn attempts** across development smoke/rehearsal/recording. At most one cloud intent attempt per turn; cap the provider payload at a verified **1000 input + 350 output tokens** including protocol/schema accounting. That is **162000 tokens**, below the retrieved 200000/day reference allowance, with 38000 headroom. The current full vocabulary/prompt may exceed this budget: **measure/count and reduce it first**, do not assume it fits. An evaluation bank or retries consumes the same allowance; allocate it within the 120 or use a separate day.

At **four attempts/minute**, 1350 tokens each is **5400 tokens/min**, below the reference 8000/min; request count alone is not the limiter. Pace the recorder, record remaining/reset headers, and stop before headroom is exhausted. Avoid background polling or repeated readiness calls that consume generation quota.

If each capture is 10 seconds, 120 ASR attempts use **1200 seconds / 20 minutes**, below the retrieved Whisper audio ceilings. Deepgram alternative, using 20 audio minutes plus at most 350 TTS characters per turn: `20×0.0077 + 42×0.030 = $1.414` at the listed base rates, before add-ons/taxes/provider billing details. Even a five-times reserve is ~$7.07; confirm the account actually has credit and applicable SKUs. This arithmetic is a budget envelope, not a guarantee of credit eligibility, latency or indefinite free operation.

Implement an application hard stop at the declared cloud budget, no automatic paid upgrade/top-up, an early circuit-breaker threshold and remaining-credit preflight. Provider-account spend caps and project-scoped keys complement application counters. Rehearsal metadata should record model/profile, quota, UTC time and success/failure without publishing API keys or private transcripts.

### Measurement contract and fallback policy

Record: capture start/end and actual speech end; endpoint; ASR queue/start/final; review start/submit; intent queue/start/validated final; query embedding/search; mutation commit/receipt verification; TTS queue/first PCM/final; browser playback request; independently measured meaningful acoustic onset. Use monotonic clocks per process and durations; do not subtract unsynchronised client/server clock timestamps.

Report two separate user latencies: **speech-end→reviewable transcript**, and **review-submit→meaningful response**. Also report the full speech-end→meaningful response including manual review dwell when that is the workflow. Never exclude review time from an end-to-end label. A “Processing…” cue may improve usability but does not meet the 1.5s meaningful-result target. PCM availability, HTTP completion and PortAudio drain are not acoustic onset.

Proposed experiment budgets, not achieved service levels: ASR stage 0.5s, intent 0.5s, search/policy 0.15s, meaningful TTS start 0.2s, transport/endpoint overhead 0.15s. These add to an aspirational 1.5s automatic path and exclude human review; feasibility requires measurement. For a reliable recorded demo, accept a transparent measured ~2–3s response if necessary while retaining the original target as unmet. Do not remove review/confirmation safeguards to manipulate the metric.

Run paired cold/model-evicted and warm profiles on the actual recording machine. Start with at least 30 warm and 10 cold observations for engineering comparison, label empirical tails exploratory, retain every timeout/cancel/failure, and increase samples for any advertised p95/SLA. Fixed bank/hash, model/version, prompt, generation, network, residency, CPU/RSS and cache state accompany every comparison. Promote a provider only after both quality and latency gates pass.

Fallback rules:

- `core-local` makes **zero cloud requests**, even on local failure.
- `demo-hybrid` may use configured cloud intent/speech with a bounded total deadline, then at most one local inference fallback if allowed and useful. Show the selected/fallback capability; do not promise the local 4B completes in the cloud deadline.
- Local timeout can offer structured/text controls and explicit retry rather than freezing the UI for another long generation.
- ASR partials never authorise actions. Interrupted cloud/local completions are discarded by turn/attempt identity; still validate final transcript/intent.
- Embedding service failure falls back to lexical search or a separately built compatible generation, **never** another model in the old vector index.
- **No cart-authority failover after an uncertain write.** Reconcile with the original provider/operation. Never add locally because an upstream merchant add timed out.
- Cancel TTS/input immediately in the UI, fence server delivery, and distinguish committed commerce from cancelled presentation.

## 8. Customisable target architecture

### Composition and package boundaries

Retain a modular monolith first. Add a central composition function used by CLI and HTTP; it builds explicit stage providers and policy from validated configuration. `ShoppingApplication` receives interfaces, not Settings/environment or provider constructors. Keep transport routes thin and domain/transaction modules provider-independent. No change should require a merchant to expose a database credential in browser JavaScript.

Proposed boundaries (names are an implementation design, not existing files):

```text
voicecart/domain.py, catalogue.py, ranking.py  # retained domain/claim invariants
voicecart/contracts/                         # versioned provider DTOs/protocols
voicecart/composition.py                     # one trusted construction point
voicecart/providers/local/                   # current Ollama/Whisper/Piper adapters
voicecart/providers/cloud/                   # opt-in Groq/Deepgram transports
voicecart/providers/merchant/                # trusted callback / merchant BFF adapter
voicecart/policy.py                          # deadlines, fallback, capability checks
voicecart/application.py                     # deterministic orchestration
voicecart/database.py, cart.py, sessions.py   # reference PostgreSQL authority
sdk/                                        # server SDK; optional browser UI client separately
```

Move concrete adapters only as needed; do not split every small function into a file. Existing public imports should keep compatibility shims for the migration. Version wire contracts independently of internal paths.

```mermaid
flowchart TD
  UI[Merchant UI / optional VoiceCart widget / native client] --> BFF[Merchant BFF / VoiceCart API]
  BFF --> Orchestrator[Turn orchestration and policy]
  STT[STT provider or supplied transcript] --> Orchestrator
  Intent[Intent provider or supplied extraction] --> Validate[Schema + independent evidence validation]
  Orchestrator --> Intent
  Validate --> Query[Typed constraints / query]
  Query --> Catalogue[Catalogue / search provider]
  Embedding[Optional embedding provider] --> Catalogue
  Catalogue --> Qualify[Evidence, eligibility and claim scope]
  Qualify --> Present[Accessible results and selection]
  Present --> Cart[Explicit cart provider / authority]
  Cart --> Receipt[Original-ID durable outcome reconciliation]
  Receipt --> Response[Verified response text]
  Response --> TTS[Optional TTS provider]
  Orchestrator --> State[Session / request / presentation store]
```

### Required contracts

| Port | Minimum contract / invariants | Existing seam to adapt |
|---|---|---|
| `SpeechToText` | `transcribe(audio, context) → final/partial/no-speech/error envelope`; declared PCM/codec/rate/language/length, turn/attempt ID, cancellation/deadline, model/version and retention facts. Only final eligible for review. | SpeechRecognizerProtocol and WhisperRecognizer; reconcile current optional cancellation argument |
| `IntentExtractor` | `extract(text, bounded_vocabulary, context) → raw schema/evidence envelope`; explicit completion/refusal/truncation/version. Shared validator produces trusted `Intent`. External parsed intents do not skip validation. | Interpreter/OllamaInterpreter; split generation from validation |
| `TextToSpeech` | `synthesize(verified_text, context) → format-declared bounded chunks`; cancellation, first chunk/final/error, provider identity; never fabricate transaction text | SpeechSynthesizerProtocol, PiperSynthesizer, ResponseSpeaker |
| `EmbeddingProvider` | Bounded batched finite vectors; immutable generation fingerprint includes model/revision/dimensions/normalisation/prefixes/serializer; health/deadline | EncoderSpec/OllamaEncoder |
| `CatalogueProvider` | Search/lookup/offer refresh; canonical product/variant IDs, Money/unknowns, revision, source/freshness and declared coverage; authoritative complete filtered minimum only if supported. Discovery response includes evaluated scope/continuation. | Catalogue protocol, PostgresCatalogue, CatalogueBrowser, merchant search/lookup |
| `CartProvider` | Add/set quantity/read/status keyed by tenant/customer/session and original operation; fingerprint conflict rejection, verified receipt, rejected vs unknown. Provider is the explicit system of record. | MerchantAdapter add/quantity/operation and local cart services |
| `StateStore` | Durable session/active turn/accepted request/list acknowledgement/response identity/pending outcome; atomic transitions with expiry and tenant ownership | SessionStore and application memory dictionaries; PostgreSQL remains default |
| `TelemetrySink` | Bounded numeric stage, provider/version, attempt/outcome, queue and duration records; failure cannot change commerce outcome; no raw audio/transcript/credentials | telemetry/events |

Common `RequestContext`: server-established tenant/customer/session, turn/request/attempt IDs, monotonic remaining deadline, cancellation handle and trace ID. Inputs cannot choose a different tenant, credential or arbitrary network destination. DTO normalisation validates strings, integer money and quantities, metadata arrays and bounds. Document provider conformance and supported capability versions.

Catalogue and cart ports are independent. A merchant can supply catalogue reads while keeping a VoiceCart local demo cart, but the UI must label that cart local. A real merchant cart must use that merchant's stock/price/cart authority and external receipt. An embedding provider is optional when the merchant search system already embeds; avoid paying for a second embedding that adds no value.

### Configuration and capability discovery

Proposed profiles:

| Profile | Defaults | Intent |
|---|---|---|
| `core-local` | PostgreSQL/pgvector, Ollama 4B and small encoder, Whisper/Piper when configured; text and lexical degrade explicitly | No-change local fallback architecture; no automatic cloud traffic |
| `demo-hybrid` | Local catalogue/cart/embeddings; selected cloud intent; local speech first, optional cloud speech; local/text fallback | Low-cost recording and controlled evaluation |
| `merchant-custom` | Independently supplied stage instances or operator-allowlisted endpoints | Reuse merchant assets without replacing safety/orchestration |

Configuration schema: profile/version; one provider ID and capability settings per stage; secret-file references; fixed endpoint allowlist; stage/turn deadlines; concurrency limits; cloud budget; language/currency; retention policy; permitted fallback list; catalogue/cart authority mode. Provide a validated Python builder for in-process merchants and a declarative server config for deployment. No arbitrary code/module path, URL or secret selection supplied by shoppers.

Expose a safe capabilities/readiness endpoint: speech input/output configured, supported languages/currencies, catalogue mode/authority/freshness, cart write mode, model readiness, fallback availability, provider-policy version. Do not expose DSNs, file paths, tokens or sensitive account balances publicly. Browser copy/controls must follow capabilities instead of always promising “locally”. Admin gets detailed redacted diagnostics.

### Customisation matrix and retained value

| Merchant choice | VoiceCart still adds | Acceptance case |
|---|---|---|
| Own STT only | Transcript review, intent/constraint validation, safe search/cart, TTS and recovery | Supplied final transcript vs partial/no-speech; prices and negation preserved |
| Own TTS only | Verified response construction and accessible equivalent, turn-fenced playback control | Custom streaming format, stop/error and late chunk tests |
| Own LLM/intent only | Schema/evidence validation and commerce-policy boundary | Malformed/refused/unsupported fields, negated add and altered budget rejected |
| Own catalogue database/API only | Canonical constraints, provenance/freshness, selection and operation coordination | Adapter mapping, stale/unknown facts, pagination and complete-vs-partial scope |
| Own embeddings only | Generation-safe indexing/query and filtered claim rules | Same-dimensional incompatible generation rejected; reindex migration |
| Own search including embeddings | Query normalisation, coverage labels, offer revalidation and interaction state | No duplicate encoder call; merchant shortlist cannot claim global minimum |
| Own catalogue and cart | Cross-input orchestration, consistent accessible UI, explicit request→receipt recovery | Upstream authoritative offer change, timeout/replay/reconciliation |
| Every model and data service | Optional UI plus validation/policy/session/request/outcome orchestration and observability | Headless integration exercising supplied final transcript, supplied extraction, external search/cart, custom TTS |
| No model desired / text only | Structured search, exact constraints, results/cart and recovery | No inference startup dependency; clear unsupported natural-language capability |

If a merchant already has all of these orchestration and policy features, VoiceCart's marginal value may be small. Do not claim universal superiority. Demonstrate reduced integration work and correctness/accessible recovery on specific merchant workflows.

### Website integration patterns

1. **Preferred: merchant BFF + headless API/optional widget.** Browser calls its own origin, BFF authenticates shopper and maps identity, server SDK holds scoped integration credentials. Merchant chooses its own UI or mounts a namespaced optional component. Stable request/operation IDs survive browser reload and BFF retries.
2. **Self-hosted complete app:** use local defaults and explicit profiles with a supported maintained deployment. Independent model replacement is config/builder driven.
3. **Dedicated managed tenant:** operator-controlled provider registry/secrets and separate DB remain first topology. No “unlimited tenant” claim from the current 1–16 registry limit.
4. **Optional iframe/widget distribution later:** explicitly allow only the merchant's frame ancestors/Origins; current CSP `frame-ancestors 'none'` intentionally prevents framing. Avoid reliance on third-party cookies. Prefer short-lived audience-scoped tokens or same-origin proxy, never put the admin SDK/key in the frame. Document CSP/microphone permission/user gesture constraints.

Do not build Shopify, WooCommerce and Magento adapters all at once. S26 targets one authorised sandbox or merchant-provided reference service with real authentication and current source. Contract fixtures can prove extension mechanics but must be labelled fixtures; lack of sandbox access leaves external acceptance open.

### Scale plan and quantitative validation

Keep data authority in PostgreSQL by default. First remove unnecessary O(N) hydration for exact IDs, cart lines and page requests; then profile. Use SQL predicates/indexes for active, currency, price, category and exact identifiers. Preserve the three-valued handling of unknowns and complete-source proof when moving `qualify` predicates to SQL; use differential tests against the Python oracle.

For discovery, SQL FTS and bounded candidate retrieval are reasonable. Approximate vector retrieval is allowed only as an explicit discovery mode with judged recall and a matching scope label. It must not replace exhaustive structured minimum/no-match proof. [pgvector documents exact versus approximate search and filtering](https://github.com/pgvector/pgvector); index choice alone does not establish the required result semantics.

Proposed S27 test matrix, on an authorised disposable service: 300/2000/10000/50000 variants, 1/4/8 concurrent active turns, exact/structured/browse/hybrid/cart and mixed voice workloads. These are test sizes, **not supported-scale promises**. Record memory, connections, query plans, publication latency, queue delay, timeouts, error rate and result equivalence; stop at a declared resource ceiling. Full parser maximum 250000 variants is not a serving target.

Add a bounded connection pool only after measuring connection cost; reserve connections for receipt/status/cancel and avoid deadlocks when fresh receipt verification needs a connection. Separate CPU model capacity from HTTP request concurrency. Streaming/async HTTP may improve waiting efficiency, but does not create more inference compute. Upgrade the stdlib server behind a maintained ASGI deployment when stream/deadline/operation needs justify it, retaining existing wire compatibility and handlers' security behaviour.

## 9. Frontend and public readiness

### Frontend Craft review and design brief

Observed UI has coherent blue/neutral tokens, semantic labels/dialogs, visible focus, 44px main controls, text fallback and responsive grid. The fixture renders are available as [desktop](docs/audit/2026-11-12/desktop.png), [tablet](docs/audit/2026-11-12/tablet.png), [mobile](docs/audit/2026-11-12/mobile.png), [assistant](docs/audit/2026-11-12/assistant.png) and [admin login](docs/audit/2026-11-12/admin-login.png). They contain labelled audit data, not a real catalogue demonstration.

For the demo, keep the established visual language and make the shopping task the focal point:

- **Audience/task:** shopper searches by speech or text, checks clear variants/prices, chooses explicitly, sees verified result and recovers from failure. Interviewer can understand the sequence without reading debug internals.
- **Hierarchy:** compact header/intro; primary voice/text composer and current response/results visible together at a normal recording viewport. The present large hero pushes the first card below the initial 1000px desktop viewport. Reduce that for an explicit demo layout rather than adding decorative panels.
- **Typography/colour:** keep system/Inter fallback with a restrained type scale; readable product names, clear price/currency, neutral source labels, blue actions and distinct warning/error roles. Validate contrast on actual final states.
- **Layout:** responsive two-area composer/results on wide screens, one column on mobile, stable cart summary. Keep filter controls available with progressive disclosure if needed; no inaccessible custom dropdown requirement.
- **Components:** small reusable state/render functions for composer, transcript review, result list, cart, pending receipt and provider readiness. Unminify/format touched hand-written JS for maintainability without a framework migration.
- **Motion:** only state-linked recording/processing/speaking feedback from actual state; reduced motion supported. Do not animate fake waveform, quota, stock or speed.
- **Capabilities:** show concise local/cloud/fallback label in optional technical demo view and accurate microphone processing notice. Runtime/debug counters belong in a developer panel, not the default purchase flow.

Required state transitions: connecting/unconfigured/ready, permission pending/denied, capturing/endpoint/transcribing, review/discard, interpretation/search, empty/clarification/unsupported/stale-source, displaying/list acknowledged, mutation pending/unknown/committed/rejected, speaking/interrupted/error and expired/recoverable session. New-turn transitions clear stale acknowledgement; pending operations retain their identity. All critical states have text and appropriate live-region/focus handling.

Browser audit covered selected fixture states only. Existing eight tests cover actual backend flows historically with scripted media faults; neither set establishes physical audio, screen-reader compatibility or WCAG conformance. Add Playwright regressions for VC-01/02/05/06 and manual keyboard/AT checks in section 11.

### Data inventory and tracker assessment

| Data | Source / purpose | Current recipients/storage/retention | Required decision/control |
|---|---|---|---|
| Microphone PCM | Explicit capture for speech recognition | Browser memory→configured local ASR HTTP; bounded capture, no app audio-file persistence | Correct copy for cloud profile, consent/notice and provider retention/region; stop tracks/context on every path |
| Transcript/query/response | Review, intent, search and accessible feedback | Browser memory, local model request, in-memory application/controller response/status; no raw event content | Limit in-memory histories; redact diagnostics; cloud processing choice. Do not retain private rehearsal recordings by default. |
| Customer session/turn/list | Authorisation, selection and duplicate-final fencing | Signed HttpOnly cookie; PG session default one hour, lists usable five minutes; session cascade cleanup | Explicit end/delete/reset UX and policy; expired lists may remain stored until session cleanup. Backup/WAL lifetime is separate. |
| Pending operation | Reload recovery | Tab-scoped sessionStorage plus PG commands/receipts; IDs, product/quantity/price, no admin credential | Keep original ID, define expiry/recovery, avoid clearing an unresolved known write invisibly |
| Cart/receipts | Verified local mutation and recovery | Tenant PG; receipt immutable against update, removed through session cascade | Merchant authority and retention mapping for external provider; deletion/dispute obligations validated by owner |
| Catalogue/raw provenance | Product facts and source traceability | Tenant DB, imported metadata/raw source; admin export | Rights/minimisation, no accidental public raw payload; validated public DTO |
| Numeric events | Diagnostics/admin aggregates | Tenant PG; default seven days, configurable 1–30; cleanup every periodic server pass | Processor/log inventory for hosted proxies; actual retention monitoring and backup policy |
| Secrets | DB/admin/capability/model-provider access | Operator files/env, not frontend | Effective ACLs, least privilege, rotation and provider scopes |
| External images | User opt-in product imagery | Browser request to permitted image host; no referrer, recipient still sees network metadata | Rights/remote request disclosure and merchant image-host configuration |

Observed browser storage: essential role/session cookies and sessionStorage recovery data. No third-party analytics, ads/pixels or nonessential tracker integration was found in the reviewed shipped frontend. External product images are opt-in. No evidence currently justifies installing a generic consent banner. Reassess if analytics/embeds/vendors change; the host merchant's trackers are outside this repository audit.

### POLICY_FACT_SHEET — confirmed facts and owner decisions

Confirmed: local prototype, no checkout/payment/reservation, no product seeding, separate tenant DBs, local inference default, optional external images, numeric events and session-based local carts. **Unknown:** operating legal entity/contact, public host/region, target markets/users, controller/processor roles, support contact, real merchant contracts, cloud processor terms, backup retention, data-rights workflow and intended project/model/data redistribution. Do not invent these in legal pages.

| Jurisdiction/context | Classification | Evidence and action |
|---|---|---|
| India | **Potentially applicable; owner/counsel confirmation required** if processing/supplying services within relevant scope | Investigated final Act commencement, Rules and corrigendum from official sources. Do not infer scope solely from developer location. Confirm operator, processing and targeted users before adopting legal claims. |
| EU/EEA | **Potentially applicable; counsel confirmation required** for establishment, offering goods/services to people in the Union or relevant monitoring | [GDPR Article 3](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32016R0679). Provider/BFF roles, lawful basis, transfers and host cookie rules need facts. |
| UK/US/other markets | **Owner input required; no present market evidence** | Investigate local privacy, consumer, accessibility and child-specific law only if audience/operator facts trigger it; do not declare not applicable without those facts. |
| Children/regulated sectors | **Not an intended evidenced use; applicability unresolved for a merchant deployment** | No child-oriented/health/finance flow is implemented. Confirm merchant audience; do not collect age/sensitive data just to complete a checklist. |

As of this review date, India's framework has **phased commencement**: the [Act notification G.S.R.843(E)](https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf) separates immediate, one-year and eighteen-month groups. The [final Rules, rule 1](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf) similarly phases rules; the [December corrigendum G.S.R.892(E)](https://www.meity.gov.in/static/uploads/2025/12/3c7ebbae0e5456f493f486e6845df86b.pdf) corrects wording. Derived calendar checkpoints are 13 November 2025, 13 November 2026 and 13 May 2027; the one-year checkpoint is immediately after this review date. Confirm any later notifications and exact provision/processing applicability before public launch. This is a research/engineering matrix, not legal clearance.

No publishable privacy/terms draft was created because entity/vendor/processing facts are incomplete. S28 must map actual controls to any promises about access/deletion/retention, cloud disclosure and support. A cookie path alone is not a tenant-isolation or privacy guarantee.

### SEO, commercial scope and operations

- Demo/admin/transactional surfaces need intentional indexing policy, ordinarily `noindex` for private demo/admin routes. Authentication protects data; robots/noindex do not. The current HTML has a title and viewport but no complete canonical/meta/social/indexing strategy. This is a launch decision, not a P0 voice defect.
- If a marketing page is later public, provide unique title/description, canonical URL, crawlable useful content, accurate product claims and sitemap of actual canonical pages. Do not build schema/pricing/customer endorsements from invented data. [Google's noindex guidance](https://developers.google.com/search/docs/crawling-indexing/block-indexing) distinguishes indexing controls from access controls.
- The merchant owns shipping/refund/payment terms when checkout remains external; VoiceCart should not add irrelevant store policies or imply it sells physical goods. Define support/security contact, integration scope and accessibility contact before public launch.
- Deployment gate: maintained HTTP/TLS proxy and certificate renewal, CSP/security headers, private database, credential rotation, restore drill, health/readiness separation, monitoring without content leakage, bounded cleanup, crash/restart behaviour and rollback runbook. Email DNS requirements apply only if the product sends mail; none was observed here.
- Project LICENSE remains owner-undecided. Piper runtime GPL obligations and each voice/model's terms are separate; public-download availability is not redistribution permission. Historical Amazon metadata has unresolved dataset-wide redistribution rights. Use approved real merchant catalogue or an explicitly labelled sandbox/test catalogue for commerce demonstrations.

## 10. Sprint implementation plan (S22–S28)

This is a **future plan** continuing S21. S22–S25 form the demo/interview delivery track. S26–S28 complete merchant integration, scale and public readiness. The protocol work in S23 is required before the hybrid demo so cloud code does not become a disposable bypass. One sprint can be split into reviewable batches; estimates below are engineering effort ranges, not deadlines or promises about credentials/hardware access.

Common definition of ready: source location/contract, stable finding/story ID, dependencies, owned test fixture, failure/recovery expectation, required credentials/rights/environment known. Common definition of done: implemented behaviour demonstrated, appropriate unit/integration/browser tests, lint/types/security/diff checks, evidence with limitations, documentation and rollback. No commit/push/deploy/account billing action without authorisation. No task is closed merely by creating its interface or document.

### S22 — restore trustworthy recovery and a reproducible baseline (3–5 engineering days)

**Goal:** no new mutation replaces an unresolved one; Windows/demo environment is truthfully reproducible. **Dependencies:** this baseline; supported isolated SQL environment for integration completion.

| Story | Implementation boundary / acceptance |
|---|---|
| S22.1 / VC-01 | Refactor pending state in `web/app.js`; only identical retry/status allowed while unresolved. Disable all new mutation paths; keep reads/cancel honest. Preserve across reload. Lost response then repeated clicks cannot increment twice. |
| S22.2 / VC-02 | Extend sessions/request persistence with a **new checksummed migration**, not edits to applied migrations. Add request→operation/outcome lookup to application/web/API and browser request persistence. Same ID/different payload conflicts; restart and dropped response return same receipt without redispatch. |
| S22.3 / VC-04 | Verify adjustment fingerprint in all uncertainty/postcommit return paths. Keep public receipt compatibility; extend internal record only as needed. Real SQL injected connection fault confirms altered payload is rejected. |
| S22.4 / VC-05/06 | Validate public metadata schema and clear list/summary/ack state on transitions. Test image opt-in and no-list errors/unknown outcomes. |
| S22.5 / VC-03/09/15 | Choose Docker/WSL2 or genuinely supported native Windows path, provision scoped secrets safely, preserve fixture ownership. Add structured test outcome accounting and portable evidence identity/indexing. Patch/pin build bootstrap in dedicated tooling environment based on advisory review. |
| S22.6 / VC-18 | Repair independent quantity-omission detection for supported action grammar; unsupported/zero/negative/ambiguous quantities clarify rather than defaulting to one. Raw extraction and application regressions prove no mutation for the reproduced omissions. |

**Checks:** targeted cart/extended transaction/application/HTTP/metadata/browser regressions, then all isolated source/wheel tests, SDK/TS, Ruff/mypy/Bandit/advisory subset and diff. Compare source/asset tree to the baseline; no model quality retuning in this sprint. Keep skips visible and do not turn platform failures into skips if that platform is declared supported.

**Evidence/doc deliverable:** new S22 run record, request/operation state diagram, API recovery additions, supported Windows setup and corrected accounting. **Rollback:** retain old API compatibility during rollout; disable new assistant writes if request-persistence migration is unavailable. Back up and restore a separate DB before any owner schema switch; never downgrade by deleting durable receipts. **Exit:** all P0 findings closed by real integration evidence; environment gap explicitly open if service access still absent.

### S23 — composable local core and conformance contracts (4–6 days)

**Goal:** replace any single stage without rewriting application/routes. **Dependencies:** S22 outcomes/identity stable.

| Story | Implementation boundary / acceptance |
|---|---|
| S23.1 / VC-10 | Create typed context/DTO/capability contracts and `composition.py`; split extractor output from independent validation; wrap existing local STT/TTS/encoder/catalogue/cart/state implementations. CLI and HTTP use the same composition root. |
| S23.2 / VC-10/17 | Independent CatalogueProvider, CartProvider and EmbeddingProvider; custom search can bypass VoiceCart encoder. Keep product/variant/coverage/freshness/claim semantics. Validate supplied extraction/transcript at trust boundary. |
| S23.3 / VC-12 | Durable repeat/request/presentation identity from S22; remove correctness dependence on `_last` for request recovery. Explicit single-process restriction until distributed cancellation tests pass. |
| S23.4 | Implement validated `core-local` profile and safe capability/readiness endpoint; zero cloud egress in default/offline mode, no implicit model downloads. Keep legacy env settings and imports compatible. |

**Tests:** same local end-to-end behaviour before/after; parameterised provider conformance for success/refusal/malformed/timeout/cancel; every row of customisation matrix via labelled test adapters. Assert no stock/price/model confidence bypass; no embedding call when merchant search owns it; local missing models retain supported text/structured use. Test at least all-local, STT-only custom, TTS-only custom, intent-only custom, catalogue-only custom, embeddings-only custom, catalogue+cart custom and all supplied. These fixture passes prove contracts, not external service acceptance.

**Deliverable:** versioned integration contracts, examples with secrets external, capability matrix and architecture update. **Rollback:** select local adapters via old-compatible profile; retain wire schema. **Exit:** local regressions pass and custom combinations add real orchestration value without mandatory duplicate catalogue/model services.

### S24 — cloud demo profile, bounded fallback and measured latency (4–6 days)

**Goal:** a credible affordable low-latency challenger with tested local fallback. **Dependencies:** S23 contracts; owner-created eligible provider key/credit, permitted processing and real local fallback assets. If keys are unavailable, finish adapter tests and keep provider acceptance open; do not fabricate API results.

| Story | Implementation boundary / acceptance |
|---|---|
| S24.1 / VC-10/14 | Implement first Groq intent adapter with schema normalisation, strict completion/refusal/truncation handling, bounded payload and shared validator. Evaluate against reference on separate development and newly frozen holdout sets. |
| S24.2 / VC-08/13 | Add end-to-end deadline context, stage semaphores/queue limit, retry-once-or-none policy, circuit breaker, quota accounting and explicit offline/cloud policy. Stop/status/reconciliation retain capacity. Failover never changes cart authority or embedding space. |
| S24.3 / VC-08/14 | Instrument queue/capture/review/intent/search/receipt/TTS/playback events, provider/version/generation and failure denominators. Shorten verified spoken result/receipt without removing information needed for selection. |
| S24.4 | Measure local speech first; add **one** cloud speech challenger only if it improves the actual bottleneck. Keep local Whisper/Piper, one warm-up path and readiness. Implement budget envelope and no-paid-overrun stop. |

**Quality gate:** no unsafe mutation in the conformance bank; no silently dropped critical slots among accepted cases; quantity/price/negation/ordinal results meet predeclared expectations. Report rejection and service failures separately. Do not tune on the frozen holdout. A cloud model must demonstrate meaningful quality over the small local challenger, not simply return JSON.

**Latency gate:** paired profile, budget/headroom proof from actual tokens and quota headers, retained cold/warm/failure observations; no <1.5s claim without calibrated acoustic results. Exercise 429, exhausted credit, DNS/transport errors, schema refusal, timeout, local model absent, cloud late completion and offline zero-egress mode.

**Deliverable:** repeatable provider benchmark/evaluation report, exact selected profile, budget sheet and fallback decision record. **Rollback:** explicit `core-local` or supported structured controls; disable provider keys. **Exit:** choose measured winner on quality+latency; unresolved physical target remains labelled.

### S25 — polished demo UI, accessible recovery and interview pack (3–5 days)

**Goal:** deliver the first recordable demonstration and explanation. **Dependencies:** S22–S24 functional, approved catalogue/rights and actual recording devices. This is the **demo milestone**; public hosting is not required.

| Story | Implementation boundary / acceptance |
|---|---|
| S25.1 / VC-06/07/08/16 | Apply the design brief to existing HTML/CSS/JS. Compact demo composition, actual recording/processing/playback state, request/outcome recovery and no stale controls; capability-aware local/cloud disclosures. All blob/media/stream terminal paths clean up. |
| S25.2 | Device/browser keyboard, transcript correction/discard, list selection, pending/retry and speech-disabled equivalents. Preserve labels, focus and reduced motion. If streaming is required by S24, add bounded turn-fenced browser playback with fallback; do not add it solely as ornament. |
| S25.3 | Prepare a rights-approved reproducible catalogue path. Historical discovery remains nonactionable. Commerce demonstration uses authorised current merchant/sandbox data with explicit scope. No fabricated live offers or hidden automation. |
| S25.4 | Finalise three-minute technical demo storyboard, operational checklist, project narrative/decision table and interview Q&A; update README capabilities/evidence. Record only after manual gates pass. |

**Checks:** Playwright Chromium plus supported browser smoke, axe checked states, 320/768/1440 layouts and keyboard; real microphone/speaker and playback interruption; watch the actual rehearsal recording for readable text, audible prices and accurate captions/provider labels. Run relevant core regressions after UI contract changes.

**Deliverable:** demo-ready build/profile, measured rehearsal evidence, storyboard and interview notes; actual video creation/export only in the implementation scope authorised later. **Rollback:** keep ordinary customer layout/text fallback, disable optional demo display or streaming. **Exit:** one clean truthful recording path plus demonstrated fallback, original-ID recovery and honest limitations. Do not wait for S28 to make a supervised local demo.

### S26 — real merchant integration and data independence (5–8 days)

**Goal:** prove the extension story beyond in-repo local adapters. **Dependencies:** S23 contracts; a merchant-authorised sandbox/API/current catalogue and rights. The specific merchant/platform remains an owner decision; no platform is invented as connected.

| Story | Implementation boundary / acceptance |
|---|---|
| S26.1 / VC-10/17 | Implement one real CatalogueProvider and explicit customer/session mapping in a merchant BFF. Merchant can keep own DB and search; do not force an export/reimport when live API mapping suffices. |
| S26.2 / VC-10/17 | Implement authoritative merchant CartProvider and status/reconciliation. Persist provider identity+operation ID. Handle changed offers, validation failures, rate limits and uncertain outcomes; never mirror a timed-out upstream write into local cart. |
| S26.3 / VC-17 | Version SDK DTOs, errors and capability discovery; separate integration scopes from catalogue-admin scopes; document BFF and optional component embed contract. No admin credentials in browser assets. |
| S26.4 / VC-11 | Targeted read/query methods for lookup/cart/page and SQL hard predicates with oracle equivalence; performance profile of custom provider vs local default. Defer full incremental feed unless measurement warrants it. |

**Tests:** cross-tenant/customer denial, true sandbox search→fresh offer→add→lost response→status→same-ID replay, changed payload conflict, webhook signature/replay/out-of-order handling **if that adapter uses webhooks**, rate-limit/offline and schema evolution. Merchant cannot claim a complete minimum if API only supplies top-k. Demonstrate all-supplied/headless mode against conformance cases.

**Deliverable:** adapter setup/rights/authority contract and actual sandbox evidence, typed SDK examples and compatibility matrix. **Rollback:** disable the connector and retain reconciliation access to existing operations; do not change their authority. **Exit:** one real merchant integration accepted, or external acceptance explicitly blocked while local/conformance functionality remains useful. No claim of Shopify/WooCommerce/Magento support without its actual implementation/evidence.

### S27 — measured scale, maintained deployment and security gate (5–8 days)

**Goal:** safe bounded service operation, not an invented enterprise SLA. **Dependencies:** S22–S26 contracts; owner-approved disposable infrastructure/load budget; maintained PostgreSQL and supported container/runtime.

| Story | Implementation boundary / acceptance |
|---|---|
| S27.1 / VC-11 | Run proposed scale matrix with result oracle, EXPLAIN, memory/connection/latency records. Move exact/cart/page reads into bounded SQL; evaluate pooling; add incremental generation-safe ingestion only if full publish cost warrants it. ANN remains discovery-only. |
| S27.2 / VC-12/13 | Persist/fence multiworker response/cancel state; shared quota policy if replicas introduced. Test two processes with requests deliberately routed across them, restarts and committed-outcome recovery. No replica claim if affinity remains required. |
| S27.3 / VC-15 | Supported CI on Linux and chosen Windows path, locked/reproducible tooling, source+wheel/assets tests, optional model tests, runtime/voice/dependency/image scans. Build explicit local voice/cloud Compose profiles. Validate secrets/mounts, clean boot/health/restart/persistence and restore. |
| S27.4 / VC-13/17 | Maintained HTTP/TLS deployment, trusted-proxy/Origin/CSP behaviour, stage/load bounds, scoped DB/integration credentials, rotation/revocation and redacted monitoring. Review by fresh independent pass before public use. |

**Checks:** unit/integration/browser/SDK/build/static/security plus bounded mixed workload and recovery; server overload returns controlled error without losing operations, cancel/status remain responsive, no tenant starvation beyond declared policy. Update resource floor and capacity only from measured evidence. Reserve budgets and do not run this against production or consume provider credits without bounded authorisation.

**Deliverable:** deployment/rollback/restore/rotation runbooks, actual supported configuration, measured capacity envelope and remaining risks. **Rollback:** blue/green service rollback with compatible schema, database restore only through an approved incident plan; no `compose down -v` as routine recovery. **Exit:** supported operation accepted; untested GPU/OS remain unsupported.

### S28 — public readiness and final acceptance (2–4 engineering days plus owner/human review)

**Goal:** align public claims, user controls and real operation. **Dependencies:** S27 deployment and owner identity/markets/terms/rights; human accessibility/merchant acceptance.

| Story | Implementation boundary / acceptance |
|---|---|
| S28.1 / VC-16 | Complete policy fact sheet, processing/vendor/retention map and relevant jurisdiction review. Implement required session deletion/access/recovery controls and contact flow before promising them. Draft legal pages only from verified facts, obtain appropriate review. |
| S28.2 / VC-16 | Intentional demo/admin indexing policy; marketing canonical/metadata/sitemap only for real public pages. Verify final rendered metadata, HTTPS and status codes. No trackers/consent changes or publication without owner authorisation. |
| S28.3 | Perform section 11 manual matrix, supported browser/device/AT tests, merchant acceptance and demo claim review. Resolve high-impact failures or explicitly restrict supported use. |
| S28.4 | Consolidate actual sprint evidence into this handoff, update risks/known issues, exact provider versions/budgets/licences and final README. Preserve earlier failed/historical evidence. |

**Deliverable:** accepted local demo/interview pack and separately assessed public launch gate, owner decisions and unresolved risks. **Exit:** public-ready only relative to recorded scope; never security/compliance/WCAG certification. **Rollback:** unpublish/disable optional public surfaces through an authorised deployment operation, retain private demo and safe data recovery.

### Finding-to-sprint completion checklist

| Finding | Must be demonstrated before closure |
|---|---|
| 01/02/04/18 | Real SQL plus browser/BFF response-loss/restart tests, original fingerprint and quantity unchanged; omitted quantity extraction never dispatches an incorrect add |
| 03 | Effective platform permissions and selected clean service setup, ownership guards intact |
| 05/06/07 | Malformed optional metadata, state transitions and audio terminal paths tested in browser |
| 08/14 | Identical-case model/speech quality and actual first meaningful audio measurements |
| 09 | Structured fixture/method/subtest accounting tests and immutable historical records |
| 10/17 | Mixed-provider conformance, typed SDK, scoped BFF, one real authorised external path |
| 11/12/13 | Oracle-preserving bounded queries, measured mixed load, deadline/queue and cross-process failure tests |
| 15/16 | Clean supported install/deploy/restore, dependency scope, owner facts/rights and manual/public readiness evidence |

## 11. Manual acceptance after implementation

Use a private copy of [ACCEPTANCE_RESULTS.csv](docs/templates/ACCEPTANCE_RESULTS.csv), extended with IDs below, commit/profile/provider versions, device/browser, expected/actual, status, evidence path, timing sample and reviewer. Do not overwrite historical acceptance. All records below are **Not Run** in this audit unless the narrowly described fixture render is explicitly mentioned. Owner/device/provider availability is a dependency, not permission to invent a pass.

| ID / stage | Prerequisites and exact task | Pass evidence / failure criterion |
|---|---|---|
| MAN-01 / S22 | Clean supported Windows setup in separate workspace; initialise disposable PG/vector, secrets and empty app; start with documented commands | No seeded product, effective ACL/privacy and correct service health. Document every required install and unsupported native path. |
| MAN-02 / S22–25 | Authorised sandbox/local test cart; perform add, deliberately drop reply after known commit, reload then click another mutation/reconcile | Original identity retained, one effect, correct original receipt, no new operation until resolved. Wrong quantity/ambiguous success fails. |
| MAN-03 / S24 | Before rehearsal inspect actual provider console quota/credit/expiry/model and application hard cap; simulate 429/exhausted quota/offline | No paid overrun or automatic top-up, clear fallback and honest provider label; offline profile emits no cloud request. Keys absent from browser/recording. |
| MAN-04 / S24–25 | Real mic/speaker on recording computer; speak product/colour/size, decimal/strict/inclusive/total budget, multi-quantity, negation, SKU and ordinal; quiet and approved noise | Correct reviewed transcript/constraints; no partial or unintended write; every error/rejection retained. Repeat exact amounts aloud to check comprehension. |
| MAN-05 / S25 | Test deny/revoke mic permission, missing device, unplug/replug, background/resume, rapid start/stop, long silence, recording cap, browser tab close | No live capture after stop, no stale transcript/speech, text remains usable, media resources released. Unintended action is a failure. |
| MAN-06 / S24–25 | Calibrated loopback/external recording of speech end and meaningful response on same recording timeline; cold/warm and fallback turns | Report all samples, review dwell and failures; p50/empirical tail labelled correctly. Claim <1.5s only if that exact metric passes. Enqueue/synthesis timestamps alone fail this gate. |
| MAN-07 / S25 | Speak long result list; interrupt, repeat, acknowledge then “add second”; change catalogue/price/stock between selection and action | No unacknowledged/stale reference adds; repeat does not mutate; stop explains committed outcome; price change forces renewed confirmation. |
| MAN-08 / S25/28 | Keyboard only plus Windows NVDA, mobile TalkBack and Safari/VoiceOver on supported targets; search/review/dialog/cart/pending/recovery | Logical focus/status/live region, reachable controls, no trap, readable errors; representative blind/low-vision users independently complete agreed tasks. Scripted axe is not a substitute. |
| MAN-09 / S25/28 | 320px mobile, tablet, desktop, 200%/400% zoom, long titles, large prices, no images/slow images, reduced motion/high contrast where supported | No critical overflow/hidden controls; focus/contrast/touch targets and meaning survive reflow. Record actual screenshots and AT notes. |
| MAN-10 / S26 | Real merchant sandbox, two shoppers/two tenants, BFF authentication; custom STT/TTS/intent/search, fresh offers and cart receipt | Correct identities/authority; no cross-user/tenant data, key exposure or schema bypass; true upstream error/timeout and same-ID reconciliation pass. |
| MAN-11 / S27 | Disposable maintained deployment; clean boot/migrate, import authorised data, add/restart, secret rotation, backup restore into separate target, proxy TLS/health | Schema/revision/cart/receipt survive expected restart; restored target verified; old credentials invalidated by declared policy; no public DB or secret leakage. |
| MAN-12 / S27 | Bounded scale environment with declared model/HTTP/resource ceilings and two processes if supported; run mixed turns and cancel/status under load | Truthful capacity/error rates; no receipt loss, unbounded wait, tenant starvation beyond declared policy or replica stale-state failure. |
| MAN-13 / S25/28 | Owner checks project/model/voice/catalogue/image rights and video-visible data; verify privacy text against actual local/cloud requests | No real personal/secret data exposed, redistribution/recording rights established for used assets, accurate operator/vendor/retention promises. Legal review if needed. |
| MAN-14 / S25 | Watch complete trial video at normal playback with a person unfamiliar with the app; include actual fallback and receipt | Readable UI/captions, intelligible amounts, understandable value/limits, no speed manipulation presented as live response. Record edits and measured claims. |

Existing [human register](IMPLEMENTATION_PLAN.md) contains detailed device/participant precautions; it remains historical procedure support. This matrix is the new sprint-aligned signoff index. Any new failure gets a stable backlog ID and evidence, not a rewritten “pass” label.

## 12. Demo and interview preparation

### Three-minute recording storyboard

| Approximate time | Actual product sequence | Explainable evidence |
|---|---|---|
| 0:00–0:20 | Show compact storefront and selected local/hybrid profile; one sentence of product purpose | “VoiceCart connects voice/text shopping to a merchant's own services while keeping constraints and cart outcomes explicit.” No claim every platform is integrated. |
| 0:20–1:00 | Speak a price/attribute request, end capture, review/correct transcript and search | Real transcript and results, price/currency/freshness scope, visible responsive state. Read a complete result/list before ordinal action. |
| 1:00–1:35 | Explicitly choose/add; show verified receipt/cart, repeat response and update/remove | Stable operation identity, no duplicate effect on repeat. Local cart/sandbox label remains visible; no checkout/reservation claim. |
| 1:35–2:05 | Show cloud unavailable/quota simulation in a labelled technical segment or deliberately disable provider; perform local/structured fallback | Real fallback policy and surviving original operation. Label injected failures as demonstrations; do not pretend a simulated outage happened spontaneously. |
| 2:05–2:35 | Architecture diagram and a small configuration example swapping one provider | Explain contract, validator, authority, generation and receipt boundary. Distinguish implemented adapter vs planned platform. |
| 2:35–3:00 | Brief measured comparison and known limits | Fixed-case results, actual host/provider and sample sizes. State physical metric and whether 1.5s was achieved. End with the supported integration, not invented adoption/revenue. |

Use approved catalogue and actual app output. A separate labelled synthetic sandbox segment can exercise cart correctness when only historical metadata is available, but must not be presented as a real merchant integration. Do not pre-render results and present them as live inference, hide latency with an unexplained jump cut, fabricate a waveform or convert USD historical prices into INR inventory. Editing for length is fine when the cut and latency claim remain honest. Add captions after checking names/amounts manually.

Pre-record checklist: S22 defects closed; chosen profile warmed/readiness checked; quota/credit headroom captured; local assets/DB started; no credentials in screen; current authorised source; known pronunciation/utterance quality; mic/speaker tested; viewport/browser zoom selected; notifications off; failure/recovery rehearsal; exact SHA/profile recorded; backup of evidence. Keep a text-only fallback segment ready if acoustic conditions fail.

### Interview explanation and defence

**Ninety-second narrative:** VoiceCart is a commerce interaction/orchestration layer. Speech and language models supply proposals; deterministic constraints and the merchant's authoritative data govern actions. The reference uses PostgreSQL for consistent catalogue snapshots, sessions and immutable operation receipts, avoiding distributed agreement between separate cart/vector stores. Providers can be replaced at explicit interfaces, while deadline/fallback rules preserve request identity. The project demonstrates how to make model output useful without giving it stock, price or write authority. Its measured inference/voice limitations and small authored quality banks are stated honestly.

| Interview question | Answer to prepare with source/evidence |
|---|---|
| Why PostgreSQL/pgvector rather than three stores? | Single transaction/snapshot and simpler recovery; not proven faster than every alternative. Exact-search/query scale limits, maintained daemon/extension cost and future embedded option are explicit. |
| How do you prevent hallucinated cart actions? | Strict schema plus independently validated literal evidence/critical slots; current offer requalification, explicit selection/claim scope, tenant/session checks and durable receipt. This reduces risk, not a mathematical proof of all semantics. |
| What happens if an add succeeds but the response is lost? | Original request/operation+fingerprint, authoritative lookup and replay; never invent a replacement ID or switch cart provider. Explain VC-01/02/04 as audit discoveries and show the subsequent regression/fix only after implemented. |
| Why not just use a faster small model? | Same 32 authored cases: 0.6B faster but slot recall much lower. Promote on critical-slot/action quality plus latency, not video appearance. Explain safe false rejection separately from service outage. |
| What is VoiceCart's value if a merchant brings every model? | Interaction state, independent validation, scoped claims, accessible presentation and outcome reconciliation; quantify saved integration work only when measured. Existing full orchestration may reduce the value. |
| Does vector similarity establish the cheapest product? | No. Structured complete-source qualification/minimum is separate; discovery shortlist scope cannot prove a global minimum/no-match. |
| How does it scale? | Targeted SQL and bounded queues/pools first; model workers independently budgeted; durable state before replicas. Show measured workload, resource floor and limits rather than parser maxima. |
| Is it accessible/secure/production-ready? | Explain concrete checked controls and results, then physical AT/device/deployment/rights gaps. No certification claim. |
| How was latency measured? | Speech end, endpoint, ASR, review dwell, validated intent, receipt, first meaningful acoustic output; nested spans vs disjoint stages and cold/warm/failure denominators. |
| Why adapters rather than “support any DB”? | A stable semantic contract decouples merchant schema/API from core policy. Each mapping/authority still needs conformance; arbitrary credentials/schemas cannot be safely auto-guessed. |

Create a small interview evidence index during S25 linking exact functions, transaction diagram, one fault-injection regression, paired model results, UI screenshots and an honest limitations slide/page. Existing [professor practical pack](IMPLEMENTATION_PLAN.md) can supply test-method examples; update its current-state references only when corresponding new implementation is verified.

## 13. Operating handoff and continuation contract

### Local reference facts preserved from the old handoffs

- Explicit maintained PostgreSQL+pgvector is required by the current reference; startup checks readiness and never seeds products. Migrations/import are explicit operator commands.
- `voicecart run` supports text; optional `--voice --speak` uses privately provisioned verified model/voice files. `/listen`, `/end`, `/stop`, `/repeat`, `/ack`, `/retry OPERATION_ID`, `/cart`, `/quit` are existing CLI controls.
- Native and web voice are half duplex. Browser transcription is reviewed before submission. Repeating a response is presentation, not a new cart instruction. Cancel cannot undo committed writes.
- Exact model/voice/runtime declarations are in `.env.example`, settings and [LICENSING.md](docs/LICENSING.md). Do not assume ignored model/data files are shipped by Git or an image. The current Docker image installs base package, not a complete speech environment.
- Historical source: McAuley-Lab Amazon Reviews 2023 Appliances, pinned revision `2b6d039ed471f2ba5fd2acb718bf33b0a7e5598e`; first 300 rows yielded 298 admitted, two rejected, 169 historical USD prices and zero current-stock records in recorded evidence. It remains partial historical discovery, with unknown availability and disabled action buttons. Raw data/models are private ignored assets; rights remain unresolved.
- Vocabulary caching is revision/published-at keyed with defensive copies, not an action-fact cache. Embedding generation includes model/digest/dimensions/prefixes/serializer; changing it requires compatible reindex/publication. No same-shaped-vector substitution.
- Optional local reproduction profile from prior work: one Ollama parallel request, two resident models, explicit model store, `OLLAMA_NO_CLOUD=1`. Cold eviction vs warm/resident and host resources must be recorded. Do not infer a controlled speedup from November 2 vs November 3 runs.
- Default session expiry is one hour and result usability five minutes; periodic cleanup and event retention do not promise immediate WAL/backup erasure. Local cart is not a reservation, order or payment.
- Separate tenant DBs simplify isolation but impose migration/backup/pool/model operational cost. Current registry supports 1–16 configured merchants, not unlimited managed tenancy.

### Reproduction entry points

These commands describe their actual scope; the first two audit harnesses deliberately do not connect to a DB. Use a project-specific interpreter in PowerShell; do not rely on the inherited `python` resolution.

```powershell
# Fresh audit checks recorded in this review (dependencies must exist first):
.\.local\audit-venv\Scripts\python.exe -B docs/audit/2026-11-12/run_audit_checks.py
.\.local\audit-venv\Scripts\python.exe -B docs/audit/2026-11-12/record_supplemental.py
node docs/audit/2026-11-12/render_frontend.mjs

# Existing full engineering gate, only in its supported OWNED disposable DB environment:
python scripts/verify.py --postgres --package --audit --coverage --output-dir NEW_EVIDENCE_DIRECTORY
# Existing fixture browser server requires that same supported isolated-service environment:
python scripts/browser_test_server.py
# Separate terminal while the guarded fixture service is active:
npm run test:browser
npm run test:sdk
```

The render audit uses an existing Chrome executable path declared in its harness and intercepted fixture responses; change the executable path for the chosen test host. It does not replace the fixture-backed full browser suite. The historical pgserver workflow is Unix-oriented and legacy development-only; no native Windows SQL pass is implied by these commands. Do not point it at a production/owner DSN to avoid a skip. Full service/hardware/model commands require their declared provisioned assets and environment.

### Next implementation entry point

When implementation is authorised, begin **S22.1–S22.4 and S22.6**, with S22.5 supplying the supported integration test environment, against the preserved baseline plus these docs, after inspecting current Git status and any new user edits. Recheck source lines after edits; findings refer to the reviewed baseline. Keep code fixes small and test each coherent boundary before the broader gate. Do not start with cloud/provider changes while mutation recovery or explicit quantity validation remains ambiguous.

Owner decisions that remain external: selected supported Windows/service environment; eligible cloud account/key and processing terms; authorised current catalogue/sandbox; project/voice/data/image licensing; supported languages/devices/markets; actual hosting/operator identity and human AT participants. None requires another architectural rewrite to start the authorised engineering work, but each blocks its corresponding acceptance claim.

This report is complete relative to the recorded source, safe local checks and explicit exclusions. It is an implementation-ready plan with open environmental/owner gates, not a promise that every bug was discovered or that the future system has already been implemented.

## November 17 implementation disposition and fresh pipeline measurements

The baseline remains `2815758`; current work is uncommitted. The original
November 12 findings above are historical. Current disposition:

| Findings | Disposition / proof boundary |
|---|---|
| VC-01/02/04 | Original browser/request identity and fingerprint recovery implemented; actual SQL + dropped-response browser regressions |
| VC-03 | Windows private provisioning + Docker-owned fixtures/restore implemented; actual Compose boot and native speech install |
| VC-05/06/07 | Metadata shapes, stale-list state and playback URL lifecycle repaired; browser/validator checks |
| VC-09 | Structured executed-method/fixture counts; legacy skipped summaries no longer invent a pass count |
| VC-10/17 | Independent composition and trusted provider contracts; narrow integration key and bounded SDK uncertainty; real external platform conformance remains open |
| VC-11 | Exact/cart hydration narrowed; complete broad scans remain and require target-size optimization/oracle evidence |
| VC-12 | Request/response/repeat state durable; local events/gates/rate windows remain process-local, so replica acceptance stays open |
| VC-13 | Stage admission, HTTP deadline and transport-only fallback added; native calls are cooperatively checked, not forcibly preempted; distributed fairness remains open |
| VC-14 | Original quality limitation retained; no automatic smaller-model promotion; real cloud quality bank still needs keys |
| VC-15 | Actual Windows Docker build/health and clean-wheel checks; CI authored; public TLS/staging ownership/remote CI not claimed |
| VC-16 | Noindex app pages, accurate provider disclosure, policy fact sheet and manual rights/privacy/accessibility gates |
| VC-18 | Explicit quantity omission cannot silently default to one in covered grammar; zero/eleven/21/SKU-digit regression cases |
| VC-08 | Full web WAV buffering remains; measure meaningful acoustic onset before a streaming redesign |

### Fresh Windows CPU/local-Docker observations

See [actual local pipeline JSON](docs/evidence/LOCAL_PIPELINE_WINDOWS_20261117.json).
One synthetic Piper phrase was recognized by Whisper, then passed through real
Qwen validation/search. A separate real text intent produced the expected local
cart receipt, and duplicate final delivery left quantity at one. These are small
development probes, not a language benchmark, physical recording or production SLA.

| Individual component | Current sample | Implication / faster candidate |
|---|---|---|
| Cold intent path | 102.999s total; runtime load 44.660s, prompt 32.968s, generation 23.886s | Largest measured online cost. Groq structured intent is the priority candidate; validate identical critical-slot rules and compare cold/warm timings |
| Subsequent explicit intent + cart | 27.816s combined | Residency helps, but warm intent remains too slow for the intended responsive demo; no retrospective split into invented cart/model times |
| ASR | 2.094s initially; two warm probes 2.079s and 2.152s | Secondary online cost; test Deepgram Nova-3 or merchant STT on amount/SKU accuracy and final-transcript timing |
| Input TTS | 1.589s initially; two warm probes .242s and .248s | Warm local Piper may be sufficient for short replies. Compare Deepgram only with equivalent text and full-WAV/acoustic timing |
| Confirmation TTS | .652s for the verified receipt text | Different response length; do not compare blindly with the short input phrase |
| Structured search | .034s inside this tiny fixture trace | Not the dominant stage here; the separate concurrent 2k-record probe is much slower |
| Embedding publication | 1.782s for the small fixture | Offline cost; compact local MiniLM avoids unnecessary cloud spend |
| Concurrent full search | 2k variants, 128 requests, 8 workers: mean .961s, empirical p95 1.168s, zero failures | Full scans still need target-size work; no P99/voice-capacity inference |

Model loading, competing installation/downloads and this host/runtime affect
results; these are not controlled before/after speedup experiments. Nested spans
overlap. Original M1 measurements above remain separate. Physical microphone,
speaker, review dwell and first meaningful audible onset were not measured.

All fallback artifacts were explicitly downloaded and hash/digest checked.
The [demo runbook](docs/DEMO_RUNBOOK.md) describes optional Groq/Deepgram accounts,
current official free-tier/credit sources and conservative restart-safe caps.
No real cloud calls or keys were used. API eligibility, available credits and
paired provider quality/latency are owner acceptance gates, not completed results.
