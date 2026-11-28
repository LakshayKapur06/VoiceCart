# VoiceCart execution and next steps

S22–S28 continue the prior S21 cycle. Baseline `2815758` remains in Git history.
The [implementation ledger](docs/IMPLEMENTATION_STATUS.md)
links actual checks. The [consolidated audit](VOICECART_FINAL_AUDIT_AND_PLAN.md)
preserves finding IDs, rationale, historical performance and original requirements.

| Sprint | Implemented engineering | Acceptance still required |
|---|---|---|
| S22 recovery/safety | Explicit-quantity omission rejection; original adjustment fingerprint checks; durable assistant request identity/status/repeat; one pending browser request; metadata shape validation; Windows ACL/test harness; honest method/fixture counts | Keep regression coverage; no original-ID replacement after a lost reply |
| S23 composition | Shared CLI/web composition; independently replaceable stage contracts; validated merchant LLM callback; capabilities; durable presentation | Real merchant provider implementations must meet canonical fact/receipt contracts |
| S24 provider/performance | Optional Groq/Deepgram; fixed HTTPS origins, file keys, persistent demo reservations, bounded admission, shared HTTP deadline, transport-only local fallback and outage circuit for intent/ASR | Owner keys/free-account eligibility; real provider quality/latency/outage tests; TTS circuit/streaming follow-up if justified |
| S25 demo/frontend | Desktop side-by-side layout, narrow-screen states, profile/cloud disclosure, stale-list cleanup, playback URL cleanup, transcript review, failure/recovery browser tests | Physical microphone/speaker, NVDA, accents/noise, comprehension; actual recording |
| S26 merchant integration | Narrow integration credentials; SDK typed uncertainty; independent source/catalogue/cart seams; targeted exact/cart hydration; retained complete-minimum semantics | External sandbox conformance and business authorization; language/currency extensions; large-catalogue SQL oracle/optimization |
| S27 operation/scale | Actual Docker boot, local voice install, isolated SQL/restore, clean-wheel/security gates, CI workflow, bounded 2k-record load and multi-session cart check | Maintained public TLS deployment, backup ownership/RPO/RTO, larger matrix, replica-wide coordination/fairness/chaos |
| S28 documentation | Current codebase map, consolidated audit/status/runbook, archived obsolete narratives, ignored source-grounded interview pack, policy facts/manual gates | Owner's rights, public policy/entity/market decisions, independent review and signoff |

## Manual acceptance after implementation

Save dated observations, machine/browser/device, selected model/profile, data
revision and any failed attempts. A checklist is not a pass. Never use production
inventory or customers for fault injection.

| ID | Procedure | Expected result / evidence |
|---|---|---|
| MAN-01 | Clean clone; same Windows account; provision models; run local profile, restart backend | Healthy services, empty normal catalogue before explicit import, secrets private, persisted authorized data after restart |
| MAN-02 | Import a current authorized snapshot, then an invalid nested image/duplicate/stale revision | Valid source visible; invalid publication atomic/no partial state |
| MAN-03 | Search INR amount at LT/LTE boundary, unavailable/unknown stock, partial/historical coverage | Exact boundary, unknown facts never promoted, claim scope understood |
| MAN-04 | Microphone permission deny/grant/revoke, quiet/noisy room, headphone/speaker, 30-second limit | Text fallback, review before submit, no ambient recording or transcript-triggered cart action |
| MAN-05 | Accents, SKU digits, zero/eleven/21 quantities, negation, correction, ambiguous instructions | Critical slots preserved or safe rejection; no wrong-quantity write |
| MAN-06 | Local and hybrid cold/warm paired recordings with audible receipt | Stage timings + first meaningful acoustic output; no fake latency metric; separate review time |
| MAN-07 | Stop during ASR/intent/TTS; repeat after add; audio playback fails | No late unauthorized mutation/presentation; committed writes stay committed; repeat never adds |
| MAN-08 | NVDA and keyboard-only across forms, dialogs, results, ack, pending operation, cart | Logical focus, announcements and amount/SKU comprehension; record actual AT/browser versions |
| MAN-09 | 320/390 widths, 200/400% zoom, high contrast/reduced motion | No covered focus or lost control; human usability task completed |
| MAN-10 | In disposable staging, drop reply after add/adjust/query, reload/restart and retry original ID | One authoritative effect, original receipt; new mutation blocked until resolved |
| MAN-11 | Wrong/expired/cross-tenant customer, integration and admin credentials | Isolation; integration token cannot admin/import; no keys in browser/logs |
| MAN-12 | Cloud 429/timeout/invalid JSON/no credit, expired/revoked key, local service off | Bounded safe local/text fallback; no semantic rejection bypass or repeated cart write |
| MAN-13 | Real merchant sandbox: price/stock/source changes, concurrent retries and uncertain remote effect | Canonical outcome matches remote authority; no mirrored local fallback writes |
| MAN-14 | Staging backup, restore, credential rotation, session/event expiry, incident drill | Documented recovery time, deletion/backup limits and operator signoff |
| MAN-15 | Review source/media/model/runtime rights and actual public markets/policy | Owner/legal approval before distribution; no unsupported compliance claims |

## Next sprint after this implementation: S29 acceptance

Use the [testing guide](docs/TESTING_GUIDE.md) to run the automated gates,
verify the real voice/cart path, and record comparable latency and quality results.

1. Owner provides eligible provider accounts and local key files. Run the frozen
   authored NLU bank without tuning on it, plus unseen adversarial quantities,
   negation and slots. Reject a challenger that makes unsafe actions even if fast.
2. Record 20–30 paired rehearsal turns with errors preserved, then the demo video.
   This sample is exploratory; it does not establish a production tail SLA.
3. Complete physical-device/NVDA/comprehension tests and obtain an authorized
   catalogue or clearly labelled fixture choice for the final video.
4. Connect one real merchant sandbox and run the conformance matrix before
   advertising that platform as supported.

S30 scale/launch, only when justified: benchmark 10k/100k target catalogues and
mixed voice/cart concurrency; move eligibility/pagination into indexed SQL with
domain-oracle equivalence; add distributed admission/tenant quotas/cancellation
before multiple replicas; evaluate partial TTS streaming with cancellation and
first-meaningful-audio measures. Public hosting, signed release/distribution,
privacy terms and on-call ownership require explicit owner decisions. No new
microservice, ANN index or model training is needed merely for an interview demo.

## Documentation preservation

32 superseded handoff/sprint/audit narratives were removed after a verified archive
of 242 files was written to ignored
`.local/docs-archive/20261117-before-consolidation.zip`, with hashes and cleanup
manifest. Original committed versions remain in Git. Historical measured JSON,
current source/test references, licensing evidence and the original audit are
retained. The personal interview pack is ignored and excluded from product builds.
