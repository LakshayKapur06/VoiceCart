# Pre-push repository review — 27 November 2026

Scope: standard defensive review of the accumulated implementation and its
uncommitted diff on `main`, based on `2815758`. Uses security-sentinel and
codebase-deep-audit. No production data, external attacks, paid model requests or
real cloud calls were used. Earlier implementation/audit evidence remains dated.

## Findings resolved before publication

| ID | Status / impact | Source and correction | Verification |
|---|---|---|---|
| PP-01 | Confirmed functional configuration defect, medium | `composition.components` constructed Deepgram adapters before applying injected speech stages. Unused missing keys could prevent merchant integration startup. Construct only cloud stages that are actually selected. | `ProviderContracts.test_unused_cloud_speech_settings_do_not_load_keys_for_injected_stages` |
| PP-02 | Confirmed error-contract defect, low | `cloud` parsed some provider envelopes outside declared exception conversion. Malformed JSON/UTF-8 could bypass the expected intent rejection or speech transport-failure handling. Decode/parse within the provider's declared boundary. Semantic intent failures still never authorize fallback-shopping. | `test_malformed_response_bytes_use_declared_failure_contracts` |
| PP-03 | Confirmed Windows setup issue, low | An editor-added UTF-8 BOM could become part of the Authorization key. Read cloud key files as `utf-8-sig`; never print values. | `test_windows_utf8_bom_is_not_sent_as_part_of_the_key` |
| PP-04 | Confirmed build-context privacy gap, medium if owner data is present | `.dockerignore` omitted owner catalogues/backups/model files and the ignored interview folder. Dockerfile COPY kept them out of the final image, but a builder could receive them in its context. Added explicit exclusions for private/generated folders and audio/model extensions. | Reviewed Dockerfile/exclusion paths; final image uses explicit package-only COPY. No remote-builder upload was performed. |

## Coverage ledger

| Boundary | Files / evidence | Checks and disposition |
|---|---|---|
| Model/provider trust | `cloud`, `composition`, `contracts`, `policy`, `settings`, official provider contracts | Reviewed selection, fixed HTTPS origin, redirects/proxy rejection, key files, bounds, budgets and fallback semantics; new provider regressions passed. Real credentials/quality still untested. |
| Intent / facts | `nlu`, domain/catalogue/search/ranking; prior source map and critical-slot regressions | Fresh source/wheel tests preserve schema/evidence/quantity rules. No claim of universal language correctness. |
| Workflow / persistence | application, request recovery, sessions, cart, adjustments, migrations 007/008 | Fresh real SQL coverage includes lost reply, original identity, fingerprint mismatch, late expiry, cancellation and concurrent budget caps. |
| API / authorization | server, web/admin/merchant APIs, capabilities, SDK | Role/tenant/framing tests and real SDK passed; integration credential cannot administer/import. Maintained public TLS/proxy is deployment acceptance. |
| Browser | shopper/admin code, pending recovery, epochs/audio ownership | Fresh 11-browser run, including intentional response loss; scripted capture is not physical audio/accessibility acceptance. |
| Deployment / tools | Compose variants, Dockerfile, launch/provision scripts, isolated DB guard, private ACL helper | Reviewed explicit mounts, no seeding, owned fixtures and exclusions. This run used the isolated Docker fixture, not a production migration or owner volume reset. |
| Quality / packaging | verify runner, installed wheel, test-result accounting, npm/TS and workflow | 240 source methods and same 240 installed-wheel methods passed with no skips; static/security/dependency checks passed. Workflow is authored; GitHub execution must be observed separately. |
| Publishable files | Git-visible candidates, ignore rules, current private secret values | Read-only check found no local provisioned secret values or private/generated paths among proposed files. Keys/models/interview pack remain ignored. This is a scoped check, not a guarantee against every unknown historical secret. |

Evidence: [source/wheel/security run](evidence/20261127_prepush/RUN.json),
[coverage](evidence/20261127_prepush/coverage/COVERAGE.json),
[browser/SDK run](evidence/20261127_browser/RUN.json). The log records five SDK
checks separately from eleven browser checks. The npm scan reported zero known
vulnerabilities; strict TypeScript and JavaScript syntax checks passed.

Excluded from line-by-line inspection: vendor/dependency code, model weights,
private catalogue/audio data, ignored personal notes and all historical log
content beyond relevant evidence/secret-value checks. No physical microphone,
screen reader, remote merchant platform or public production deployment was
accepted by this review. Scan/test success does not prove absence of defects.

## Remaining work relevant to the cloud comparison

Use [CLOUD_SETUP.md](CLOUD_SETUP.md), then compare current local and cloud primaries
on frozen cases before combined fallback. Keep service failures distinct from safe
rejections, and require no regression in action/critical-slot correctness as well
as better measured latency. The 768-token completion allowance may constrain a
reasoning model on some requests; report truncations and validate any later budget
or reasoning-setting change against the same frozen bank. Do not silently tune
the cloud model until it passes a test it has been repeatedly exposed to.

Full catalogue scans, whole-WAV web buffering, process-local admission/rate limits,
English/INR natural-language scope and unconnected external platforms remain
documented limitations. The disposable demo's budget state resets with its
database; it is not an account-wide credit ceiling. These are residual boundaries,
not newly claimed fixed features or measured cloud performance.

## Git publication plan

Publish five coherent changesets with current dates: core providers/recovery;
HTTP/browser/SDK; Windows/deployment/verification; maintained documentation and
legacy narrative cleanup; dated audit and execution evidence. Use the configured
Lakshay Kapur author/committer identity and no co-author trailers. Retain the
existing remote history, verify the outgoing files, push normally, and check the
remote branch SHA afterward. No invented historical dates or rewritten baseline.
