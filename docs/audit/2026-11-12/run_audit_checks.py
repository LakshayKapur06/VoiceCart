"""Audit-only checks: no owner DB, migrations, model calls or application edits.

Run with the dedicated audit venv from the repository root. Service-dependent
tests keep the repository's ownership guards and skip when fixtures are absent.
This harness records failures as evidence; it does not make them pass.
"""

import ast
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def main():
    os.chdir(ROOT)
    if any(
        os.environ.get(key) for key in ("VOICECART_TEST_DSN", "VOICECART_TEST_ROOT")
    ):
        raise RuntimeError("Unset test service variables: this audit uses no database")
    paths = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", "2815758"], text=True
    ).splitlines()
    rows = []
    syntax = []
    for name in paths:
        category = (
            "historical evidence"
            if name.startswith("docs/evidence/")
            else "test"
            if name.startswith("tests/") or name.endswith(".test.mjs")
            else "source"
            if name.startswith(("voicecart/", "sdk/"))
            else "tool"
            if name.startswith("scripts/")
            else "documentation"
            if name.endswith(".md")
            else "configuration"
        )
        data = subprocess.check_output(["git", "show", "2815758:" + name])
        rows.append(
            {
                "path": name,
                "category": category,
                "bytes": len(data),
                "baseline_sha256": hashlib.sha256(data).hexdigest(),
            }
        )
        if name.endswith(".py"):
            ast.parse(data.decode("utf-8"), filename=name)
            syntax.append(name)
    with (OUT / "BASELINE_INVENTORY.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    checks = [
        (
            "unittest",
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
        ),
        (
            "ruff",
            [sys.executable, "-m", "ruff", "check", "voicecart", "tests", "scripts"],
        ),
        (
            "format",
            [
                sys.executable,
                "-m",
                "ruff",
                "format",
                "--check",
                "voicecart",
                "tests",
                "scripts",
            ],
        ),
        ("mypy", [sys.executable, "-m", "mypy", "voicecart"]),
        ("bandit", [sys.executable, "-m", "bandit", "-r", "voicecart", "-q"]),
        ("pip-check", [sys.executable, "-m", "pip", "check"]),
        ("js-customer", ["node", "--check", "voicecart/web/app.js"]),
        ("js-admin", ["node", "--check", "voicecart/web/admin.js"]),
        ("js-sdk", ["node", "--check", "sdk/voicecart.mjs"]),
        (
            "sdk-guard",
            [
                "node",
                "--test",
                "--test-name-pattern=SDK rejects",
                "sdk/client.test.mjs",
            ],
        ),
        ("diff", ["git", "diff", "--check"]),
    ]
    results = []
    for label, command in checks:
        start = time.perf_counter()
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )
            code, output = result.returncode, result.stdout + result.stderr
        except (OSError, subprocess.TimeoutExpired) as exc:
            code, output = -1, str(exc)
        (OUT / (label + ".log")).write_text(output, encoding="utf-8")
        results.append(
            {
                "label": label,
                "command": command,
                "exit_code": code,
                "seconds": time.perf_counter() - start,
                "log": label + ".log",
            }
        )
        print(label, code, flush=True)
    (OUT / "CHECKS.json").write_text(
        json.dumps(
            {
                "recorded_at_utc": datetime.now(UTC).isoformat(),
                "baseline_commit": "2815758c87939c5a93565842df7a8f38ac9a75af",
                "platform": platform.platform(),
                "python": sys.version,
                "inventory_files": len(rows),
                "python_files_parsed": len(syntax),
                "checks": results,
                "limits": [
                    "No PostgreSQL fixture, Docker, Ollama or model/device calls.",
                    "Skipped service tests are not passes; inspect unittest.log.",
                    "This is the same agent's audit, not independent certification.",
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
