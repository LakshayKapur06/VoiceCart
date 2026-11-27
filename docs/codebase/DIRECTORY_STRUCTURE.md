# Directory guide

| Location | Responsibility | Change here when |
|---|---|---|
| `voicecart/cli.py`, `__main__.py` | Console/admin commands | Adding a CLI flow |
| `server.py`, `web_api.py`, `admin.py`, `merchant_api.py` | HTTP routing, roles, serialization | Changing an API boundary |
| `composition.py`, `contracts.py`, `settings.py` | Stage selection and configuration | Integrating a merchant provider |
| `nlu.py`, `cloud.py`, `local_http.py`, `policy.py` | Intent, transport, budgets, admission/deadlines | Changing model behavior |
| `domain.py`, `catalogue.py`, `ranking.py`, `search.py`, `browse.py` | Facts, eligibility, retrieval and claim scope | Changing matching/ranking |
| `database.py`, `ingestion.py`, `embeddings.py`, `dataset.py` | Storage, publication, generation identity, import | Changing catalogue ownership/data |
| `application.py`, `sessions.py`, `request_recovery.py` | Turn orchestration and durable presentation | Changing assistant state/recovery |
| `cart.py`, `cart_management.py`, `merchant.py` | Authoritative mutations and receipts | Changing a write or merchant contract |
| `audio.py`, `voice.py` | Audio formats, controller and actual speech | Changing capture/playback |
| `events.py`, `telemetry.py` | Minimal events and numeric timings | Adding observability |
| `http_security.py`, `network.py`, `private_files.py` | Capabilities, limits, destination/ACL boundaries | Changing security policy |
| `web/` | Semantic HTML, CSS and plain browser JS | Changing shopper/admin UI |
| `migrations/` | Ordered, checksum-checked schema | Adding durable state |
| `sdk/` | Server JS client, TS declarations, conformance test | Integrating a merchant BFF |
| `tests/` | Unit, isolated SQL/HTTP, browser, manual model tests | Reproducing a behavior |
| `scripts/` | Provisioning, disposable verification, evidence, explicit demo | Running a local workflow |
| `docs/evidence/` | Dated measured results, including failed attempts | Assessing a claim |
| `.local/`, `.secrets/` | Ignored assets, environments and secrets | Local provisioning only |
| `interview-preparation/` | Ignored personal interview material | Preparing an explanation |

Generated packages, dependency trees, model blobs, recordings and personal notes
are intentionally excluded from the shipped source map. The module reference
covers first-party Python; dynamic adapter callbacks require deployment-specific
documentation in the merchant implementation.
