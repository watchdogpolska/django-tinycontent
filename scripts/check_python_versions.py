"""Check that supported Python versions are consistent across the project.

The ``Programming Language :: Python :: 3.X`` classifiers in ``pyproject.toml``
are the source of truth. Every other place that names Python versions must
agree with them:

- ``requires-python`` lower bound == lowest supported version
- ``[tool.ruff] target-version`` == lowest supported version
- CI test matrix == exactly the supported versions (every version is tested)
- CI lint job and Dockerfile base image use a supported version
- README.rst / docs/installation.rst prose lists exactly the supported versions

Stdlib only (needs Python 3.11+ for ``tomllib``); exits non-zero on mismatch.
Run via ``make check-versions`` or ``python scripts/check_python_versions.py``.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"
CI = ROOT / ".github" / "workflows" / "ci.yml"
DOCKERFILE = ROOT / "Dockerfile"
DOC_FILES = [ROOT / "README.rst", ROOT / "docs" / "installation.rst"]

Version = tuple[int, int]


def parse(v: str) -> Version:
    major, minor = v.strip().split(".")[:2]
    return int(major), int(minor)


def fmt(versions: set[Version] | list[Version]) -> str:
    return ", ".join(f"{a}.{b}" for a, b in sorted(versions)) or "(none)"


def ci_job(text: str, job: str) -> str:
    """Return the body of a top-level job in ci.yml (indented under ``jobs:``)."""
    match = re.search(rf"^  {re.escape(job)}:\n((?:    .*\n|\s*\n)*)", text, re.M)
    if not match:
        raise SystemExit(f"error: job {job!r} not found in {CI.relative_to(ROOT)}")
    return match.group(1)


def main() -> int:
    errors: list[str] = []

    pyproject = tomllib.loads(PYPROJECT.read_text())
    project = pyproject["project"]
    tool = pyproject.get("tool", {})

    supported = {
        parse(m.group(1))
        for c in project.get("classifiers", [])
        if (m := re.fullmatch(r"Programming Language :: Python :: (3\.\d+)", c))
    }
    if not supported:
        print("error: no 'Programming Language :: Python :: 3.X' classifiers found")
        return 1
    minimum = min(supported)

    # requires-python
    req = project.get("requires-python", "")
    m = re.fullmatch(r"\s*>=\s*(3\.\d+)\s*(?:,.*)?", req)
    if not m:
        errors.append(f"requires-python {req!r}: expected '>=3.X'")
    elif parse(m.group(1)) != minimum:
        errors.append(
            f"requires-python {req!r}: lower bound should be {fmt([minimum])}"
        )

    # ruff target-version
    target = tool.get("ruff", {}).get("target-version", "")
    expected_target = f"py{minimum[0]}{minimum[1]}"
    if target != expected_target:
        errors.append(
            f"[tool.ruff] target-version {target!r}: should be {expected_target!r}"
        )

    # CI test matrix
    ci = CI.read_text()
    test_job = ci_job(ci, "test")
    m = re.search(r"python-version:\s*\[([^\]]*)\]", test_job)
    if not m:
        errors.append("ci.yml test job: no 'python-version: [...]' matrix found")
    else:
        matrix = {parse(v.strip(" \"'")) for v in m.group(1).split(",") if v.strip()}
        if missing := supported - matrix:
            errors.append(f"ci.yml test matrix: untested versions {fmt(missing)}")
        if extra := matrix - supported:
            errors.append(f"ci.yml test matrix: tests {fmt(extra)}, not in classifiers")

    # CI lint job
    m = re.search(r"python-version:\s*[\"']?(3\.\d+)", ci_job(ci, "lint"))
    if not m:
        errors.append("ci.yml lint job: no python-version found")
    elif parse(m.group(1)) not in supported:
        errors.append(f"ci.yml lint job: Python {m.group(1)} is not supported")

    # Dockerfile
    m = re.search(r"^FROM\s+python:(3\.\d+)", DOCKERFILE.read_text(), re.M)
    if not m:
        errors.append("Dockerfile: no 'FROM python:3.X' base image found")
    elif parse(m.group(1)) not in supported:
        errors.append(f"Dockerfile: Python {m.group(1)} is not supported")

    # Docs prose, e.g. "Python 3.10, 3.11,\n3.12 and 3.13 are supported"
    for path in DOC_FILES:
        text = " ".join(path.read_text().split())
        m = re.search(
            r"Python ((?:3\.\d+(?:, | and |, and ))*3\.\d+) (?:are|is) supported",
            text,
        )
        name = path.relative_to(ROOT)
        if not m:
            errors.append(f"{name}: no 'Python 3.X, ... are supported' sentence")
            continue
        listed = {parse(v) for v in re.findall(r"3\.\d+", m.group(1))}
        if listed != supported:
            errors.append(f"{name}: lists {fmt(listed)}, expected {fmt(supported)}")

    if errors:
        print(f"Python version mismatches (classifiers say {fmt(supported)}):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"Python versions consistent: {fmt(supported)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
