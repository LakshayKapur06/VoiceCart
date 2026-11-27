"""Create one owned disposable Docker service, never use an owner database."""

import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

IMAGE = "pgvector/pgvector:0.8.1-pg16@sha256:33198da2828a14c30348d2ccb4750833d5ed9a44c88d840a0e523d7417120337"


def docker_cli():
    found = shutil.which("docker")
    if found:
        return found
    candidate = (
        Path.home() / "AppData/Local/Programs/DockerDesktop/resources/bin/docker.exe"
    )
    if candidate.is_file():
        return str(candidate)
    raise RuntimeError("Start Docker Desktop with its Linux engine before --postgres")


@contextmanager
def isolated_docker_postgres():
    import psycopg

    docker = docker_cli()
    name = "vc-test-" + uuid.uuid4().hex
    database = "vc_test_" + uuid.uuid4().hex[:16]
    keys = (
        "VOICECART_TEST_DSN",
        "VOICECART_TEST_ROOT",
        "VOICECART_TEST_PG_BIN",
        "VOICECART_TEST_DOCKER",
        "VOICECART_TEST_CONTAINER",
    )
    previous = {key: os.environ.get(key) for key in keys}
    with tempfile.TemporaryDirectory(prefix="vcpg-") as folder:
        root = Path(folder)
        started = False
        try:
            # No existing container or volume is reused. Its random name also
            # becomes a database setting that the fixture guard can verify.
            subprocess.run(
                [
                    docker,
                    "run",
                    "--detach",
                    "--rm",
                    "--name",
                    name,
                    "--publish",
                    "127.0.0.1::5432",
                    "--env",
                    "POSTGRES_HOST_AUTH_METHOD=trust",
                    "--env",
                    "POSTGRES_DB=" + database,
                    IMAGE,
                    "postgres",
                    "-c",
                    "cluster_name=" + name,
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=180,
            )
            started = True
            port = (
                subprocess.check_output([docker, "port", name, "5432/tcp"], text=True)
                .strip()
                .rsplit(":", 1)[1]
            )
            dsn = f"host=127.0.0.1 port={port} user=postgres dbname={database}"
            until = time.monotonic() + 45
            while True:
                try:
                    with psycopg.connect(dsn, connect_timeout=2) as connection:
                        assert (
                            connection.execute(
                                "SELECT current_setting('cluster_name')"
                            ).fetchone()[0]
                            == name
                        )
                    break
                except psycopg.OperationalError:
                    if time.monotonic() >= until:
                        raise RuntimeError(
                            "Disposable PostgreSQL failed readiness"
                        ) from None
                    time.sleep(0.3)
            (root / ".voicecart-test-owner").write_text(database)
            (root / ".voicecart-test-service.json").write_text(
                json.dumps({"cluster": name, "port": port})
            )
            os.environ.update(
                VOICECART_TEST_DSN=dsn,
                VOICECART_TEST_ROOT=str(root),
                VOICECART_TEST_DOCKER=docker,
                VOICECART_TEST_CONTAINER=name,
                VOICECART_TEST_PG_BIN="",
            )
            yield
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            if started:
                subprocess.run(
                    [docker, "stop", "--time", "2", name],
                    check=True,
                    capture_output=True,
                    timeout=20,
                )
