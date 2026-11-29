# Live demonstration

## Main storefront

Provision the pinned models with the [README setup commands](../README.md) and
keep Docker Desktop running. From the checkout, use the Python environment
that has the VoiceCart and voice dependencies. Install Pillow with WebP support
for the one-time catalogue preparation.

```powershell
python -m scripts.prepare_storefront
python -m scripts.demo
```

Open **http://127.0.0.1:8093**. The default demo uses 2,000 products across
seven departments, with INR prices and stock simulated for the exercise.
Preparation saves the catalogue and optimized photos under
`.local/expanded-storefront`. Keep that directory for the presentation. The
launcher uses a fresh disposable database and reuses prepared MiniLM
embedding batches when the source text and encoder generation match.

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

If a response is interrupted, recover the original request from the displayed
controls before sending another add. If the provider rejects the search, show
the recovery message or use typed input. The [testing guide](TESTING_GUIDE.md)
covers rehearsal, interrupted adds and separate latency measurements.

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
