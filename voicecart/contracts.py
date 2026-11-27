"""Provider seams for merchant-owned services; implementations are trusted server code.

The core keeps session/request state in PostgreSQL. A merchant catalogue can read
any database/API without copying its product data into the reference catalogue.
"""

from dataclasses import dataclass
from typing import Any, Protocol

from voicecart.domain import SearchRequest, SearchResult
from voicecart.nlu import Intent, validate_interpretation


class ValidatedIntentProvider:
    """Connect an existing merchant LLM without giving its JSON action authority.

    The callback returns the same raw schema used by local/cloud extraction.
    VoiceCart, rather than the callback, checks literal evidence and hard slots.
    """

    def __init__(self, extract):
        self.extract = extract

    def interpret(self, transcript, vocabulary):
        return validate_interpretation(
            self.extract(transcript, vocabulary), transcript, vocabulary
        )


class IntentProvider(Protocol):
    def interpret(
        self, transcript: str, vocabulary: dict[str, dict[str, str]]
    ) -> Intent: ...


class SourceProvider(Protocol):
    def inspect(self) -> dict: ...
    def vocabulary(self) -> dict[str, dict[str, str]]: ...


class CatalogueProvider(Protocol):
    def search(
        self, request: SearchRequest, *, ranking_policy=None
    ) -> SearchResult: ...
    def lookup(self, identifier) -> tuple: ...


class CartProvider(Protocol):
    """An authoritative adapter must preserve original-ID receipts and uncertainty."""

    def pending(self, session_id: str) -> str | None: ...
    def prepare(self, command): ...
    def add(self, command, *, cancelled=None): ...
    def load_command(self, session_id: str, operation_id: str): ...
    def read_receipt(self, session_id: str, operation_id: str): ...


@dataclass
class StageProviders:
    """Override stages independently; None selects the configured reference stage.

    Supply a merchant adapter for browser/server SDK operations and a cart
    provider for natural-language actions when using external cart authority.
    Both must point at the same system of record, never silently mirror writes.
    """

    interpreter: IntentProvider | None = None
    source: SourceProvider | None = None
    catalogue: CatalogueProvider | None = None
    encoder: Any = None
    recognizer: Any = None
    synthesizer: Any = None
    cart: CartProvider | None = None
    merchant: Any = None
    sessions: Any = None
