# VoiceCart testing guide

See [verification status](IMPLEMENTATION_STATUS.md) for recorded results.

## 1. Run the automated gates

Run from the repository root in PowerShell with Docker Desktop's Linux engine
ready. Use the [README setup](../README.md) to create the venv and provision speech
and Ollama before the live voice tests. The automated gates can run without models
or provider keys.

```powershell
$vcPython = '.\.local\audit-venv\Scripts\python.exe'
$vcRun = Join-Path '.local\acceptance' (Get-Date -Format 'yyyyMMdd-HHmmss')
& $vcPython -m pip install -e '.[dev]'
npm.cmd ci
npx.cmd playwright install chromium
& $vcPython scripts/verify.py --postgres --package --audit --coverage --output-dir $vcRun
& $vcPython -m scripts.run_browser
npx.cmd tsc --strict --noEmit --module nodenext --target es2022 sdk/typecheck.mts
npm.cmd audit --audit-level=low
```

Run one command at a time and stop on a nonzero exit code. Inspect the first
failing `CHECK:` and its error above the final exit code. If using installed
Chrome, set `$env:VOICECART_BROWSER_CHANNEL = 'chrome'` before the browser command.
`scripts.run_browser` uses a temporary loopback port so the fixture demo can keep running.

`verify.py` checks the source, the installed wheel, real PostgreSQL integrations,
types, dependency advisories and coverage. `scripts.run_browser` runs Chromium and
Node SDK scenarios against real HTTP and a runner-owned database. It supplies a
scripted interpreter and simulated capture, so use the next section for production
model and device behavior. The database guard refuses an owner database. A run
with service tests skipped does not pass the full gate.

## 2. Rehearse real voice and cart behavior

Rehearse the [main demonstration](DEMO_RUNBOOK.md) on `127.0.0.1:8093` with
pinned local Whisper/Piper speech. The [Groq profile](CLOUD_SETUP.md#4-run-the-live-demo-with-groq-and-local-speech)
is available for a separate comparison. Use the lamps and numbered-add phrases
from the runbook. Then run the controlled nine-product cases below with
`python -m scripts.demo --fixtures` on `127.0.0.1:8089`. For a paired local-intent
run, stop the chosen demo with Ctrl+C, set `$env:VOICECART_PROFILE = 'core-local'`,
and launch it again. Qwen then uses the same catalogue and speech models.
Each launch starts a fresh disposable database. Keep the normal merchant stack
out of fault testing.

| Test in the browser | Pass condition |
|---|---|
| Open **Use VoiceCart** with the keyboard, start and end voice input, listen to the readback, then edit and replay the draft using **Read transcript aloud** or **Alt+R** | Focus moves to the editable transcript. Both versions are read aloud. Recording, playback, editing and discarding leave the cart unchanged. Try this with the screen hidden and NVDA running. |
| Run the keyboard path with **Alt+V**, **Alt+S** twice, **Ctrl+Enter**, **Alt+R**, **Alt+L**, **Alt+1**, **Enter**, **Alt+C**, then **Alt+R** | Hear and review the transcript and result list before each confirmation. Number focus alone leaves the cart unchanged. Enter adds the focused product once. In the cart, readback describes the verified items, quantities and subtotals. Try the same path with the visible buttons. |
| Find backpacks in VoiceCart and confirm the list. In separate reviewed recordings, say “Add the second product to the cart” and “Add the first product to the cart.” | Each command adds one unit of the corresponding confirmed offer. A missing, expired, or out-of-range reference adds nothing. If an add response is lost, use **Retry same operation** or **Stop and check request** before issuing another add. |
| In **Use VoiceCart**, enable **Speak responses** and submit the reviewed instruction `Add variant ID v-cheap` | Exactly one fixture backpack is added. Cart quantity is one. The on-screen receipt and meaningful spoken confirmation agree on item and quantity. |
| Repeat the response, reload, and reopen the cart | The confirmation remains truthful and the same cart still has quantity one. Replay with the original operation ID is covered by the automated HTTP/SDK suites. |
| Close VoiceCart and search `backpack` with currency INR and a maximum price of ₹500. Then combine department, colour, size, stock and sorting controls. | **Below** excludes the ₹500 fixture. **At most** includes it. The filters combine before pagination. Old results clear when each new search starts. **Clear filters** retains the search text. |
| Submit a negated instruction, an ambiguous choice, an invalid quantity of 0 or 100, or an unacknowledged result ordinal | No cart write. The UI asks for clarification or explains the supported recovery. |
| Stop during transcription, interpretation or playback. Deny microphone permission and try keyboard-only and NVDA navigation. | Stale results do not reappear. Stop does not reverse an already verified add. Typed search/cart remain usable and the user can understand the list and receipt. |
| Test unavailable cloud intent and unavailable local intent in a disposable run | The configured fallback or explicit recovery appears. Transport failure may use Qwen within the remaining deadline. An ambiguous instruction does not get retried through another model. |

Check a clean first launch, a normal restart, an actual microphone and speakers,
quiet and moderate-noise input, and the exact demo phrases. Use the
[manual acceptance matrix](../IMPLEMENTATION_PLAN.md#manual-acceptance-after-implementation)
for import, stale stock/price, uncertain writes, and merchant sandbox checks.
An incorrect or duplicate cart write, a false success receipt or a result that
silently drops an explicit filter blocks acceptance even if the turn was fast. A safe rejection
of a valid request is a functional miss to record separately.

## 3. Measure speed and compare providers

Use 20–30 matched pairs for a rehearsal comparison if the provider budget permits.
Keep the machine, browser, catalogue revision, audio, reviewed text and speech
settings fixed when comparing intent. Alternate which profile runs first across
the matched trials. Record the first turn after restart separately from warm
turns. Record actual provider use, including fallback, and keep failures,
timeouts, unexpected clarifications and missing audio in the denominator.

1. Use one recording that captures your voice, screen and speaker output on the
   same clock. Mark last speech, Stop/upload, visible transcript, reviewed submit,
   verified text/receipt and first meaningful audible words. Keep review time and
   the length of the spoken reply separate. A chime, speech button press or full
   WAV download cannot stand in for audible confirmation.
2. Use browser Network timings for `transcribe`, `query` and `speak`. Use app
   timings to divide `query` further into intent, lookup and cart verification.
   Network timings are useful for diagnosis without treating them as acoustic
   timings. Do not add parent and child spans that cover the same interval.
3. Compare raw STT before corrections using the same audio clips. Count wrong or
   missing IDs, amount/operator, quantity and negation. For intent, run the same
   reviewed text through each provider separately. Use the unchanged
   `tests/nlu_eval_v2.json` prompts plus fresh quantity and reference cases. The
   [local evaluator](NLU_EVALUATION_20261103.md#reproduce) supports the current
   Ollama service with `--url http://127.0.0.1:11434`. Compare exact matches and
   critical slots, record unexpected calls/writes, and retain the per-case data.
4. Save a row per attempt with profile/model, revision, expected/actual transcript
   and outcome, cart quantity/receipt, the timestamps above, and failure reason.
   Use authorized recordings or labelled fixtures. Report sample count, median
   and slowest successful turn, plus failure and target-pass counts over all
   attempts. This small rehearsal sample is not evidence for a production tail SLA.

The existing latency target is **less than 1.5 seconds from the end of speech to
the first meaningful audible response**. Report raw elapsed time as well as
the separate review interval. A transcript-to-text, submit-to-receipt or HTTP WAV
measurement answers a different question. In the November 28 Windows fixture run,
one cold voice add took 6.84 s and three warm adds took 4.12–4.33 s from PCM upload
to full WAV, with instant fixture review and pre-corrected IDs. This confirms the
software path and leaves acoustic acceptance open. For model promotion, require
at least baseline accuracy on the same bank and critical slots, zero wrong-action
proposals on the measured bank, and a material speed improvement. See the
[comparison gate and current benchmark](CLOUD_SETUP.md#5-comparison-and-promotion-gate).

## Engineering and release checks

The [feature walkthroughs](codebase/FEATURE_WALKTHROUGHS.md) map behavior to tests.
Run a focused Python test through `python -m scripts.run_tests` when working on a source change.
The automated gate covers publication rollback, stale offers, receipt replay and isolated backup restore.
For a real-model rehearsal, run `python -m scripts.demo --lexical --preflight` against the prepared expanded catalogue.
Use [the audit roadmap](audit/IMPLEMENTATION_AUDIT.md#sprint-roadmap) for scale measurements and public staging gates.
