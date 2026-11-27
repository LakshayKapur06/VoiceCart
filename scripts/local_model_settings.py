"""Reference files and generation identity shared by the local demo and smoke."""

from scripts.provision_local import ARTIFACTS, DESTINATION
from voicecart.embeddings import EncoderSpec
from voicecart.settings import Settings
from voicecart.voice import FileArtifact


def local_settings(dsn):
    def artifact(name):
        return FileArtifact(DESTINATION / name, ARTIFACTS[name][1])

    return Settings(
        dsn,
        nlu_model="qwen3:4b-instruct-2507-q4_K_M",
        nlu_digest="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0",
        encoder=EncoderSpec(
            "all-minilm:latest",
            "1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef",
            384,
            serializer="metadata-prefix-256utf8bytes-v1",
        ),
        asr=artifact("ggml-base.en.bin"),
        voice=artifact("en_US-ljspeech-medium.onnx"),
        voice_config=artifact("en_US-ljspeech-medium.onnx.json"),
        timeout_seconds=120,
    )
