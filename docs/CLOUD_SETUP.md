# Add and validate the optional cloud path

These steps target this Windows checkout with Docker Desktop's Linux engine.
Local inference remains available. Saving a key does not establish that the
cloud model is accurate enough; promotion follows the comparison below.

## 1. Create provider accounts and keys

1. Open [Groq API keys](https://console.groq.com/keys), create a dedicated demo
   key, and check your account's model permissions and free limits. The configured
   intent model is `openai/gpt-oss-20b`, which supports strict JSON schema output.
2. Open [Deepgram](https://console.deepgram.com/), create a project/demo API key
   with permission to transcribe and synthesize, and check its available credit.
   The configured speech models are Nova-3 English and Aura-2 Thalia English.
3. Keep the demo within your eligible free allocation. Do not enable paid
   auto-top-up for this experiment. Account eligibility/balance and provider
   limits are authoritative; the repository does not guarantee free usage.

Official references checked 27 November 2026:
[Groq structured output](https://console.groq.com/docs/structured-outputs),
[Groq limits](https://console.groq.com/docs/rate-limits),
[Deepgram pricing](https://deepgram.com/pricing),
[Deepgram TTS parameters](https://developers.deepgram.com/reference/text-to-speech/speak-request).
Deepgram currently advertises a $200 starting credit without a card; confirm
eligibility in your own account. Requests here set `mip_opt_out=true`, which can
affect pricing and does not itself establish a complete provider retention policy.

## 2. Save keys privately

From a PowerShell terminal under your normal Windows account:

```powershell
Set-Location C:\Users\laksh\Dev\VoiceCart
notepad .secrets\groq_key
notepad .secrets\deepgram_key
```

Save only the matching key, one line in each file. No quotes, JSON or `KEY=` prefix.
Use UTF-8. The reader also accepts a UTF-8 byte-order mark from Windows editors.
Do not paste keys into chat or run commands that print file contents. These files
inherit the private `.secrets` directory permissions and are Git-ignored.

Check only file presence and Git exclusion:

```powershell
Test-Path .secrets\groq_key
Test-Path .secrets\deepgram_key
git check-ignore .secrets/groq_key .secrets/deepgram_key
```

If `.secrets` is missing in a fresh clone, run
`.\.local\audit-venv\Scripts\python.exe scripts/init_secrets.py` once after the
README's environment setup. Never rerun provisioning to replace an existing
database password or capability secret. Tell the developer when the files are
saved; credentials are not needed in the conversation.

## 3. Activate the normal Docker application

Start Docker Desktop and ensure local model provisioning is complete. A Docker
Desktop restart may leave the dedicated Ollama container stopped. Start that
existing local fallback service before the application:

```powershell
$docker = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
& $docker start voicecart-local-models
.\scripts\start.ps1 -Profile hybrid
```

If the named container does not exist, complete the README's explicit local
provisioning first. Starting an existing container does not download model weights.

Open **http://localhost:8080**. This layers `compose.yaml`, `compose.local.yaml`
and `compose.hybrid.yaml`: keys are mounted read-only into the backend; Groq is
preferred for intent and Deepgram for speech. Source facts/cart authority remain
unchanged. The normal catalogue is empty until an explicit authorized import.
The interface shows the hybrid profile and cloud speech disclosure. Configuration
flags are not proof that a provider accepted the key or that inference succeeded.

Return to local mode with:

```powershell
.\scripts\start.ps1 -Profile local
```

Do not remove volumes to change profiles. A transport timeout/rate-limit can use
local fallback within the remaining request deadline; a semantic rejection does
not try another model until one accepts it. The local 4B model is slow on this
host, so fallback may time out or require text/structured controls instead.

## 4. Optional disposable catalogue for the video

The normal application above and the labelled fixture demo are separate. For the
fixture demo, stop its previous foreground process with Ctrl+C in its terminal
before restarting it with these variables:

```powershell
$env:VOICECART_PROFILE = 'demo-hybrid'
$env:VOICECART_GROQ_KEY_FILE = (Resolve-Path .secrets\groq_key).Path
$env:VOICECART_DEEPGRAM_KEY_FILE = (Resolve-Path .secrets\deepgram_key).Path
$env:VOICECART_CLOUD_STT = '1'
$env:VOICECART_CLOUD_TTS = '1'
.\.local\audit-venv\Scripts\python.exe -m scripts.demo --fixtures
```

Open **http://127.0.0.1:8089**. These products are fabricated test facts, while
inference and SQL effects are real. Never present them as live merchant inventory.
For an independent-stage experiment, leave `VOICECART_CLOUD_STT` or
`VOICECART_CLOUD_TTS` at `0` to keep that speech stage local. The normal `hybrid`
launcher enables both speech stages; individual demo flags belong to this
foreground Python process, not an already running Docker container.

## 5. Comparison and promotion gate

Once keys are ready, run bounded local/cloud trials and preserve dated evidence:

| Comparison | Method | Replacement requirement |
|---|---|---|
| Intent quality | Same frozen 32-case bank and fresh critical-slot cases, current local 4B vs cloud primary; report provider-specific prompts/settings and unchanged case hash | Cloud exact-match and critical-slot results at least as good on the measured bank; zero forbidden/wrong-action proposals, with rejected/failed cases shown individually |
| Intent latency | First request separately, warm per-case timings, median and exploratory tails; cloud primary measured without fallback | Material reduction on comparable requests; errors/timeouts not removed from results |
| STT | Identical audio through local/cloud; preserve reference transcript, amount/SKU/quantity/negation errors and final-transcript timing | Critical words preserved at least as well; word-error rate alone cannot excuse an unsafe slot |
| TTS | Identical verified response text; measure first/full PCM and web playback separately, then human listening | Clear amounts/identifiers and no truncated or changed confirmation; faster synthesis alone is insufficient |
| Application/fallback | Real disposable SQL effects, lost replies, stop/repeat, cloud timeout/429 and local service outage | One authorized effect/receipt; no repeated write or semantic-rejection bypass |

Measure providers directly before testing combined fallback, so a local fallback
cannot hide cloud errors or inflate its accuracy. Compare against a fresh local
baseline, not only the earlier 26/32 or 103-second observations. Capture model,
case-bank, code/configuration identities, cold/warm conditions, request count,
failures and actual budget consumption. Do not tune on the frozen test bank.

Do not promote the cloud model on speed alone. If it fails the measured safety or
quality gate, keep it experimental/search-only or reject it. A small authored bank
cannot prove general equality across every language, accent or request; expand
testing when results are close or uncertain. Physical listening/device acceptance
is separate from automated/synthetic-audio checks.

The application's persistent caps apply per key identity per tenant database:
120 reservations/day per stage; Groq 200,000 conservative byte/output units;
STT 1,200 seconds; TTS 120,000 characters. Failures still consume reservations.
The fixture demo's database is disposable, so its local counters reset when that
database is replaced: they are not an account-wide spend ceiling. Preserve an
experiment ledger and use provider-side balance/limits across restarts and other
apps. The fixed small evaluation bank should fit a fresh allocation, but stop and
report a cap/429 rather than silently resetting the budget to complete a run.
