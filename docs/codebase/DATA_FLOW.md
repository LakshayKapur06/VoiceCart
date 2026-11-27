# Data and control flow

## Reviewed instruction

1. Browser obtains a tenant-bound customer cookie, then an active turn ID.
2. Voice input captures at most 30 seconds; mono signed PCM16 is resampled to
   16 kHz. `transcribe` returns a final transcript for explicit review. It never
   sends a cart action itself.
3. Browser saves `{request_id, turn_id, text}` in tab-scoped storage before
   sending `query`. This record temporarily contains the reviewed text; it clears
   on a definitive result. An unresolved record survives reload in the same tab.
4. `RequestRecovery.register` locks the session, fingerprints turn/text and
   derives a stable operation UUID. Reusing an ID with changed content rejects.
5. `ShoppingApplication.final` claims the turn, checks source state, invokes
   the selected interpreter and verifies the revision did not change meanwhile.
6. Extraction schema/literal evidence/quantity/negation checks produce an Intent.
   Hard filters and source completeness determine which claims/actions are safe.
7. A cart action uses the stable operation identity and authoritative transaction.
   A receipt, never model prose, establishes committed success.
8. Durable response/last-response storage supports status/repeat. Text stays
   available if speech fails; repeat does not repeat the mutation.

## Lost reply and cancellation

A client timeout does not reveal whether a write committed. The browser keeps
one unresolved request and blocks replacement mutations. Retry sends identical
content and identity. Query status reads a stored response or authoritative
receipt; it does not initiate another add. Cancel fences the active turn and
reconciles an existing receipt. A committed operation remains committed.

## Catalogue publication

Explicit snapshot → shape/provenance/identifier validation → optional batched
embeddings with generation identity → transactional publication against the
previous revision → new revision. Search reads a repeatable snapshot. The local
cart rechecks price, stock, revision and session immediately before its write.
Derived embeddings are never fresh price/stock facts.

## Persistence and privacy

Core SQL contains sessions, commands, receipts, durable request/response state
and minimal events. Audio is not normally saved. Telemetry spans contain numeric
durations/outcomes, not transcripts or credentials. Durable assistant responses
can contain product names and request-derived wording; session expiry cascades
cleanup but is not cryptographic erasure of backups/WAL. Cloud inference sends
reviewed text/vocabulary or audio to the selected provider only in explicit hybrid
mode. Provider-side retention is a separate operator policy decision.
