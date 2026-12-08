# Live demonstration

## Main storefront

Provision the pinned models with the [README setup commands](../README.md) and
keep Docker Desktop running. From the checkout, use the Python environment
that has VoiceCart and the voice and demo extras. The demo extra pins Pillow
with WebP support for catalogue preparation.

```powershell
python -m pip install -e '.[voice,demo]'
python -m scripts.prepare_storefront
python -m scripts.demo --preflight
python -m scripts.demo
```

Open **http://127.0.0.1:8093**. The default demo uses 2,000 products across
seven departments, with INR prices and stock simulated for the exercise.
Preparation saves the catalogue and optimized photos under
`.local/expanded-storefront`. Keep that directory for the presentation. The
launcher uses a fresh disposable database and reuses prepared MiniLM
embedding batches when the source text and encoder generation match.
Preflight uses synthetic audio with local Whisper and Piper, confirms a result
list, verifies the second item and replays the original add once. It exits after
the check without starting the storefront or spending cloud credits. The demo
can recognize a known category, supported attributes, one optional INR cap
and a short use case such as “Find lamps under ₹2,500 for a small desk”
without a language-model call. The use case ranks eligible offers through
lexical search and optional embeddings. Broader requests still use the
configured interpreter.
The physical microphone, speaker and screen-reader rehearsal is separate.
Use `python -m scripts.demo --lexical` to start without Ollama embeddings. A
failed embedding preparation also falls back to lexical browsing. Catalogue
filters and exact add buttons remain available with that profile.

The product metadata and photos are from
[Amazon Berkeley Objects](https://amazon-berkeley-objects.s3.amazonaws.com/index.html)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). VoiceCart selected
the listings and resized the photos. The storefront footer credits the source
and contributors.

Use the [Groq rehearsal setup](CLOUD_SETUP.md#4-run-the-live-demo-with-groq-and-local-speech)
to run cloud intent with local Whisper and Piper. Verify that the laptop can
reach the configured provider and that microphone permissions and output are
working before presenting. The launcher uses local intent when the hybrid
profile is unset.

## Demonstration sequence

1. Briefly open a department and apply a price filter to show the ordinary storefront.
2. Open **Use VoiceCart** or press **Alt+V**. Record **“Find lamps under ₹2,500.”**
3. End recording, listen to the draft, correct it if needed, and submit with **Ctrl+Enter**.
4. Read the results and choose **Confirm list** or press **Alt+L**.
5. Choose **Continue with VoiceCart** next to the results and record **“Add the second product to the cart.”**
6. Review and submit the new transcript. Open the cart with **Alt+C** and choose
   **Read cart aloud** or press **Alt+R**. Point out the verified item, quantity,
   and simulated price.

If an INR budget draft says “rubies,” the review panel offers **Change rubies to
rupees**. Check the amount and corrected text, then submit. The correction button
only edits the draft. An unchanged ambiguous budget asks for clarification.

If a response is interrupted, check the original request using the displayed
controls before sending another add. The numbered request uses the list this tab
confirmed. If VoiceCart cannot interpret a request, choose **Use catalogue search**,
apply the filters manually, then use the product's own **Add to cart** button.
Typing into VoiceCart uses the same assistant pipeline as spoken input. The [testing guide](TESTING_GUIDE.md)
covers rehearsal, interrupted adds and separate latency measurements.

Try “goggles for summer” to see how the assistant handles ambiguous eyewear.
The prepared expanded catalogue has no eyewear category, so the demo explains
that gap. When the active catalogue supplies supported eyewear categories,
VoiceCart names the choices. Select a button or submit its label by voice or
text in the same tab to keep the original price limit and use case.

## Compact fallback

```powershell
python -m scripts.demo --fixtures
```

Open **http://127.0.0.1:8089**. This preset uses nine sample products and
the same voice and cart workflow. It has its own database and browser
session. Rehearse “Find black backpacks under ₹2,000” and the known exact
variant request `Add variant ID v-cheap`. Use `--port` to launch on a different
free loopback port. Ctrl+C stops the chosen demo process and its disposable
database.
