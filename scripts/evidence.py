"""Append-only run metadata; never capture environment values or owner data."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path


def run_directory() -> Path:
    return Path("docs/evidence") / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def identity() -> dict:
    def git(*args):
        return subprocess.check_output(["git", *args], text=True).strip()

    paths = sorted(
        [
            *Path("voicecart").rglob("*.py"),
            *Path("voicecart").rglob("*.sql"),
            *Path("voicecart/web").glob("*"),
            *Path("tests").rglob("*.py"),
            *Path("tests/browser").glob("*.mjs"),
            *Path("scripts").glob("*.py"),
            *Path("sdk").glob("*"),
            Path("pyproject.toml"),
            Path("package-lock.json"),
            Path("Dockerfile"),
            Path("compose.yaml"),
        ]
    )
    digest = hashlib.sha256()
    for path in paths:
        if path.is_file():
            digest.update(path.as_posix().encode() + b"\0" + path.read_bytes())
    versions = {}
    for package in (
        "psycopg",
        "coverage",
        "ruff",
        "mypy",
        "bandit",
        "pip-audit",
        "pgserver",
        "pywhispercpp",
        "piper-tts",
    ):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = "not installed"
    for executable in ("node", "npm"):
        try:
            command = shutil.which(executable)
            if command is None:
                raise OSError("Executable unavailable")
            versions[executable] = subprocess.check_output(
                [command, "--version"], text=True
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            versions[executable] = "unavailable"
    return {
        "runtime_versions": versions,
        "commit_sha": git("rev-parse", "HEAD"),
        "working_tree_dirty": bool(git("status", "--porcelain")),
        "source_tree_sha256": digest.hexdigest(),
        "recorded_at_utc": datetime.now(UTC).isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "machine": platform.machine(),
        "reproduction": "Fresh execution by the same coding agent; not an independent third-party audit.",
    }


def write_new(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as target:
        json.dump(data, target, indent=2)
        target.write("\n")


def test_counts(output: str):
    """Parse framework summaries; None means no test counts were reported."""
    structured = [
        json.loads(line.split("=", 1)[1])
        for line in output.splitlines()
        if line.startswith("VOICECART_TEST_RESULTS=")
    ]
    if structured:
        return {
            "framework": "unittest",
            "scope": "executed methods; class fixtures listed separately",
            **{
                key: sum(row[key] for row in structured)
                for key in ("executed", "passed", "failed", "errored", "skipped")
            },
            "fixtures": [item for row in structured for item in row["fixtures"]],
        }
    runs = []
    for count, status in re.findall(
        r"Ran (\d+) tests? in [\d.]+s\s+\n\s*(OK[^\n]*|FAILED[^\n]*)", output
    ):
        fields = {
            key: int(value)
            for key, value in re.findall(r"(failures|errors|skipped)=(\d+)", status)
        }
        failed, errored, skipped = (
            fields.get(key, 0) for key in ("failures", "errors", "skipped")
        )
        runs.append(
            {
                "executed": int(count),
                # A summary alone cannot distinguish a skipped method from a
                # skipped class setup. Do not invent a pass count in that case.
                "passed": None if skipped else int(count) - failed - errored,
                "failed": failed,
                "errored": errored,
                "skipped": skipped,
            }
        )
    if runs:
        return {
            "framework": "unittest",
            "scope": "execution totals, not distinct methods across source/wheel runs",
            **{
                key: None
                if any(row[key] is None for row in runs)
                else sum(row[key] for row in runs)
                for key in runs[0]
            },
        }
    browser = {
        key: int(value)
        for value, key in re.findall(
            r"^\s*(\d+) (passed|failed|skipped)(?:\s|$)", output, re.M
        )
    }
    if browser:
        return {
            "framework": "playwright",
            "executed": sum(browser.values()),
            "passed": browser.get("passed", 0),
            "failed": browser.get("failed", 0),
            "skipped": browser.get("skipped", 0),
            "errored": None,
            "note": "Framework summary does not separate assertion failures from errors.",
        }
    node = {
        key: int(value)
        for key, value in re.findall(
            r"^[ℹ# ]*(tests|pass|fail|cancelled|skipped) (\d+)\s*$", output, re.M
        )
    }
    if node:
        return {
            "framework": "node:test",
            "executed": node.get("tests"),
            "passed": node.get("pass", 0),
            "failed": node.get("fail", 0),
            "skipped": node.get("skipped", 0),
            "cancelled": node.get("cancelled", 0),
            "errored": None,
        }
    return None
