# Data and control flow

## Reviewed instruction

1. The browser obtains a tenant-bound customer cookie. It opens a shopping
   turn when submitting a reviewed request.
2. Voice input captures at most 30 seconds; mono signed PCM16 is resampled to
   16 kHz. `transcribe` returns a final transcript for explicit review. It never
   starts a shopping turn or submits a cart action.
3. The browser keeps the reviewed request body in memory. Tab storage keeps only
   assistant request and turn IDs for recovery after reload. A numbered add
   also sends the list ID acknowledged in this tab.
4. `RequestRecovery.register` locks the session, fingerprints the turn, text and any bound list ID and
   derives a stable operation UUID. Reusing an ID with changed content rejects.
5. `ShoppingApplication.final` claims the turn, checks source state, invokes
   the selected interpreter for general intent and verifies the revision did not
   change meanwhile. Recognized numbered adds and supported demo searches use
   deterministic handling.
6. Extraction schema/literal evidence/quantity/negation checks produce an Intent.
   Hard filters and source completeness determine which claims/actions are safe.
7. A cart action uses the stable operation identity and authoritative transaction.
   A receipt, never model prose, establishes committed success.
8. Durable response/last-response storage supports status/repeat. Text stays
   available if speech fails; repeat does not repeat the mutation.

## Lost reply and cancellation

A client timeout does not reveal whether a write committed. The browser keeps
one unresolved request and blocks replacement mutations. An in-memory retry sends identical content and identity. After reload, an
assistant retry checks status by ID. Cancel fences the original turn and
reconciles any existing receipt. A committed operation remains committed.

## Catalogue publication

Explicit snapshot → shape/provenance/identifier validation → optional batched
embeddings with generation identity → stage records → activate changed rows in
a transaction against the previous revision. Search reads a repeatable snapshot. The local
cart rechecks price, stock, revision and session immediately before its write.
Derived embeddings are never fresh price/stock facts.

## Persistence and privacy

Core SQL contains sessions, commands, receipts, durable request/response state
and minimal events. Audio is not normally saved. Telemetry spans contain numeric
durations/outcomes, not transcripts or credentials. Durable assistant responses
can contain product names and request-derived wording; session expiry cascades
cleanup. Merchant-created reference sessions retain committed receipts in a
separate seven-day ledger. Backups and WAL have their own retention. Cloud inference sends
reviewed text/vocabulary or audio to the selected provider only in explicit hybrid
mode. Provider-side retention is a separate operator policy decision.
