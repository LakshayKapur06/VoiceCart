# Sprint implementation and verification status

The primary local demo is [the expanded storefront](DEMO_RUNBOOK.md), with
2,000 image-backed listings, simulated INR offers and a separate nine-product
fallback. The expanded manual browse and assistant paths were verified against
the same catalogue revision, including assistant results drawn from the end of
the import. A browser rehearsal used synthetic capture with real Whisper,
Groq intent and Piper to review a transcript, confirm a list, add by number and
hear the cart. Physical microphones, speakers, NVDA and representative-user
acceptance remain separate checks.

The engineering baseline passed 252 Python tests against source and an
installed wheel, 17 browser tests and five SDK tests. See [GitHub Actions](https://github.com/LakshayKapur06/VoiceCart/actions)
for branch verification. Historical provider/security fixes and their regression
evidence remain in the [27 November verification](evidence/20261127_prepush/RUN.json)
and [browser evidence](evidence/20261127_browser/RUN.json).

## Historical baseline

The November 17 check ran on Windows 11, Python 3.13.11, Docker Desktop Linux
engine 29.8.2 and installed Chrome. The results below describe that dated
baseline and its original fixture and provider configuration.

## Executed evidence

| Check | Actual result | Evidence |
|---|---|---|
| Final source suite | 237 passed, zero failures/errors/skips | [release log](evidence/20261117_verified_release/command.log) |
| Fresh installed wheel | Same 237 methods passed, zero skips; passed again after the Windows development dependency marker change | [release record](evidence/20261117_verified_release/RUN.json), [final wheel check](evidence/20261117_windows_package_verified/RUN.json); repeated executions are not additional distinct tests |
| Coverage | Statements 3596/4448 = 80.85%; branches 1009/1478 = 68.27%; 85 excluded lines | [coverage](evidence/20261117_verified_release/coverage/COVERAGE.json), [component ledger](COMPONENT_VERIFICATION.md) |
| Python engineering | Compile, Ruff lint/format, mypy, Bandit, pip check, git diff check passed | Final release log; reviewed fixed-OS ACL subprocess exclusions are explicit |
| Python advisories | No known vulnerabilities in audited installed dependencies; editable package intentionally excluded from dependency scan, source separately analyzed | Final release log; no absence-of-vulnerabilities guarantee |
| Browser | 11 passed after Windows HTTP fix | [browser record](evidence/20261117_browser_verified/RUN.json) |
| SDK | 5 passed against real disposable HTTP service | [same log](evidence/20261117_browser_verified/command.log); includes narrow-key denial, original-ID transport failure and bounded reads |
| JS/TS/npm | JS syntax, strict SDK TypeScript and npm advisory scan passed; npm reported zero vulnerabilities | Actual tool execution; first restricted npm network attempt failed and the network-enabled retry succeeded |
| Local Docker | Base/local builds, migration and health passed; only loopback HTTP published | [runtime probe](evidence/DOCKER_RUNTIME_20261117.json): normal catalogue empty; labelled demo has three fixtures |
| Native speech | Actual pinned Piper/Whisper installed and hash-checked; usable synthetic transcript | [first speech probe](evidence/SPEECH_WINDOWS_20261117.json) |
| Full local pipeline | Actual STT, Qwen, MiniLM publication/search, authoritative SQL add/receipt, duplicate-final protection and confirmation synthesis passed | [pipeline JSON](evidence/LOCAL_PIPELINE_WINDOWS_20261117.json) |
| Capacity | 2,000 fabricated variants; 128 searches/eight workers; zero failures, mean .961s/p95 1.168s; 16 cart workflows/eight workers, zero failures, 2.931s aggregate | [load data](evidence/20261117_capacity/data/LOAD.json); no production/voice capacity or P99 claim |
| Restore/credit caps | Real disposable dump/restore and restart/concurrent cloud-budget cap checks passed | Release suite; no real cloud credits consumed |
| Documentation/UI | Active source links checked, desktop/mobile screenshots inspected, interview folder ignored | Codebase map, current test inventory and local documentation archive manifest |

Windows development extras installed successfully after excluding the unused
Unix-only pgserver fixture dependency on Windows. The first final package recheck
hit a PyPI DNS failure; the network-enabled retry installed the wheel and passed
all 237 methods. The final installed-dependency advisory scan reported no known
vulnerabilities. These later packaging checks did not change application behavior.

Both services were probed after startup: normal `http://localhost:8080` is healthy
with zero imported products; `http://127.0.0.1:8089` is healthy with three explicit
fabricated fixtures. Intent/STT/TTS are configured locally in both. The recorded
Ollama image digest and both model digests are pinned; the provisioning recheck
recognized its owned container without replacing the store.

Earlier failed/intermediate runs remain in evidence. One wheel run exposed an
intermittent Windows reset from closing early with unread valid body bytes;
bounded frame capture and a repeated-rejection regression now pass. A prior
restore setup used an empty environment variable Windows removes; that harness
error was corrected. None of these failures was rewritten into a pass.

## Sprint disposition

| Sprint | Engineering delivered | Still partial / external acceptance |
|---|---|---|
| S22 | Quantity/fingerprint/request recovery, Windows fixture/ACL support, metadata/UI safety and truthful evidence counts | Covered boundaries passed; not universal language safety |
| S23 | Shared composition and independent stage contracts, durable request/response/repeat, capabilities | Trusted implementations must meet semantic contracts |
| S24 | Optional Groq/Deepgram, fixed HTTPS/key files, persistent caps, admission/deadline/fallback | Actual cloud quality/latency/credit balance not tested; no provider keys |
| S25 | Responsive storefront, profile/privacy disclosure, stale delivery/audio cleanup, interview materials | Physical devices, NVDA and representative users |
| S26 | Source/catalogue/cart/provider injection, narrow integration key, bounded SDK, targeted exact/cart reads | No named external merchant adapter connected; English/INR NLU and full broad-scan limits remain |
| S27 | Actual local Docker/model operation, CI workflow, SQL/restore/package/security and bounded load evidence | Public TLS/operations, remote CI execution, target-size/replica fairness/coordination remain |
| S28 | Consolidated audit/performance, codebase/test maps, demo runbook, policy facts, preserved doc archive and ignored interview pack | Owner/source/media/runtime distribution rights, policy/entity/market decisions and independent/human signoff |

Do not label all acceptance complete. The exact remaining manual procedures and
S29/S30 sequencing are in [IMPLEMENTATION_PLAN.md](../IMPLEMENTATION_PLAN.md).
The [demo runbook](DEMO_RUNBOOK.md) explains cloud substitutions and local fallback.

Current local timing: cold intent path 102.999s, subsequent intent+cart 27.816s;
ASR ~2.1s; warm short TTS .242/.248s; receipt TTS .652s. The intent stage is the
dominant demo bottleneck. These are a few synthetic/fixture probes, not acoustic
latency or representative quality estimates. Groq/Deepgram may help but require
paired real-account trials before any speedup claim.
