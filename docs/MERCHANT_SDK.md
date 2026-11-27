# Merchant integration contract

VoiceCart can sit behind a merchant BFF, run as a service, or be composed directly
in Python. It adds evidence/eligibility rules, consistent claims, turn/list state
and original-ID recovery around merchant-owned models and facts. It does not
replace a merchant's inventory authority or checkout.

## Independent server-side stages

```python
from voicecart.composition import components
from voicecart.contracts import StageProviders, ValidatedIntentProvider

# Objects below are your trusted implementations, not shopper configuration.
stages = StageProviders(
    interpreter=ValidatedIntentProvider(merchant_extract_json),
    source=merchant_source,       # inspect() state + vocabulary()
    catalogue=merchant_catalogue, # search(SearchRequest) + lookup(identifier)
    recognizer=merchant_stt,      # transcribe(pcm, turn, cancelled=...) -> Transcript
    synthesizer=merchant_tts,     # synthesize(text) -> iterable[AudioChunk]
    cart=merchant_cart,           # authoritative original-ID command/receipt rules
    merchant=merchant_adapter,   # browser/SDK authority, same external cart
)
database, encoder, application = components(settings, stages)
```

This is contract-shaped sample code: supply actual implementations and settings.
No sample variable is a working external platform integration. Omit a stage to
select the configured reference implementation. Supply an encoder with the
reference catalogue to replace just embeddings; a completely custom catalogue
owns how it uses its own embeddings. Custom source reads existing facts from any
database/API without mandatory copying into the reference product tables.

Source state must include `populated`, timezone-aware `valid_until` and `revision`;
its vocabulary maps supported aliases to canonical category/colour/size values.
Catalogue results are canonical `domain.SearchResult`/`CatalogueItem` objects.
Preserve explicit `UNKNOWN` facts, currency, freshness, claim scope and coverage.
Never label a partial candidate set a complete cheapest-product proof.

Intent callbacks return `nlu.extraction_schema` output and pass shared validation.
A fully typed trusted IntentProvider must enforce equivalent invariants itself.
The supplied validator currently covers English/INR; additional language/currency
grammars require separate quality and safety acceptance.

STT accepts mono signed PCM16 at 16 kHz, at most 30 seconds, and returns a final
Transcript. Partial/no-speech/error cannot authorize actions. TTS receives verified
text and returns consistent mono PCM16 chunks with explicit sample rate. Review
the transcript before submitting; synthesis must not turn speculative prose into
an action or claim.

External cart adapters must preserve session ownership, stable identity/content
binding, active-turn fencing, current facts, atomic effects and authoritative
receipts. Implement `CartProvider` and `MerchantAdapter` against the same system.
Keep uncertainty explicit. If the external system has no idempotency/receipt
primitive, implement an authoritative bridge before enabling voice writes;
deduplicating only inside this process is insufficient. No local write fallback
is allowed after an uncertain external write.

Core PostgreSQL request/session state remains required. Replacing product storage
does not yet eliminate it. `WebApplication(..., providers={'tenant': stages})`
accepts explicit in-process overrides. The environment registry currently configures
local tenants; it does not dynamically load arbitrary Python adapter paths.

## JavaScript BFF SDK

```javascript
import {VoiceCartMerchantClient, VoiceCartError} from './sdk/voicecart.mjs';
const client = new VoiceCartMerchantClient({
  baseUrl: 'https://your-voicecart-service.example',
  merchant: 'store',
  integrationToken: process.env.VOICECART_INTEGRATION_TOKEN,
});
const {session_id} = await client.createSession();
const results = await client.search('backpack', {currency:'INR'});
// Create operation_id ONCE, save the whole intent in your own request state,
// then call addToCart. On VoiceCartError retain error.operationId and reconcile.
```

The SDK has a deadline and disables redirects. It never automatically retries a
write. `VoiceCartError.outcome` defaults to `unknown`; an HTTP/network error is not
rollback proof. `operation(session,id)` reads the authority's status. Retry only
the original authorized request/identity when the authority permits it.

Use `.secrets/integration_token` for merchant session/search/lookup/refresh/cart/
add/quantity/operation APIs. It cannot import a catalogue or use admin endpoints.
Administrator credentials retain broader authority for backward compatibility;
prefer a separate narrow credential. `synchronize` requires an explicit
`adminToken`, which must stay only in a privileged publication process. No bearer
credential may be embedded in a customer widget.

## Conformance before claiming support

Run the reference SDK test through `python -m scripts.run_browser`. A real adapter
must additionally demonstrate: tenant isolation; expired session/offer rejection;
search/filter/currency semantics; explicit unknown facts; changed-ID-content
rejection; same-ID replay under parallel calls; lost response after commit;
restart/status recovery; cancellation racing a write; source revision change;
rate-limit/timeout behavior; and an authoritative receipt/remote effect match.
Only the local adapter has completed repository conformance. No Shopify,
WooCommerce or other external sandbox has been connected in this execution.
