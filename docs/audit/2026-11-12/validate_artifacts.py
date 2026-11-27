"""Validate this audit's documentation links, evidence and unchanged product tree."""

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
documents = [
    "VOICECART_FINAL_AUDIT_AND_PLAN.md",
    "HANDOFF.md",
    "HANDOFF_PERFORMANCE.md",
    "README.md",
    "IMPLEMENTATION_PLAN.md",
    "docs/ARCHITECTURE.md",
    "docs/ARCHITECTURE_AUDIT.md",
]
missing = []
missing_anchors = []
for name in documents:
    source = ROOT / name
    content = source.read_text(encoding="utf-8")
    assert content.count("```") % 2 == 0, name
    for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", content):
        target, _, anchor = match[1].partition("#")
        if anchor and "://" not in target:
            destination = (source.parent / unquote(target)) if target else source
            if (
                destination.name == "VOICECART_FINAL_AUDIT_AND_PLAN.md"
                and destination.exists()
            ):
                headings = re.findall(
                    r"^#+\s+(.+)$", destination.read_text(encoding="utf-8"), re.M
                )
                slugs = {
                    re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                    for h in headings
                }
                if anchor not in slugs:
                    missing_anchors.append({"source": name, "target": match[1]})
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        if not (source.parent / unquote(target)).exists():
            missing.append({"source": name, "target": target})
assert not missing, missing
assert not missing_anchors, missing_anchors
for name in (
    "CHECKS.json",
    "SUPPLEMENTAL.json",
    "FRONTEND.json",
    "ADVISORY_OBSERVATIONS.json",
):
    json.loads((OUT / name).read_text(encoding="utf-8"))
product_paths = [
    "voicecart",
    "tests",
    "scripts",
    "sdk",
    "pyproject.toml",
    "package.json",
    "package-lock.json",
    "Dockerfile",
    "compose.yaml",
]
result = subprocess.run(
    ["git", "diff", "--exit-code", "2815758", "--", *product_paths],
    cwd=ROOT,
    capture_output=True,
    text=True,
)
assert result.returncode == 0, (
    "Application/test/config tree differs from selected baseline"
)
status = subprocess.check_output(
    ["git", "status", "--short", "--branch"], cwd=ROOT, text=True
)
result = {
    "documents_checked": documents,
    "missing_local_links": missing,
    "missing_consolidated_document_anchors": missing_anchors,
    "product_test_configuration_diff_from_baseline": "empty",
    "git_status": status,
    "limits": "Local link/file existence, JSON parsing and tracked product diff checks only; not an external link, model, SQL or compliance check.",
}
(OUT / "DOCUMENT_QA.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
