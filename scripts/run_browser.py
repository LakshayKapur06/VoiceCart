"""Run real HTTP/browser tests against explicitly fabricated, disposable data."""

import hashlib
import os
import shutil
import subprocess
import threading
from dataclasses import replace
from importlib import resources
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.demo import expanded_navigation
from scripts.verify import isolated_postgres
from tests.database_support import (
    add_eyewear_fixture,
    fabricated_document,
    isolated_database,
)
from tests.test_application import ScriptedInterpreter
from voicecart.contracts import StageProviders
from voicecart.http_security import RateLimiter
from voicecart.ingestion import parse_import
from voicecart.server import Merchant, Server, WebApplication
from voicecart.settings import Settings


def run_browser(application, *arguments, sdk=False):
    # Let the OS pick a port so the fixture suite can run alongside the demo.
    with Server(("127.0.0.1", 0), application) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
            if not npm:
                raise RuntimeError("Install Node/npm to run browser verification")
            test_env = dict(
                os.environ,
                VOICECART_BROWSER_URL=f"http://127.0.0.1:{server.server_port}",
            )
            subprocess.run(
                [npm, "run", "test:browser", "--", *arguments], check=True, env=test_env
            )
            if sdk:
                subprocess.run([npm, "run", "test:sdk"], check=True, env=test_env)
        finally:
            server.shutdown()
            worker.join(timeout=5)


def main():
    with isolated_postgres():
        database = isolated_database()
        database.migrate()
        database.publish(parse_import(fabricated_document()))
        application = WebApplication(
            {
                "local": Merchant(
                    Settings(os.environ["VOICECART_TEST_DSN"]),
                    hashlib.sha256(
                        b"TEST-ONLY-ADMIN-KEY-DO-NOT-USE-OUTSIDE-TESTS"
                    ).hexdigest(),
                    integration_hash=hashlib.sha256(
                        b"TEST-ONLY-INTEGRATION-KEY-DO-NOT-USE-OUTSIDE-TESTS"
                    ).hexdigest(),
                )
            },
            b"TEST-ONLY-CAPABILITY-SECRET-32-BYTES",
            environment="test",
            providers={"local": StageProviders(interpreter=ScriptedInterpreter())},
        )

        class BrowserFixtureLimiter(RateLimiter):
            # Many fresh test users share one loopback IP. Keep a finite test
            # allowance without changing the production 120-request boundary.
            def allow(self, key, limit=120, **kwargs):
                return super().allow(key, limit=limit * 10, **kwargs)

        application.limiter = BrowserFixtureLimiter()
        run_browser(application, "--grep-invert", "expanded fixture", sdk=True)

        with TemporaryDirectory(prefix="vc-photo-fixture-") as directory:
            profile = Path(directory)
            (profile / "media").mkdir()
            image = (
                resources.files("voicecart")
                .joinpath("web", "media", "best.webp")
                .read_bytes()
            )
            name = "abo-" + hashlib.sha256(image).hexdigest()[:24] + ".webp"
            (profile / "media" / name).write_bytes(image)
            # The admin browser suite publishes a revision before we move to
            # the expanded preset. Publish against that actual revision.
            source = fabricated_document(
                "fixture-expanded", database.inspect()["revision"]
            )
            add_eyewear_fixture(source)
            source["metadata"] = {
                product["product_id"]: {
                    "source_url": "http://127.0.0.1/fixture",
                    "source_record_id": product["product_id"],
                    "department": "bags",
                    "brand": "Fabricated fixture",
                    "demo_offer": True,
                    "images": [
                        {"thumb": f"/demo-media/{name}", "large": f"/demo-media/{name}"}
                    ],
                }
                for product in source["products"]
            }
            bundle = parse_import(source)
            database.publish(bundle)
            merchant = application.merchants["local"]
            expanded = WebApplication(
                {
                    "expanded": replace(
                        merchant, settings=replace(merchant.settings, demo_grammar=True)
                    )
                },
                b"TEST-ONLY-EXPANDED-CAPABILITY-KEY-32-BYTES",
                environment="test",
                demo_store=expanded_navigation(profile, bundle),
                providers={
                    "expanded": StageProviders(interpreter=ScriptedInterpreter())
                },
            )
            run_browser(expanded, "--grep", "expanded fixture")


if __name__ == "__main__":
    main()
