"""Check that install instructions point at this repo's current release tag.

django-tinycontent is never published to PyPI (the name there belongs to the
original, unmaintained project), so users install from a GitHub release tag.
This fails if:

- a doc has no ``git+https://github.com/watchdogpolska/django-tinycontent.git``
  install line at all
- any such line, or any ``.../archive/refs/tags/<tag>.tar.gz`` (the no-git
  alternative), pins a ref other than ``v<__version__>``
  (from ``tinycontent/__init__.py``)
- any indented ``pip install`` command (an RST literal block) installs
  ``django-tinycontent`` without the git URL, which would silently pull the
  upstream PyPI package

Stdlib only; exits non-zero on mismatch. Run via ``make check-install-docs``
or ``python scripts/check_install_docs.py``.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INIT = ROOT / "tinycontent" / "__init__.py"
DOC_FILES = [ROOT / "README.rst", ROOT / "docs" / "installation.rst"]
REPO_URL = "git+https://github.com/watchdogpolska/django-tinycontent.git"

ARCHIVE_URL = "https://github.com/watchdogpolska/django-tinycontent/archive/refs/tags/"

GIT_REF_RE = re.compile(re.escape(REPO_URL) + r"@([^\s\"']+)")
# The no-git alternative: the same tag's source archive.
ARCHIVE_REF_RE = re.compile(re.escape(ARCHIVE_URL) + r"([^\s\"']+?)\.tar\.gz")
# Install commands live in indented RST literal blocks; prose that mentions
# ``pip install django-tinycontent`` inline (e.g. to warn against it) doesn't.
PIP_COMMAND_RE = re.compile(r"^\s+pip install\b.*\bdjango-tinycontent\b")


def main() -> int:
    m = re.search(r'^__version__ = "([^"]+)"', INIT.read_text(), re.M)
    if not m:
        print(f"error: no __version__ in {INIT.relative_to(ROOT)}")
        return 1
    expected = f"v{m.group(1)}"
    errors: list[str] = []

    for path in DOC_FILES:
        name = path.relative_to(ROOT)
        refs = 0
        for lineno, line in enumerate(path.read_text().splitlines(), start=1):
            for ref in GIT_REF_RE.findall(line):
                refs += 1
                if ref != expected:
                    errors.append(f"{name}:{lineno}: pins @{ref}, expected @{expected}")
            for ref in ARCHIVE_REF_RE.findall(line):
                if ref != expected:
                    errors.append(
                        f"{name}:{lineno}: archive tag {ref}, expected {expected}"
                    )
            if (
                PIP_COMMAND_RE.search(line)
                and REPO_URL not in line
                and ARCHIVE_URL not in line
            ):
                errors.append(
                    f"{name}:{lineno}: installs django-tinycontent from "
                    "PyPI (the upstream package); use the git URL"
                )
        if refs == 0:
            errors.append(f"{name}: no '{REPO_URL}@<tag>' install line found")

    if errors:
        print(f"Install docs out of date (expected tag {expected}):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"Install docs point at {expected}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
