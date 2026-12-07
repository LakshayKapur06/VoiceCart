# Feature and test walkthroughs

| Feature | Trace in source | Verification to revisit |
|---|---|---|
| Structured browse | `web/app.js:search` → `web_api.customer` → `merchant.LocalMerchantAdapter.search` → `browse.CatalogueBrowser.search` | `tests/test_web_customer.py`, `tests/browser/customer.spec.mjs` |
| Natural-language search | `assistantSearch` → `ShoppingApplication.instruction/final/present` → selected interpreter → catalogue | `test_application.py`, `test_nlu.py`, `test_sprint22.py` |
| Explicit add | `ShoppingApplication._add` → `CartService.add/_execute_once` → eligibility → SQL receipt | `test_cart.py`, `test_transaction_extended.py` |
| Ordinal selection | `SessionStore.mark_presented/resolve` checks the list acknowledged in the tab → exact command → list recheck before commit | `test_persistence.py`, `test_application.py` |
| Quantity/remove | Browser stable operation → `CartManagement.set_quantity` → fingerprint/locks → receipt | `test_transaction_extended.py`, `test_sprint22.py` |
| Interrupted query | `RequestRecovery.register` → stable operation → `instruction_status` | `test_sprint22.DurableRecoveryTests`, browser `recovery.spec.mjs` |
| Repeat and stop | `ShoppingApplication.repeat/cancel`, durable last response, active-turn fence, JS epoch | `test_audio.py`, `test_voice_delivery.py`, delayed-response browser tests |
| Speech | Browser capture/review → recognizer; verified response → synthesizer → bounded mono WAV | `test_providers.py`, real `SPEECH_WINDOWS_20261117.json`; physical tests remain manual |
| Tenant/auth | Signed customer/admin cookies; separate bearer integration credential | `test_http_foundation.py`, `test_admin.py`, `test_security_extended.py`, `test_sprint22.BoundaryContracts` |
| Full import/edit | `admin` export/edit/import → `ingestion.parse_import` → `Database.publish` | `test_dataset.py`, `test_admin.py`, browser `admin.spec.mjs` |
| Backup restore | Guarded runner-owned DB → pg_dump → separate restore target → readiness and state comparison | `test_restore.py` |
| Merchant SDK | BFF → `VoiceCartMerchantClient` → `merchant_api` → configured authority | `sdk/client.test.mjs`, strict `sdk/typecheck.mts` |
| Provider fallback | `composition.components` → policy gate/circuit → primary → optional local on transport error | `test_providers.py`; [dated intent comparison](../CLOUD_SETUP.md#november-27-follow-up-after-schema-and-storage-fixes) |

Interpret the tests carefully: scripted extraction and transport verify contracts,
not model accuracy. Fabricated catalogue fixtures verify deterministic commerce
rules, not actual merchant stock. Browser capture mocks verify UI state, not
physical-device speech. The real local speech smoke uses synthetic audio, not a
human microphone recording. Source/wheel runs execute the same suite twice; do
not add their counts together as distinct scenarios.
