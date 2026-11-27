# Component coverage and test ledger

Measured by the November 27 release gate (240 source methods and the same 240 installed-wheel methods). Coverage is source-run statement/branch execution, not complete scenario, security, device or requirements acceptance.

| Module | Statements hit / total | Branches hit / total | Remaining inference |
|---|---|---|---|
| `voicecart/__init__.py` | 0/0 | 0/0 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/__main__.py` | 2/2 | 0/0 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/admin.py` | 87/95 | 35/40 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/application.py` | 211/278 | 61/98 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/audio.py` | 569/627 | 150/198 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/browse.py` | 45/50 | 15/18 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/cart.py` | 219/237 | 53/68 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/cart_management.py` | 84/90 | 21/26 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/catalogue.py` | 126/138 | 77/90 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/cli.py` | 82/296 | 12/98 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/cloud.py` | 81/100 | 13/24 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/composition.py` | 38/50 | 8/14 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/contracts.py` | 24/24 | 0/0 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/database.py` | 169/175 | 36/42 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/dataset.py` | 72/88 | 22/28 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/domain.py` | 223/229 | 66/72 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/embeddings.py` | 52/57 | 13/18 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/events.py` | 20/22 | 2/4 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/http_security.py` | 61/66 | 15/18 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/ingestion.py` | 107/123 | 43/56 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/local_http.py` | 65/77 | 19/26 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/merchant.py` | 71/79 | 11/16 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/merchant_api.py` | 24/36 | 8/18 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/network.py` | 6/7 | 1/2 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/nlu.py` | 269/286 | 129/146 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/policy.py` | 67/97 | 6/16 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/private_files.py` | 9/10 | 1/2 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/ranking.py` | 23/23 | 6/6 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/request_recovery.py` | 52/52 | 11/12 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/search.py` | 70/76 | 15/22 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/server.py` | 180/255 | 44/80 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/sessions.py` | 119/128 | 21/28 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/settings.py` | 48/62 | 8/16 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/telemetry.py` | 48/48 | 9/10 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/voice.py` | 154/277 | 33/80 | Missing lines/branches remain visible in COVERAGE.json |
| `voicecart/web_api.py` | 134/190 | 51/86 | Missing lines/branches remain visible in COVERAGE.json |

Tests and feature traces: [walkthroughs](codebase/FEATURE_WALKTHROUGHS.md), [test cases](TEST_CASES.md). Source details: [coverage JSON](evidence/20261127_prepush/coverage/COVERAGE.json). Cloud transport mocks, actual provider calls, native audio and external merchant platforms are different evidence classes. New models/provider changes require rerunning the affected cases, not editing these numbers by hand.

Current test gaps: real cloud credentials/quality/latency and billing outcome; malformed/slow streaming provider edge cases; replica-wide admission/tenant fairness; target-size SQL oracle/recall; physical devices/NVDA/users; public TLS/proxy/credential rotation and deployment backup ownership. No absence-of-defects claim.