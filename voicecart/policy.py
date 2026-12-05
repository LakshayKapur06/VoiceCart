"""Bounded model admission and a shared request deadline; commerce is never retried here."""

import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar

from voicecart.local_http import LocalServiceError
from voicecart.telemetry import span

_deadline: ContextVar[float | None] = ContextVar("voicecart_deadline", default=None)


def remaining(default=30.0):
    end = _deadline.get()
    value = default if end is None else min(default, end - time.monotonic())
    if value <= 0:
        raise TimeoutError("Turn deadline elapsed")
    return value


@contextmanager
def turn_deadline(seconds):
    previous = _deadline.get()
    end = time.monotonic() + seconds
    token = _deadline.set(min(end, previous) if previous is not None else end)
    try:
        yield
    finally:
        _deadline.reset(token)


@contextmanager
def provider_budget(has_fallback):
    if not has_fallback:
        yield
        return
    # Reserve the rest of the parent deadline for a fallback. Any operation
    # that honors remaining() must yield control within this primary budget.
    with turn_deadline(min(8.0, remaining() / 2)):
        yield
        remaining()


class StageGate:
    def __init__(self, name, parallel=1):
        self.name = name
        self.slots = threading.BoundedSemaphore(parallel)

    @contextmanager
    def enter(self):
        # Reject a saturated model promptly; do not let its waiters occupy every
        # HTTP worker needed for stop, cart reads and receipt reconciliation.
        with span(self.name + ".queue"):
            acquired = self.slots.acquire(timeout=min(0.05, remaining()))
        if not acquired:
            raise LocalServiceError("Model busy; use text or retry later")
        try:
            with span(self.name):
                yield
                remaining()
        finally:
            self.slots.release()


class FallbackInterpreter:
    def __init__(self, primary, fallback=None):
        self.primary, self.fallback = primary, fallback
        self.gate = StageGate("intent")
        self.circuit = Circuit()

    def interpret(self, transcript, vocabulary):
        with self.gate.enter():
            try:
                with provider_budget(self.fallback is not None):
                    return self.circuit.call(
                        lambda: self.primary.interpret(transcript, vocabulary)
                    )
            except (LocalServiceError, TimeoutError):
                # A semantic rejection is not an outage: do not shop around for
                # another model until an ambiguous instruction becomes accepted.
                if self.fallback is None:
                    raise
                remaining()
                return self.fallback.interpret(transcript, vocabulary)


class SpeechStage:
    def __init__(self, primary, fallback=None, *, kind):
        self.primary, self.fallback, self.kind = primary, fallback, kind
        self.gate = StageGate(kind)
        self.circuit = Circuit()

    def transcribe(self, pcm, turn, *, cancelled=None):
        with self.gate.enter():
            try:
                with provider_budget(self.fallback is not None):
                    return self.circuit.call(
                        lambda: self.primary.transcribe(pcm, turn, cancelled=cancelled)
                    )
            except (LocalServiceError, TimeoutError):
                if self.fallback is None or (cancelled and cancelled.is_set()):
                    raise
                remaining()
                return self.fallback.transcribe(pcm, turn, cancelled=cancelled)

    def synthesize(self, text):
        with self.gate.enter():
            emitted = False
            try:
                with provider_budget(self.fallback is not None):
                    for chunk in self.primary.synthesize(text):
                        remaining()
                        emitted = True
                        yield chunk
            except (LocalServiceError, TimeoutError):
                # Never mix voices/PCM formats after part of a response escaped.
                if emitted or self.fallback is None:
                    raise
                remaining()
                yield from self.fallback.synthesize(text)


class Circuit:
    """After repeated outages, stop hammering a provider for a short cooldown."""

    def __init__(self, *, failures=3, cooldown=30):
        self.threshold, self.cooldown = failures, cooldown
        self.failures, self.until = 0, 0.0
        self.lock = threading.Lock()

    def call(self, function):
        with self.lock:
            if time.monotonic() < self.until:
                raise LocalServiceError(
                    "Provider cooling down; local/text fallback available"
                )
        try:
            result = function()
        except (LocalServiceError, TimeoutError):
            with self.lock:
                self.failures += 1
                if self.failures >= self.threshold:
                    self.until = time.monotonic() + self.cooldown
            raise
        with self.lock:
            self.failures = 0
        return result
