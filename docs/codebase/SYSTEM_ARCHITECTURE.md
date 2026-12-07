# Runtime architecture

```mermaid
flowchart LR
  Browser[Windows browser] --> HTTP[Same-origin HTTP boundary]
  BFF[Merchant server / SDK] --> HTTP
  HTTP --> App[ShoppingApplication]
  App --> Intent[Intent provider + shared validation]
  HTTP --> Speech[STT / TTS providers]
  App --> Source[Source state + vocabulary]
  App --> Search[Catalogue / ranking]
  App --> Cart[Authoritative cart provider]
  App --> PG[(PostgreSQL session / request state)]
  Cart --> Receipt[Original-ID receipt]
  Search --> Reference[(Reference PostgreSQL / pgvector)]
```

`server.WebApplication` composes each tenant through `composition.components`.
`StageProviders` overrides stages independently. Provider implementations are
trusted deployment code, never import paths supplied by a shopper. CLI and HTTP
share this construction point. Local speech loads lazily and is serialized per
stage; the HTTP service has a bounded worker count. Model admission rejects a
saturated stage promptly, leaving workers available for cancellation/recovery.

PostgreSQL owns reference catalogue revisions, freshness, sessions, active turns,
prepared commands, operation receipts, quantity-adjustment receipts, durable
assistant requests, last responses, minimal events and cloud reservations.
Merchant-created reference sessions also have a seven-day receipt ledger.
The reference server uses explicit migrations and one database per merchant.
The separate demo launcher prepares an isolated database with simulated offers.

The normal Docker stack exposes only `127.0.0.1:8080`; PostgreSQL is internal.
The separately provisioned local Ollama container exposes loopback 11434. The
backend reaches it through the explicitly trusted Docker host alias. Models
are mounted read-only. Secrets are files, not values in browser configuration.

Keep one HTTP backend process for the accepted demo topology. Durable request
and receipt recovery work across an application restart, but in-memory rate
limits, stage admission, circuit state and cancellation events are not distributed
coordination. Active-turn database checks fence local late writes; remote cart
providers must enforce equivalent fencing themselves. Replica-wide admission,
tenant fairness and cancellation need separate multi-process acceptance.

Direct product, offer and cart reads hydrate selected rows. Storefront browsing
filters, sorts and pages in SQL. Exact dense ranking and complete minimum claims
still depend on the eligible candidate population. See the [audit measurements](../audit/IMPLEMENTATION_AUDIT.md#follow-up-on-demo-and-release-checks).
