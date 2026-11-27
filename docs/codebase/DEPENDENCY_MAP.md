# Dependencies and replacement boundaries

`domain` has the shared typed facts. `catalogue` applies eligibility.
`ranking` only reorders qualified matches. `database` persists domain objects;
`search` combines snapshot facts, lexical evidence and optional dense scores.
`cart` depends on the database/session/domain boundary and verifies facts again
inside the write transaction. `application` orchestrates these components.
`composition` chooses concrete providers; `server` and `cli` depend on composition.
Avoid making domain rules import HTTP handlers or provider credentials.

| Dependency | Actual use | Failure / alternative |
|---|---|---|
| Python 3.11+ / standard library HTTP | App, CLI, bounded threaded server | Reference server; maintained reverse proxy/TLS required for public use |
| psycopg 3.3.6 | Parameterized PostgreSQL transactions | Database outage becomes uncertainty; never imply rollback from a lost reply |
| PostgreSQL 16 + pgvector 0.8.1 (Compose pin) | Truth, receipts, lexical vectors and optional dense vectors | External product DB via source/catalogue adapters; core session PG remains |
| Ollama | Pinned Qwen JSON extraction, MiniLM encode | Optional Groq intent; existing merchant LLM via `ValidatedIntentProvider` |
| pywhispercpp 1.5.1 | Local English PCM transcription | Optional Deepgram or merchant `transcribe` provider |
| piper-tts 1.8.0 / ONNX Runtime | Local speech generation | Optional Deepgram or merchant `synthesize` provider; licensing differs |
| sounddevice 0.5.6 | CLI audio devices | Browser Web Audio capture is separate |
| Playwright / axe | Real-browser interaction and automated a11y checks | Human assistive-technology testing still required |
| Ruff, mypy, Bandit, coverage, pip-audit | Engineering checks | A scan/coverage number is not proof of correctness or security |

`StageProviders` supports interpreter, source, catalogue, encoder, recognizer,
synthesizer, cart, merchant and sessions overrides. Supply cart and merchant
adapters together for external browser authority. Never mirror an external cart
write into the local cart. Convert provider responses into the canonical domain,
PCM and receipt contracts. See [merchant integration](../MERCHANT_SDK.md).

Static imports are only part of the map: lazy speech factories, structural
Protocols, injected callbacks, HTTP endpoints and CLI subcommands create runtime
edges. The symbol inventory does not claim to enumerate every dynamic caller.
