# VoiceCart

**A voice shopping assistant with catalogue-backed search and verified cart actions.**

Browse the storefront with filters, or ask **“Find lamps under ₹2,500”** by voice or text. Review the results, then say **“Add the second item to my cart.”** VoiceCart checks the selected offer and can read the verified cart aloud.

[![Verify VoiceCart](https://github.com/LakshayKapur06/VoiceCart/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/LakshayKapur06/VoiceCart/actions/workflows/verify.yml)

[Try the demo](#run-the-demo) · [See how it works](#how-it-works) · [Integrate with a storefront](#merchant-integration) · [Review the evidence](#verification)

![VoiceCart storefront showing the voice assistant entry point, seven shopping departments, catalogue filters, and 2,000 matching products](docs/media/voicecart-storefront.png)

*The private demo includes 2,000 products across seven departments with simulated INR prices and stock. Product data and photos by Amazon.com and the Amazon Berkeley Objects contributors. VoiceCart selected the listings and resized the photos. [Source and credits](https://amazon-berkeley-objects.s3.amazonaws.com/index.html#attribution) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)*

## How it works

The engineering challenge is turning an ambiguous phrase like **“the second item”** into a safe, repeatable write. VoiceCart ties that phrase to the list the shopper confirmed, then checks whether the offer is still valid. If the connection drops after the write, the shopper can recover the outcome with the original request ID. [Cart implementation](voicecart/cart.py) · [Browser recovery tests](tests/browser/recovery.spec.mjs)

```mermaid
flowchart LR
    Input["Speak or type"] --> Review["Review and submit"]
    Review --> Intent["Interpret and validate intent"]
    Intent -->|Search| Catalogue["Find eligible catalogue offers"]
    Catalogue --> List["Review and confirm results"]
    List -->|Follow-up request| Input
    Intent -->|Add| Cart["Check confirmed selection and current offer"]
    Cart --> Receipt["Commit and return receipt"]
```

| Engineering decision | What VoiceCart does |
| --- | --- |
| **Keep prices and stock authoritative** | The model proposes intent. Schema validation and deterministic rules govern eligibility and cart writes. A stale or unknown price stays explicit, and an unverifiable offer cannot be added. [Intent validation](voicecart/nlu.py) · [Cart checks](voicecart/cart.py) |
| **Match retrieval to the request** | Exact IDs and structured filters take a direct route. Broader discovery ranks eligible products using keyword evidence from PostgreSQL and optional pgvector cosine similarity, with lexical fallback. [Retrieval implementation](voicecart/search.py) |
| **Make catalogue changes and retries predictable** | Catalogue imports record source provenance and publish atomically under a revision. Replaying the same add with its original request ID in the same session returns the stored receipt without a second write. [Catalogue publication](voicecart/database.py) · [Cart tests](tests/test_cart.py) |

## Run the demo

On Windows, start Docker Desktop’s Linux engine and run from the repository root with Python 3.11+. The provisioning and catalogue preparation steps can be skipped once those assets are on disk.

```powershell
python -m venv .local/audit-venv
.\.local\audit-venv\Scripts\python.exe -m pip install -e '.[voice,demo]'
.\.local\audit-venv\Scripts\python.exe scripts/provision_local.py
.\scripts\provision-ollama.ps1
.\.local\audit-venv\Scripts\python.exe -m scripts.prepare_storefront
.\.local\audit-venv\Scripts\python.exe -m scripts.demo
```

Open **[127.0.0.1:8093](http://127.0.0.1:8093)** and try the complete flow with speech or typed input.

1. Press <kbd>Alt</kbd> + <kbd>V</kbd> to open VoiceCart. Ask for lamps under ₹2,500. Listen to or edit the draft, then submit with <kbd>Ctrl</kbd> + <kbd>Enter</kbd>.
2. Confirm the product list with <kbd>Alt</kbd> + <kbd>L</kbd>. Select **Continue with VoiceCart** alongside the results and ask to add the second item. Review and submit the follow-up.
3. Open the cart with <kbd>Alt</kbd> + <kbd>C</kbd> and read it aloud with <kbd>Alt</kbd> + <kbd>R</kbd>.

Run `python -m scripts.demo --lexical` in the same environment to skip embeddings, or `python -m scripts.demo --fixtures` for the nine-product fallback on port `8089`. The expanded catalogue and optimized photos live under `.local/expanded-storefront`. [Live demo runbook](docs/DEMO_RUNBOOK.md)

## Merchant integration

The browser demo and merchant reference stack share the same catalogue and cart safeguards. Server-side adapters let a merchant swap speech recognition, speech synthesis, intent, embeddings, catalogue sources, or cart services independently. The reference stack uses PostgreSQL with pgvector, Ollama Qwen and MiniLM, Whisper, and Piper. Groq intent and Deepgram speech are optional, with local fallback. [Provider contracts](voicecart/contracts.py) · [Cloud setup](docs/CLOUD_SETUP.md)

Keep the JavaScript/TypeScript SDK on the merchant server, with separate integration and catalogue administration credentials. The merchant can use its own source data and cart API while PostgreSQL retains VoiceCart’s core session and request state. The private reference integration covers discovery and verified cart actions through the point before checkout. [SDK guide](docs/MERCHANT_SDK.md) · [API](docs/API.md) · [Security and privacy](docs/SECURITY_AND_PRIVACY.md)

Start the reference stack with `.\scripts\start.ps1 -Profile structured`, or `-Profile local` after provisioning the models. Open **[localhost:8080](http://localhost:8080)** and publish an authorized catalogue through Admin or the CLI. [Docker setup](docs/DOCKER_SETUP.md)

## Verification

The documented verification run passed **264 Python tests** against source and the installed wheel, **19 Chromium tests**, and **5 SDK tests**. The expanded browser suite covers finding products, confirming the list, and adding the selected offer. [Implementation status](docs/IMPLEMENTATION_STATUS.md) · [Expanded browser test](tests/browser/expanded.spec.mjs)

Across three structured demo trials on the local 2,000-product catalogue, reviewed query submissions returned results in **0.44–1.27 s**, and numbered adds returned a receipt in **0.29–0.87 s**. Those are HTTP timings for individual stages. Speech processing, shopper review, and broader descriptive requests have separate results in the audit. [Measured performance and limitations](docs/audit/IMPLEMENTATION_AUDIT.md#follow-up-on-demo-and-release-checks)

<details>
<summary>Run the automated checks</summary>

```powershell
.\.local\audit-venv\Scripts\python.exe -m pip install -e '.[dev]'
npm ci
$env:VOICECART_BROWSER_CHANNEL = 'chrome' # use installed Chrome, or install Playwright Chromium and unset this
.\.local\audit-venv\Scripts\python.exe scripts/verify.py --postgres --package --audit --coverage
.\.local\audit-venv\Scripts\python.exe -m scripts.run_browser
npm exec -- tsc --strict --noEmit --module nodenext --target es2022 sdk/typecheck.mts
npm audit --audit-level=low
```

Windows verification uses a disposable Docker PostgreSQL database. Linux can opt into the same test backend with `VOICECART_TEST_BACKEND=docker`. [Testing guide](docs/TESTING_GUIDE.md) · [Dated evidence](docs/evidence/README.md)

</details>

## Explore the repository

- **Understand the system.** [Codebase walkthrough](docs/codebase/START_HERE.md) · [Architecture](docs/ARCHITECTURE.md) · [Catalogue and data provenance](docs/DATASET_AND_CATALOGUE.md)
- **Review readiness.** [Implementation audit](docs/audit/IMPLEMENTATION_AUDIT.md) · [Implementation plan and manual acceptance](IMPLEMENTATION_PLAN.md) · [Licensing](docs/LICENSING.md)
