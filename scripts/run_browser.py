"""Run real HTTP/browser tests against explicitly fabricated, disposable data."""

import hashlib
import os
import shutil
import subprocess
import threading

from scripts.verify import isolated_postgres
from tests.database_support import fabricated_document, isolated_database
from tests.test_application import ScriptedInterpreter
from voicecart.contracts import StageProviders
from voicecart.http_security import RateLimiter
from voicecart.ingestion import parse_import
from voicecart.server import Merchant, Server, WebApplication
from voicecart.settings import Settings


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
                subprocess.run([npm, "run", "test:browser"], check=True, env=test_env)
                subprocess.run([npm, "run", "test:sdk"], check=True, env=test_env)
            finally:
                server.shutdown()
                worker.join(timeout=5)


if __name__ == "__main__":
    main()
