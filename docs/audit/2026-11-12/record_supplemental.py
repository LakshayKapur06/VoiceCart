"""Record bounded audit reproductions, TS checks and a redacted secret heuristic."""

import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = Path(__file__).resolve().parent
records = []
for label, command in [
    ("frontend-repro", ["node", "docs/audit/2026-11-12/frontend_repro.mjs"]),
    (
        "boundary-repro",
        [sys.executable, "-B", "docs/audit/2026-11-12/boundary_repro.py"],
    ),
    (
        "typescript",
        [
            str(root / "node_modules/typescript/bin/tsc"),
            "--strict",
            "--noEmit",
            "--module",
            "nodenext",
            "--target",
            "es2022",
            "sdk/typecheck.mts",
        ],
    ),
]:
    if label == "typescript":
        command.insert(0, "node")
    result = subprocess.run(
        command,
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    (out / (label + ".log")).write_text(result.stdout + result.stderr, encoding="utf-8")
    records.append(
        {
            "label": label,
            "command": command,
            "exit_code": result.returncode,
            "log": label + ".log",
        }
    )
patterns = {
    "AWS access key pattern": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "private key header": re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    ),
    "GitHub token pattern": re.compile(
        r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"
    ),
}
candidates = []
paths = subprocess.check_output(
    ["git", "ls-tree", "-r", "--name-only", "2815758"], cwd=root, text=True
).splitlines()
for path in paths:
    text = subprocess.check_output(["git", "show", "2815758:" + path], cwd=root).decode(
        "utf-8", errors="replace"
    )
    for number, line in enumerate(text.splitlines(), 1):
        for kind, pattern in patterns.items():
            if pattern.search(line):
                candidates.append(
                    {"path": path, "line": number, "type": kind, "value": "REDACTED"}
                )
(out / "SUPPLEMENTAL.json").write_text(
    json.dumps(
        {
            "checks": records,
            "secret_heuristic": {
                "files": len(paths),
                "candidates": candidates,
                "limits": "Three recognizable patterns only; no entropy detector, ignored assets, Git history or external secret scan. Zero candidates does not establish no secrets.",
            },
        },
        indent=2,
    ),
    encoding="utf-8",
)
print(json.dumps(records, indent=2))
