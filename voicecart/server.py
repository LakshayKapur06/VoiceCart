"""Bounded same-origin HTTP boundary over the existing VoiceCart core."""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import re
import threading
import time
from dataclasses import dataclass, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import psycopg

from voicecart.composition import components
from voicecart.database import DatabaseUnavailable
from voicecart.domain import require_currency
from voicecart.events import EventStore
from voicecart.http_security import AccessDenied, Capabilities, RateLimiter, tenant_id
from voicecart.local_http import strict_json
from voicecart.merchant import LocalMerchantAdapter
from voicecart.sessions import SessionError
from voicecart.settings import Settings
from voicecart.telemetry import measurements

ASSISTANT_OUTCOMES = frozenset(
    {
        "added",
        "results",
        "clarify",
        "reference_unavailable",
        "catalogue_stale",
        "catalogue_not_populated",
        "catalogue_updating",
        "inference_unavailable",
        "model_unconfigured",
        "interrupted",
        "request_pending",
        "outcome_pending",
        "outcome_unknown",
        "cancelled",
        "busy",
        "database_unavailable",
        "add_rejected",
        "response_error",
        "no_speech",
        "nothing_to_repeat",
    }
)


@dataclass
class Merchant:
    settings: Settings
    admin_hash: str
    currency: str = "INR"
    integration_hash: str | None = None


@dataclass(frozen=True)
class DemoStorefront:
    """Local fixture media and navigation prepared from the same catalogue."""

    media_root: Path
    image_names: frozenset[str]
    navigation: dict[str, Any]


class WebApplication:
    def __init__(
        self,
        merchants: dict[str, Merchant],
        secret: bytes,
        environment="development",
        *,
        providers=None,
        demo_store: DemoStorefront | None = None,
    ):
        if environment not in ("test", "development", "merchant"):
            raise ValueError("Invalid deployment environment")
        if demo_store is not None and (
            environment != "test" or set(merchants) != {"expanded"}
        ):
            raise ValueError("Expanded demo needs its own test merchant")
        self.demo_store = demo_store
        self.environment = environment
        self.proxy_ips = frozenset(
            ipaddress.ip_address(value.strip())
            for value in os.environ.get("VOICECART_TRUSTED_PROXY_IPS", "").split(",")
            if value.strip()
        )
        self.telemetry_failures = 0
        self.auth = Capabilities(secret)
        self.limiter = RateLimiter()
        self.merchants = merchants
        self.apps = {}
        self.adapters = {}
        self.speech_lock = threading.Lock()
        self.recognizers: dict[str, Any] = {}
        self.synthesizers: dict[str, Any] = {}
        self.request_timeout = (
            max(m.settings.timeout_seconds for m in merchants.values())
            if merchants
            else 30
        )
        if not 1 <= len(merchants) <= 16:
            raise ValueError("Configure 1–16 explicitly isolated merchants")
        used = set()
        used_credentials = set()
        if environment == "merchant":
            origin = urlsplit(os.environ.get("VOICECART_PUBLIC_ORIGIN", ""))
            if (
                origin.scheme != "https"
                or not origin.hostname
                or origin.username
                or origin.password
                or origin.path
                or origin.query
                or origin.fragment
            ):
                raise ValueError(
                    "Merchant mode requires a canonical HTTPS public origin"
                )
            if not self.proxy_ips:
                raise ValueError(
                    "Merchant mode requires an explicitly trusted ingress proxy"
                )
        for name, merchant in merchants.items():
            tenant_id(name)
            require_currency(merchant.currency)
            if len(merchant.admin_hash) != 64 or any(
                c not in "0123456789abcdef" for c in merchant.admin_hash
            ):
                raise ValueError("Invalid administrator credential hash")
            if merchant.integration_hash is not None and (
                len(merchant.integration_hash) != 64
                or any(c not in "0123456789abcdef" for c in merchant.integration_hash)
            ):
                raise ValueError("Invalid integration credential hash")
            for credential in (merchant.admin_hash, merchant.integration_hash):
                if credential is not None:
                    if credential in used_credentials:
                        raise ValueError(
                            "Use a unique credential for each tenant and role"
                        )
                    used_credentials.add(credential)
            database, encoder, app = components(
                merchant.settings, (providers or {}).get(name)
            )
            config = database._config
            identity = (config["host"], config.get("port", "5432"), config["dbname"])
            if identity in used:
                raise ValueError("Each merchant requires a separate database")
            used.add(identity)
            database.check_ready()
            if environment == "merchant":
                database.check_merchant_runtime()
            self.apps[name] = app
            if (app.providers.cart is None) != (app.providers.merchant is None):
                raise ValueError(
                    "Configure both the cart stage and its matching merchant adapter"
                )
            if app.providers.merchant is not None and not callable(
                getattr(app.providers.merchant, "operations", None)
            ):
                raise ValueError(
                    "A merchant adapter must provide authoritative operation history"
                )
            self.adapters[name] = app.providers.merchant or LocalMerchantAdapter(app)
            if app.providers.recognizer is not None:
                self.recognizers[name] = app.providers.recognizer
            if app.providers.synthesizer is not None:
                self.synthesizers[name] = app.providers.synthesizer

    @classmethod
    def from_env(cls):
        settings = Settings.from_env()
        secret = Path(os.environ["VOICECART_HTTP_SECRET_FILE"]).read_bytes().strip()
        registry = os.environ.get("VOICECART_TENANTS_FILE")
        if registry:
            raw = strict_json(Path(registry).read_text())
        else:
            raw = {
                "local": {
                    "database_url": settings.database_url,
                    "admin_token_file": os.environ["VOICECART_ADMIN_TOKEN_FILE"],
                    "currency": os.environ.get("VOICECART_CURRENCY", "INR"),
                    "integration_token_file": os.environ.get(
                        "VOICECART_INTEGRATION_TOKEN_FILE"
                    ),
                }
            }
        merchants = {}
        for name, entry in raw.items():
            token = Path(entry["admin_token_file"]).read_text().strip()
            if not 32 <= len(token) <= 256:
                raise ValueError("Admin token must have 32–256 characters")
            integration_file = entry.get("integration_token_file")
            integration = (
                Path(integration_file).read_text().strip() if integration_file else None
            )
            if integration is not None and not 32 <= len(integration) <= 256:
                raise ValueError("Integration token must have 32–256 characters")
            if integration == token:
                raise ValueError("Use different admin and integration tokens")
            merchants[name] = Merchant(
                replace(settings, database_url=entry["database_url"]),
                hashlib.sha256(token.encode()).hexdigest(),
                entry.get("currency", "INR"),
                hashlib.sha256(integration.encode()).hexdigest()
                if integration
                else None,
            )
        return cls(
            merchants, secret, os.environ.get("VOICECART_ENVIRONMENT", "development")
        )


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, application):
        self.application = application
        self.slots = threading.BoundedSemaphore(24)
        self.merchant_work = threading.BoundedSemaphore(18)
        self.next_cleanup = time.monotonic() + 60
        self.cleanup_worker: threading.Thread | None = None
        super().__init__(address, Handler)

    def service_actions(self):
        if time.monotonic() < self.next_cleanup:
            return
        self.next_cleanup = time.monotonic() + 60
        if self.cleanup_worker is None or not self.cleanup_worker.is_alive():
            self.cleanup_worker = threading.Thread(target=self._cleanup, daemon=True)
            self.cleanup_worker.start()

    def _cleanup(self):
        for app in self.application.apps.values():
            try:
                app.sessions.cleanup_expired()
                with app._guard:
                    candidates = list(
                        set(app._last) | set(app._events) | set(app._turns)
                    )
                if candidates:
                    with app.database.connect() as connection:
                        active = {
                            str(row["session_id"])
                            for row in connection.execute(
                                "SELECT session_id FROM sessions WHERE session_id=ANY(%s::uuid[]) AND expires_at>now()",
                                (candidates,),
                            )
                        }
                    for identity in set(candidates) - active:
                        app.forget(identity)
                EventStore(app.database, self.application.environment).cleanup(
                    int(os.environ.get("VOICECART_EVENT_RETENTION_DAYS", "7"))
                )
            except Exception:
                self.application.telemetry_failures += 1

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    server: Server

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        # No raw paths, transcripts, authorization headers or user content.
        return

    def request_ip(self):
        peer = ipaddress.ip_address(self.client_address[0])
        if self.server.application.environment != "merchant":
            return str(peer)
        addresses = self.headers.get_all("X-VoiceCart-Client-IP", [])
        if peer not in self.server.application.proxy_ips or len(addresses) != 1:
            raise AccessDenied("Use configured merchant ingress")
        return str(ipaddress.ip_address(addresses[0]))

    def reply(
        self,
        status,
        payload,
        *,
        headers=None,
        content_type="application/json; charset=utf-8",
        cache_control="no-store",
    ):
        def precise(value):
            if isinstance(value, dict):
                return {key: precise(item) for key, item in value.items()}
            if isinstance(value, (list, tuple)):
                return [precise(item) for item in value]
            if type(value) is int and abs(value) > 2**53 - 1:
                return str(value)
            return value

        body = (
            payload
            if isinstance(payload, bytes)
            else json.dumps(precise(payload), default=str, allow_nan=False).encode()
        )
        self.response_status = status
        if (
            isinstance(payload, dict)
            and isinstance(payload.get("code"), str)
            and payload["code"] in ASSISTANT_OUTCOMES
        ):
            self.application_outcome = payload["code"]
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Permissions-Policy", "microphone=(self), camera=(), geolocation=()"
        )
        if self.server.application.environment == "merchant":
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https://m.media-amazon.com; media-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        if (
            self.headers.get("Transfer-Encoding")
            or len(self.headers.get_all("Content-Length", [])) != 1
        ):
            raise ValueError(
                "One explicit Content-Length and no transfer encoding required"
            )
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or not 0 < int(length) <= 2 * 1024 * 1024:
            raise ValueError("Request body must be 1–2097152 bytes")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("JSON required")
        raw = strict_json(self._body_bytes.decode())
        if not isinstance(raw, dict):
            raise ValueError("JSON object required")
        return raw

    def capture_body(self):
        """Consume a valid bounded frame before an early authorization reply.

        Closing a Windows socket with unread request bytes can reset it before
        the client receives its 403. Buffer bytes once, but parse JSON only in
        routes that need it. This does not grant authority to the body content.
        """
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") or len(lengths) > 1:
            raise ValueError("Ambiguous request framing")
        if not lengths:
            return b""
        value = lengths[0]
        if not value.isdecimal() or not 0 <= int(value) <= 2 * 1024 * 1024:
            raise ValueError("Invalid or oversized body")
        data = self.rfile.read(int(value))
        if len(data) != int(value):
            raise ValueError("Incomplete request body")
        return data

    def handle_request(self):
        from voicecart.policy import turn_deadline

        start = time.perf_counter()
        with (
            measurements() as trace,
            turn_deadline(self.server.application.request_timeout),
        ):
            try:
                return self._handle_request()
            finally:
                parts = urlsplit(self.path).path.strip("/").split("/")
                if (
                    len(parts) >= 3
                    and parts[0] == "api"
                    and parts[1] in self.server.application.apps
                ):
                    resource = "/".join(parts[2:])
                    kinds = {
                        "search": "search",
                        "query": "nlu",
                        "cart/add": "cart.add",
                        "cart/quantity": "cart.adjust",
                        "transcribe": "asr",
                        "speak": "tts",
                        "transcript/speak": "tts",
                        "results/speak": "tts",
                        "cart/speak": "tts",
                        "admin/import": "import",
                        "admin/login": "admin.auth",
                    }
                    if resource in kinds:
                        try:
                            EventStore(
                                self.server.application.apps[parts[1]].database,
                                self.server.application.environment,
                            ).record(
                                kinds[resource],
                                getattr(
                                    self,
                                    "application_outcome",
                                    str(getattr(self, "response_status", 503)),
                                ),
                                time.perf_counter() - start,
                                trace.spans,
                            )
                        except Exception:
                            self.server.application.telemetry_failures += 1

    def _handle_request(self):
        normal_slot = False
        try:
            self.principal_ip = self.request_ip()
            parts = urlsplit(self.path).path.strip("/").split("/", 2)
            resource = parts[-1]
            recovery = (
                len(parts) == 3
                and parts[0] == "api"
                and resource in ("cancel", "query/status", "cart/retry", "operations")
            )
            if self.server.application.environment == "merchant" and not recovery:
                normal_slot = self.server.merchant_work.acquire(blocking=False)
                if not normal_slot:
                    return self.reply(
                        503,
                        {
                            "error": "Service busy. Retry using the original request identity."
                        },
                        headers={"Retry-After": "2"},
                    )
            self._body_bytes = self.capture_body()
            origin = self.headers.get("Origin")
            expected = os.environ.get("VOICECART_PUBLIC_ORIGIN") or "http://" + str(
                self.server.server_address[0]
            ) + ":" + str(self.server.server_address[1])
            if (
                self.headers.get("Host", "").casefold()
                != urlsplit(expected).netloc.casefold()
            ):
                raise AccessDenied("Untrusted host")
            if origin and origin != expected:
                raise AccessDenied("Cross-origin access is disabled")
            # A few pages of thumbnails should not exhaust the voice and cart
            # request allowance. The demo asset route has its own bounded budget.
            image_request = (
                self.server.application.demo_store is not None
                and self.command == "GET"
                and urlsplit(self.path).path.startswith("/demo-media/")
            )
            limiter = self.server.application.limiter
            bucket, limit = ("demo-images", 600) if image_request else ("all", 120)
            if self.server.application.environment == "merchant":
                if recovery:
                    bucket = "recovery"
                elif resource in (
                    "query",
                    "transcribe",
                    "speak",
                    "transcript/speak",
                    "results/speak",
                    "cart/speak",
                ):
                    bucket, limit = "inference", 30
                elif parts[0] != "api":
                    bucket, limit = "assets", 400
            allowed = limiter.allow((self.principal_ip, bucket), limit=limit)
            if not allowed:
                return self.reply(429, {"error": "Rate limit; retry later"})
            return self.route()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # A disconnected browser cannot receive an error response. The
            # original operation remains recoverable through its durable ID.
            self.close_connection = True
        except (AccessDenied, SessionError):
            self.reply(403, {"error": "Access denied or session expired"})
        except (ValueError, TypeError, KeyError, UnicodeError):
            self.reply(400, {"error": "Invalid request; check fields and limits"})
        except (DatabaseUnavailable, psycopg.Error):
            self.reply(
                503,
                {
                    "error": "Database unavailable; retain original operation ID for reconciliation"
                },
            )
        except Exception:
            self.reply(
                503,
                {
                    "error": "Operation unavailable; do not repeat a mutation with a new operation ID"
                },
            )
        finally:
            if normal_slot:
                self.server.merchant_work.release()

    def do_GET(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request()

    def do_PUT(self):
        self.handle_request()

    def route(self):
        path = urlsplit(self.path).path
        if self.command == "GET" and path == "/health":
            for app in self.server.application.apps.values():
                app.database.check_ready()
            return self.reply(
                200,
                {
                    "status": "ok",
                    "service": "voicecart",
                    "merchant_count": len(self.server.application.apps),
                },
            )
        from voicecart.web_api import dispatch

        if dispatch(self):
            return None
        storefront = self.server.application.demo_store
        if self.command == "GET" and storefront is not None:
            if path == "/demo-storefront.json":
                return self.reply(200, storefront.navigation)
            if path.startswith("/demo-media/"):
                name = path.removeprefix("/demo-media/")
                if (
                    re.fullmatch(r"abo-[a-f0-9]{24}\.webp", name)
                    and name in storefront.image_names
                ):
                    asset = storefront.media_root / name
                    if not asset.is_symlink() and asset.is_file():
                        return self.reply(
                            200,
                            asset.read_bytes(),
                            content_type="image/webp",
                            cache_control="public, max-age=31536000, immutable",
                        )
                return self.reply(404, {"error": "Unknown demo image"})
        # Demo media ships with the app. A flat, bounded filename keeps this
        # route inside the packaged asset directory.
        if self.command == "GET" and path.startswith("/media/"):
            from importlib import resources

            filename = path.removeprefix("/media/")
            if re.fullmatch(r"[a-z0-9-]{1,64}\.webp", filename):
                asset = resources.files("voicecart").joinpath("web", "media", filename)
                if asset.is_file():
                    return self.reply(
                        200, asset.read_bytes(), content_type="image/webp"
                    )
        if self.command == "GET" and path in (
            "/",
            "/admin",
            "/app.js",
            "/admin.js",
            "/style.css",
            "/expanded.css",
        ):
            from importlib import resources

            filename = {"/": "index.html", "/admin": "admin.html"}.get(
                path, path.lstrip("/")
            )
            asset = resources.files("voicecart").joinpath("web", filename)
            if asset.is_file():
                content_type = (
                    "text/html; charset=utf-8"
                    if filename.endswith(".html")
                    else "text/css"
                    if filename.endswith(".css")
                    else "text/javascript"
                )
                content = asset.read_bytes()
                if path == "/" and storefront is not None:
                    # Both demo presets use the same interaction markup. Only
                    # this test merchant opts into the larger shopping surface.
                    content = content.replace(
                        b'<html lang="en">',
                        b'<html lang="en" data-storefront="expanded">',
                        1,
                    ).replace(
                        b"</head>",
                        b'    <link rel="stylesheet" href="/expanded.css">\n</head>',
                        1,
                    )
                return self.reply(200, content, content_type=content_type)
        return self.reply(404, {"error": "Unknown endpoint"})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    application = WebApplication.from_env()
    with Server((args.host, args.port), application) as server:
        print(
            f"VoiceCart HTTP on {args.host}:{args.port}; configure TLS at the deployment proxy.",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
