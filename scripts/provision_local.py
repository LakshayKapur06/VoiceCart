"""Explicit, repeatable download of the reference speech files; never run at startup."""

import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / ".local" / "models"
ARTIFACTS = {
    "ggml-base.en.bin": (
        "https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base.en.bin",
        "a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002",
    ),
    "en_US-ljspeech-medium.onnx": (
        "https://huggingface.co/rhasspy/piper-voices/resolve/5041a7a49ae5b3a0f30e6837769eb03fdbb231bd/en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx",
        "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
    ),
    "en_US-ljspeech-medium.onnx.json": (
        "https://huggingface.co/rhasspy/piper-voices/resolve/5041a7a49ae5b3a0f30e6837769eb03fdbb231bd/en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx.json",
        "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
    ),
}


def main():
    DESTINATION.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in ARTIFACTS.items():
        target = DESTINATION / name
        if target.exists():
            if hashlib.file_digest(target.open("rb"), "sha256").hexdigest() != expected:
                raise RuntimeError(
                    f"Existing {name} has an unexpected hash; inspect it"
                )
        else:
            partial = target.with_suffix(target.suffix + ".partial")
            print("Downloading pinned", name, flush=True)
            with (
                urllib.request.urlopen(url, timeout=60) as response,
                partial.open("wb") as output,
            ):
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
            with partial.open("rb") as downloaded:
                actual = hashlib.file_digest(downloaded, "sha256").hexdigest()
            if actual != expected:
                raise RuntimeError(f"Hash mismatch for {name}; partial file preserved")
            partial.replace(target)
        print(
            json.dumps(
                {"file": name, "sha256": expected, "bytes": target.stat().st_size}
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
