"""Repeatable automated engineering gates; never connects to an owner database."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager, nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Direct script entry points must resolve this checkout's test/tool modules.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def run(arguments: list[str], **kwargs) -> None:
    print("CHECK:", " ".join(arguments), flush=True)
    subprocess.run(arguments, cwd=ROOT, check=True, **kwargs)


def package_check() -> None:
    with tempfile.TemporaryDirectory(prefix="vc-package-") as directory:
        temp = Path(directory)
        # Build installs the backend from pyproject.toml in its own environment.
        # A clean test runner does not need setuptools installed beforehand.
        run(
            [
                sys.executable,
                "-m",
                "build",
                "--wheel",
                "--outdir",
                str(temp),
            ]
        )
        wheel = next(temp.glob("*.whl"))
        env = temp / "env"
        run([sys.executable, "-m", "venv", "--without-pip", str(env)])
        python = env / (
            "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
        )
        run(
            [
                sys.executable,
                "-m",
                "pip",
                "--python",
                str(python),
                "install",
                "--no-cache-dir",
                "--force-reinstall",
                str(wheel),
            ]
        )
        code = f"""import unittest, voicecart, sys, json
from pathlib import Path
assert Path(voicecart.__file__).is_relative_to({str(env)!r}), voicecart.__file__
sys.path.insert(0, {str(ROOT)!r})
from scripts.test_results import Results
suite=unittest.defaultTestLoader.discover({str(ROOT / "tests")!r}, top_level_dir={str(ROOT)!r})
result=unittest.TextTestRunner(verbosity=0, resultclass=Results).run(suite)
print("VOICECART_TEST_RESULTS=" + json.dumps(result.summary()))
raise SystemExit(not result.wasSuccessful())
"""
        subprocess.run([str(python), "-I", "-c", code], cwd=temp, check=True)


@contextmanager
def isolated_postgres():
    if os.name == "nt" or os.environ.get("VOICECART_TEST_BACKEND") == "docker":
        from scripts.docker_test_database import isolated_docker_postgres

        with isolated_docker_postgres():
            yield
        return
    import fasteners
    import pgserver
    import psycopg
    from pgserver._commands import POSTGRES_BIN_PATH
    from pgserver.postgres_server import PostgresServer
    from psycopg import sql

    from voicecart.database import Database

    # Own all files, sockets and databases. Never read VOICECART_DATABASE_URL.
    with tempfile.TemporaryDirectory(prefix="vcpg-", dir="/tmp") as directory:
        root = Path(directory)
        PostgresServer.runtime_path = root
        PostgresServer._lock = fasteners.InterProcessLock(root / "lock")
        server = pgserver.get_server(root / "data", cleanup_mode="delete")
        try:
            suffix = uuid.uuid4().hex[:16]
            test_name, empty_name = "vc_test_" + suffix, "vc_empty_" + suffix
            with psycopg.connect(server.get_uri(), autocommit=True) as connection:
                for name in (test_name, empty_name):
                    connection.execute(
                        sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name))
                    )
                print(
                    "REAL SERVICE:",
                    connection.execute("select version()").fetchone()[0],
                    flush=True,
                )
            (root / ".voicecart-test-owner").write_text(test_name)
            old = {
                name: os.environ.get(name)
                for name in (
                    "VOICECART_TEST_ROOT",
                    "VOICECART_TEST_DSN",
                    "VOICECART_TEST_PG_BIN",
                )
            }
            os.environ["VOICECART_TEST_ROOT"] = str(root)
            os.environ["VOICECART_TEST_PG_BIN"] = str(POSTGRES_BIN_PATH)
            os.environ["VOICECART_TEST_DSN"] = server.get_uri(database=test_name)
            empty = Database(server.get_uri(database=empty_name))
            empty.migrate()
            empty.check_ready()
            startup_env = dict(
                os.environ, VOICECART_DATABASE_URL=server.get_uri(database=empty_name)
            )
            startup = subprocess.run(
                [sys.executable, "-m", "voicecart", "run"],
                cwd=ROOT,
                env=startup_env,
                input="/quit\n",
                text=True,
                capture_output=True,
                timeout=20,
            )
            if startup.returncode != 0:
                raise RuntimeError(
                    "Fresh empty application startup failed: " + startup.stdout
                )
            if empty.inspect()["product_count"] != 0:
                raise RuntimeError("Fresh application schema contains products")
            try:
                yield
                empty.check_ready()
                state = empty.inspect()
                if state["product_count"] != 0 or state["variant_count"] != 0:
                    raise RuntimeError("Application probe database was populated")
                print(
                    "EMPTY DATABASE: fresh initialization and startup contain zero products/variants",
                    flush=True,
                )
            finally:
                for name, value in old.items():
                    if value is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = value
        finally:
            server.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", action="store_true")
    parser.add_argument("--postgres", action="store_true")
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--coverage", action="store_true")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if __package__:
        from scripts.evidence import run_directory
    else:
        from evidence import run_directory

    output = args.output_dir or run_directory()
    output.mkdir(parents=True, exist_ok=True)
    if (output / "COVERAGE.json").exists():
        parser.error("Refusing to overwrite prior coverage evidence")
    with isolated_postgres() if args.postgres else nullcontext():
        if args.coverage:
            run([sys.executable, "-m", "coverage", "erase"])
            run(
                [
                    sys.executable,
                    "-m",
                    "coverage",
                    "run",
                    "--branch",
                    "--source=voicecart",
                    "-m",
                    "scripts.test_results",
                ]
            )
            run([sys.executable, "-m", "coverage", "combine"])
            run(
                [
                    sys.executable,
                    "-m",
                    "coverage",
                    "json",
                    "-o",
                    str(output / "COVERAGE.json"),
                ]
            )
            run([sys.executable, "-m", "coverage", "report"])
        else:
            run([sys.executable, "-m", "scripts.test_results"])
        run([sys.executable, "-m", "compileall", "-q", "voicecart", "tests", "scripts"])
        run([sys.executable, "-m", "ruff", "check", "."])
        run([sys.executable, "-m", "ruff", "format", "--check", "."])
        run([sys.executable, "-m", "mypy", "voicecart"])
        run([sys.executable, "-m", "bandit", "-r", "voicecart", "-q"])
        run([sys.executable, "-m", "pip", "check"])
        run(["git", "diff", "--check"])
        if args.package:
            package_check()
        if args.audit:
            with tempfile.TemporaryDirectory(prefix="vc-advisories-") as cache:
                run(
                    [
                        sys.executable,
                        "-m",
                        "pip_audit",
                        "--skip-editable",
                        "--progress-spinner",
                        "off",
                        "--cache-dir",
                        cache,
                    ],
                    # Use this project's interpreter even when a shell profile
                    # has activated a different environment.
                    env=dict(os.environ, PIPAPI_PYTHON_LOCATION=sys.executable),
                )
        print(
            "Automated gates passed. Device/model/human acceptance is a separate gate."
        )


if __name__ == "__main__":
    main()
