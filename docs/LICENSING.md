# Artifact provenance and licensing register

This register records artifact provenance and distribution decisions. The original
dependency inspection was on 2 November 2026. The repository includes the compact
demo's generated photographs. Selected Amazon Berkeley Objects files are prepared
locally for the expanded demo. Model weights, voice binaries, raw historical
catalogue records and recordings are stored outside the published checkout. The
project owner has not selected a project licence.

| Artifact | Verified identity / declared terms | Distribution decision |
|---|---|---|
| NLU Qwen3-4B-Instruct-2507 Q4_K_M | Pinned Ollama manifest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0; local /api/show declares Apache-2.0; [checkpoint](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Preserve applicable notices; exact quantized runtime/package inventory still matters. Not bundled. |
| MiniLM encoder | all-minilm:latest pinned digest 1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef; local artifact declares Apache-2.0; 384 dimensions | Derived preprocessing/generation is separately versioned; not bundled. |
| Whisper / pywhispercpp | pywhispercpp 1.5.1 declares MIT; base.en SHA a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002; [wrapper license](https://github.com/absadiki/pywhispercpp/blob/main/LICENSE), source revision in README | Keep model/runtime notices; English CPU profile only. Not bundled. |
| Piper runtime | Installed piper-tts 1.8.0 declares GPL-3.0-or-later; continuing [OHF COPYING](https://github.com/OHF-Voice/piper1-gpl/blob/main/COPYING) | GPL obligations are distinct from voice/dataset rights. Owner must select compatible distribution/source/notice approach before shipping. |
| LJ Speech medium voice | Exact voice/config hashes and pinned source revision in README; [pinned model card](https://huggingface.co/rhasspy/piper-voices/blob/5041a7a49ae5b3a0f30e6837769eb03fdbb231bd/en/en_US/ljspeech/medium/MODEL_CARD) declares LJ dataset public domain, en_US 22050 Hz | Dataset declaration is not blanket runtime/dependency redistribution clearance. Exact card source/hash recorded; no voice binaries shipped. |
| Hindi Pratham / other voices | Not selected, tested or distributed in this continuation; earlier Pratham dataset terms appeared noncommercial | No commercial/Hindi acceptance inferred; verify exact prospective artifact/terms first. |
| Amazon Reviews 2023 metadata | Official repository revision 2b6d039ed471f2ba5fd2acb718bf33b0a7e5598e, Appliances bounded extract, per-record source/hash retained; [official source](https://amazon-reviews-2023.github.io/) | No explicit dataset-wide redistribution license found in official site/card. Private requested research extract only; redistribution/commercial clearance remains blocked on owner verification. Attribute Hou et al., 2024, arXiv:2403.03952. |
| Amazon Berkeley Objects | [Dataset registry](https://registry.opendata.aws/amazon-berkeley-objects/) and [attribution and source documentation](https://amazon-berkeley-objects.s3.amazonaws.com/index.html#attribution) declare CC BY 4.0 for the released assets. | The primary demo selects listings and locally generates resized WebP photos. The storefront credits Amazon.com and the dataset contributors, links to CC BY 4.0, and discloses the modifications. Offer prices and stock are simulated by VoiceCart. |
| Historical Amazon Reviews image URLs | The browser can load original image URLs with no referrer and a host restriction | Historical source images are opt-in. This disclosure applies to the historical catalogue. |
| psycopg | Installed 3.3.6 declares LGPL-3.0-only; binary/libpq dependencies have their own notices | Preserve required notices and review actual binary distribution, not just Python wrapper license. |
| sounddevice / ONNX Runtime | Installed 0.5.6 MIT / 1.31.1 MIT declarations | PortAudio/native/voice transitive dependencies need their own inventory when shipped. |
| Browser verification tools | Playwright 1.64.1 Apache-2.0; axe-core/@axe-core/playwright 4.14.0 MPL-2.0; TypeScript 7.0.2 declaration in installed package | Development-only tools; not customer runtime dependencies or conformance certification. |

[evidence/DEPENDENCY_LICENSES_20261102.json](evidence/DEPENDENCY_LICENSES_20261102.json) inventories actual installed Python names/versions/declarations, including development extras and local model declarations. package-lock.json pins Node verification dependencies; their own installed LICENSE/notices remain the source for distribution. Generated inventory metadata is not a substitute for checking bundled native code, changed versions, optional models or an operator's intended use.

The Docker application image installs the core package, not voice/model weights. Images/base OS also carry licenses/notices and require maintained patch review. Digest pinning supports reproducibility, not automatic security/rights clearance. A managed/self-hosted architecture description does not grant dataset rights or mean that a commercial managed service has been deployed.
