# Project overview

VoiceCart is a shopping-assistant orchestration layer with an optional browser
experience and server SDK. It turns reviewed speech or text into structured
requests, grounds those requests in catalogue facts, and confirms cart changes
only from authoritative receipts. A merchant may retain existing speech, intent,
embedding, catalogue and cart services through trusted server-side adapters.

The reusable value is the boundary between probabilistic suggestions and
commerce: evidence-backed interpretation, hard eligibility, scoped minimum-price
claims, list/turn context, cancellation, and recovery with the original operation
identity. Replacing every model does not remove these responsibilities.

Implemented reference flow: browser PCM → reviewed transcript → validated intent
→ PostgreSQL catalogue/search → current price/stock checks → transactional local
cart → immutable receipt → text/optional speech. The local cart does not reserve
inventory, charge a customer or implement checkout. Historical imported metadata
supports discovery; it is not live stock.

`core-local` uses pinned Ollama/Qwen, optional MiniLM, Whisper and Piper.
`demo-hybrid` can independently prefer Groq intent and Deepgram speech, with local
fallback on transport failure. Semantic ambiguity is rejected rather than
retried across models. Structured controls work without language inference.

The current natural-language validator is English/INR focused. Structured APIs
carry explicit currencies and integer minor units. This is an integration
architecture, not a claim that arbitrary website platforms, languages, legal
markets or hosted databases have passed end-to-end acceptance. PostgreSQL is
still required for core request/session state even with an external catalogue.

Users: merchant developers, operators, shoppers who prefer speech/text and the
project owner demonstrating engineering. No production adoption, universal
accessibility certification or sub-1.5-second voice result is claimed.
