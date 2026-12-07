# VoiceCart

VoiceCart turns reviewed voice/text into grounded shopping requests and verified
cart actions. The reusable core adds hard eligibility, scoped minimum-price
claims, turn/list context, cancellation and original-ID recovery around a
merchant's existing services. It includes a browser interface, Python provider
contracts and a server-side JavaScript/TypeScript SDK.

Models propose intent; authoritative catalogue/cart facts decide what can happen.
The reference stack is PostgreSQL/pgvector, Ollama Qwen/MiniLM, Whisper and Piper.
Optional Groq intent and Deepgram speech can be selected independently with local
fallback. No checkout, payments, stock reservation or live external merchant
integration is claimed. Historical catalogue data never becomes current inventory.

## Run the main demo on Windows

Start Docker Desktop's Linux engine and run these commands from the checkout.
Python 3.11+ is required. The model and catalogue preparation commands can be skipped
once the pinned assets and expanded catalogue are already on disk.

```powershell
python -m venv .local/audit-venv
.\.local\audit-venv\Scripts\python.exe -m pip install -e '.[voice]' Pillow
.\.local\audit-venv\Scripts\python.exe scripts/provision_local.py
.\scripts\provision-ollama.ps1
.\.local\audit-venv\Scripts\python.exe -m scripts.prepare_storefront
.\.local\audit-venv\Scripts\python.exe -m scripts.demo
```

Open **http://127.0.0.1:8093**. The primary demo searches 2,000 image-backed
products across seven departments. Prices and stock are simulated and verified
by the demo's cart database. The catalogue, image files and cached embeddings
are built locally under `.local/expanded-storefront`.

For the nine-product fallback, run `python -m scripts.demo --fixtures` using
the same environment and open **http://127.0.0.1:8089**. Each preset gets its
own database and session cookie. See the [live demo runbook](docs/DEMO_RUNBOOK.md)
for the presentation sequence.

## Run the merchant reference stack

Use `.\scripts\start.ps1 -Profile local` after provisioning the local models.
Open http://localhost:8080. Startup creates no products. Import an owner-authorized
catalogue through Admin or the CLI. The private administrator token is in
`.secrets/admin_token`; open it locally, never paste it into an issue or chat.
Run provisioning/startup from the same Windows account so its private ACLs match.
`-Profile structured` runs without model configuration. `-Profile hybrid` layers
optional cloud services after privately creating the provider key files.
See [cloud setup](docs/CLOUD_SETUP.md) for provider selection and replacement
testing and [Docker setup](docs/DOCKER_SETUP.md) for service operations.

## Integrate with an existing merchant

Use `voicecart.contracts.StageProviders` and `composition.components` to replace
STT, TTS, intent, encoder, catalogue/source or authoritative cart stages. Merchant
implementations can read any existing database/API; core session/request state
still uses PostgreSQL. Inject trusted server objects, never shopper-supplied code.

The SDK belongs in the merchant server/BFF. Use an integration credential for
search/cart operations and a separate administrator credential for catalogue
publication. Keep stable operation IDs through timeouts. No secret belongs in a
public widget. See [contracts and examples](docs/MERCHANT_SDK.md).

## Documentation and acceptance

- [Codebase learning path](docs/codebase/START_HERE.md): architecture and source flows.
- [Current implementation status](docs/IMPLEMENTATION_STATUS.md): executed checks and open gates.
- [Implementation audit](docs/audit/IMPLEMENTATION_AUDIT.md): findings, remediation and measured performance.
- [Next steps and manual tests](IMPLEMENTATION_PLAN.md): sprint acceptance and owner tasks.
- [Testing guide](docs/TESTING_GUIDE.md): local verification, accessibility rehearsal and provider comparison.
- [API](docs/API.md), [security/privacy](docs/SECURITY_AND_PRIVACY.md), [policy facts](docs/POLICY_FACT_SHEET.md), [licensing](docs/LICENSING.md).

The current natural-language validator is English/INR focused. Structured APIs
support explicit currencies. No sub-1.5-second acoustic latency, production-scale
capacity, WCAG certification or cloud speedup is claimed without measurement.
Personal interview materials are generated in ignored `interview-preparation/`.
Earlier audit reports and committed lab artifacts are available in Git history.

## Verify

```powershell
.\.local\audit-venv\Scripts\python.exe -m pip install -e '.[dev]'
npm ci
$env:VOICECART_BROWSER_CHANNEL = 'chrome' # installed Chrome; unset for Playwright Chromium
.\.local\audit-venv\Scripts\python.exe scripts/verify.py --postgres --package --audit --coverage
.\.local\audit-venv\Scripts\python.exe -m scripts.run_browser
npm exec -- tsc --strict --noEmit --module nodenext --target es2022 sdk/typecheck.mts
npm audit --audit-level=low
```

Windows verification uses a runner-owned disposable Docker database, never the
owner DSN. Linux can select the same backend with `VOICECART_TEST_BACKEND=docker`.
The browser driver runs the SDK against its real HTTP service before cleanup.
Cloud transport tests are scripted; model, physical-device and representative-user
acceptance are separate. Test totals and source fingerprints belong to dated
`docs/evidence/` runs, including failed attempts, not to an undated headline.
