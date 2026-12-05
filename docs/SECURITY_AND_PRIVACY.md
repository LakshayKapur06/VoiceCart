# Security, privacy and deployment boundary

Customer sessions use signed tenant/role/expiry-scoped HttpOnly SameSite=Strict cookies. Admin login verifies a separate high-entropy token using constant-time digest comparison and creates a revocable 30-minute SQL session. Logout revokes that session, and changing the admin credential invalidates sessions issued under the old token. Configure distinct integration and admin credentials across tenants and keep both out of browser JavaScript. Integration credentials can call merchant routes. Catalogue publication requires admin scope. Merchant mode verifies the HTTPS origin and trusted ingress configuration. See [Docker setup](DOCKER_SETUP.md) for the private backend and database role requirements.

Host and Origin checks protect the same-origin browser API; no wildcard CORS exists. Mutating JSON endpoints require bounded bodies; authentication/authorization is enforced by the backend. Public session creation is rate limited. Requests are limited to 24 worker slots, 2 MiB JSON and connection/SQL deadlines. Saturation closes excess sockets rather than pretending success; clients must retain operation IDs. No public multi-user managed service is deployed or certified. Configure the public origin accurately behind a reverse proxy; forwarded headers are not implicitly trusted.

Each merchant requires a distinct PostgreSQL database. Registry IDs are bounded canonical names; duplicate databases fail startup. Catalogue, sessions, carts, receipts, import history and analytics are therefore physically separated by database, plus signed tenant capability checks. Local/native service clients default to loopback; deployment-only trusted hostname allowlists enable configured Compose service names. These are server settings, never request-supplied destinations. Avoid publicly exposed databases/inference. Parameterized SQL and strict parsing remain mandatory.

Application output is not authority. Cart writes use transaction/session locks, operation identity, current eligibility, atomic immutable receipts and new-connection verification. Quantity/removal has its own target-state receipt contract; operation IDs are protected across namespaces. Uncertain outcomes require the same operation/payload; repeat/stop do not undo commits or blindly dispatch a new add. Totals are current verified prices grouped by currency; unknown-price lines make totals incomplete. No stock reservation, checkout or merchant-platform transaction is implied.

Normal audio is transient. Browser capture is explicit, bounded to 30 seconds, and followed by review before submission. Audio drafts do not advance the shopping turn. The tab stores pending assistant request and turn IDs and omits transcript text. SQL retains a fingerprint and durable response context that may contain derived wording. Explicit hybrid mode can send audio/text through configured Groq/Deepgram HTTPS services. The private demo can run locally without those providers. Merchant-created reference sessions retain a separate committed receipt for seven days. External product images in the reference interface require opt-in. The expanded demo serves its prepared photos locally. Operator and vendor retention decisions are documented in the [policy fact sheet](POLICY_FACT_SHEET.md).

Actual operational events contain only event kind, outcome/status, numeric duration and bounded stage timings, environment and timestamp. No raw query/transcript, credentials, IP, audio or arbitrary request path is stored. Popular-query analytics are therefore deliberately unavailable; checkout conversion is unmeasured. Test/development/merchant event environments are explicit, and disposable test databases never feed real merchant dashboards. Events expire after a configured 1–30 days (default 7); periodic server cleanup also clears expired DB sessions and cached response/turn context. Logical deletion does not securely erase WAL/backups. Owner must approve and operate backup/retention/secure-erasure policies.

Telemetry writes occur after the business response and cannot turn a committed cart receipt into a failed mutation. Failures increment an observed health counter. Admin publication is all-or-nothing full-snapshot CAS; duplicate/invalid/stale input fails, and applied migration checksums are immutable. Explicit source expiry and freshness are retained; editing historical metadata does not automatically make prices current. JSON import/export is supported; CSV is not implemented or exposed. HTTP imports are 2 MiB; larger sources use the CLI's validated file limit. Secrets, model binaries, catalogue rows, recordings and generated artifacts are ignored and excluded from container build context.

Release gates: maintained server/runtime patches; TLS/private network and secret-file ownership in actual Docker platform; real backup/restore and recovery drills on the deployment; target-device model capacity; representative accessibility evaluation; license/distribution decisions. Automated security tests and dependency scans are evidence, not penetration-test certification.

AdditiveS18 review: see [route authorization matrix](ROUTE_AUTHORIZATION_MATRIX.md) for every implemented role/path and negative test. Expired session authorization now reports403; malformed nested import reports400 atomically. Transfer-Encoding/ambiguous length framing is rejected. New S20 expiry checks run again just before mutation after lock/eligibility work; postcommit quantity receipt-lookup outage remains explicitUnknown. Automated tests are scoped evidence; intended TLS/proxy/secret/deployment still needs independent review.

## November 17 boundary additions

One unresolved browser mutation/request blocks replacement writes. Durable request
identity binds turn/text to a stable operation ID; query status reads a persisted
response/receipt without dispatching another action. Adjustment recovery verifies
the original content fingerprint even after connection failure. Explicit quantity
omission is independently checked against the transcript. Nested image metadata
is validated before publication. Browser playback owns and releases its blob URL.

Per-stage admission, a shared HTTP deadline and intent/ASR outage circuits reduce
local overload. They are process-local safeguards, not distributed tenant quotas.
Cloud reservations persist in the tenant database; shared keys elsewhere are not
globally limited here. Semantic rejection never invokes a second intent model.
TLS/public proxy operation, actual cloud quality, external merchant writes and
human accessibility remain separate acceptance gates. See
[policy facts](POLICY_FACT_SHEET.md) and [manual tests](../IMPLEMENTATION_PLAN.md).
