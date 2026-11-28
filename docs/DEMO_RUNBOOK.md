# Record a credible technical demo

For the exact Windows key-file and activation steps, use
[CLOUD_SETUP.md](CLOUD_SETUP.md). Its comparison gate is required before treating
any cloud stage as an accepted replacement.

Use 1440×1000 or similar desktop capture, an English request, visible text and
the cart receipt. The interface keeps controls/results together. A short video
should explain one useful workflow and one failure guarantee, not hide long
latency behind fabricated timing labels. Do not claim the <1.5-second acoustic
target is met. The new Windows speech sample is slower than earlier M1 evidence.

## Prepare

1. Provision pinned fallback models with the README commands. Reuse downloads;
   model startup never fetches weights itself. Check Docker and enough free RAM.
2. Choose data: import an authorized current merchant snapshot for real offers,
   or run `python -m scripts.demo --fixtures` for explicitly fabricated products
   in a disposable labelled catalogue. The normal Compose database stays separate.
3. For faster candidates, create eligible free accounts yourself, then privately
   save `.secrets/groq_key` and `.secrets/deepgram_key` as plain key-only files.
   Never paste values into chat, source, URLs, logs or a browser bundle.
4. Start `scripts/start.ps1 -Profile hybrid` for the normal stack. For the disposable
   fixture demo, set `VOICECART_PROFILE=demo-hybrid`, file-path variables
   `VOICECART_GROQ_KEY_FILE`/`VOICECART_DEEPGRAM_KEY_FILE`, and optionally
   `VOICECART_CLOUD_STT=1` / `VOICECART_CLOUD_TTS=1` before starting it. Each stage
   is independently optional; local text/cart remain available.
5. Warm the selected models with two harmless searches, then measure cold and
   warm runs separately. Rehearse the exact facts/variants you will show.

## Suggested 90–120 second recording

- Explain: “I built an orchestration layer that keeps model suggestions separate
  from merchant facts and makes interrupted cart actions recoverable.”
- Show the selected local/hybrid profile and labelled catalogue source.
- Record a bounded request, review/correct the transcript, then submit. Try
  “Find a black backpack under 2000 rupees.” Read the complete results.
- Acknowledge the list; select an item or explicitly request
  “Find the cheapest black backpack under 2000 rupees and add it to my cart.”
- Show the verified cart/receipt. Repeat the response and confirm quantity stays
  unchanged. Explain that a receipt proves the local cart write, not a purchase.
- Briefly show the stage interface/composition and one lost-response regression.
  Explain the original request ID prevents replacement adds after uncertainty.

The scripted browser test is engineering evidence, not a live model demo. Label
fixtures and any synthetic input. If inference rejects a sentence, explain the
safe rejection; do not silently substitute a scripted successful model response.
Edit pauses for pacing only if clearly presented as an edited demonstration.

## Faster services and credit control

Checked 17 November 2026 against official pages:

| Stage | Implemented candidate | Why consider it / remaining check |
|---|---|---|
| Intent | Groq `openai/gpt-oss-20b`, strict structured extraction | Offloads the dominant historical Qwen stage; run the frozen quality bank before promotion |
| STT | Deepgram Nova-3, English prerecorded PCM | Avoids CPU ASR; measure final transcript latency and amount/SKU accuracy |
| TTS | Deepgram Aura-2 `thalia-en` | Avoids local CPU synthesis; measure whole-WAV and audible onset separately |
| Embeddings | Keep pinned local MiniLM for the compact demo | Publication is offline; don't add another cloud dependency without query-time evidence |
| No-credit path | All-local stages and structured text controls | Works without provider keys; slower inference is an explicit tradeoff |

Groq's published free limits for this model are 30 RPM, 1,000 RPD, 8,000 TPM and
200,000 TPD; the account dashboard is authoritative. The adapter reserves UTF-8
request bytes plus 1024 output units, capped at 200,000 units and 120 requests per
day. This intentionally overestimates tokens and can stop after only tens of
turns. It does not promise 120 successful turns or enforce a token-per-minute
window. Pace rehearsals, keep prompts short, and respect provider 429s.

Deepgram advertises a $200 starting credit with no card required. Eligibility and
available balance must be checked in your account. The app caps STT at 1,200
seconds/day and TTS at 120,000 characters/day, each at most 120 reservations.
With 10-second input and 500-character replies, 30 rehearsals consume about
5 minutes STT and 15,000 TTS characters, well below these local caps. Compare
that usage with your provider's current rate, including model-improvement opt-out
pricing. No provider charge or account eligibility is guaranteed here.

Reservations survive backend restart, are scoped by key identity and tenant DB,
and remain consumed on failure because billing outcome may be unknown. Shared
keys across separate tenant databases or other apps are not globally capped by
this service. Use dedicated demo keys and account-side limits, disable paid
auto-top-up if available, then stop when the console balance is insufficient.
Cloud stages do not retry commerce or fall back to a different cart authority.

Sources: [Groq limits](https://console.groq.com/docs/rate-limits),
[structured output](https://console.groq.com/docs/structured-outputs),
[Deepgram pricing](https://deepgram.com/pricing),
[STT request contract](https://developers.deepgram.com/reference/speech-to-text/listen-pre-recorded),
[TTS contract](https://developers.deepgram.com/reference/text-to-speech/speak-request).

## Latency evidence still needed

Run paired local/hybrid trials on identical reviewed requests, same machine/network
and catalogue: first cold turn, warm turns, errors and timeouts; record sample size,
model/profile and stage spans. Report end-of-speech → final transcript, intent,
catalogue/cart, full synthesis, first browser playback and first meaningful audible
confirmation. Review dwell time is separately reported. Do not sum overlapping
trace spans. A device recording is required to assess acoustic onset and echo.
