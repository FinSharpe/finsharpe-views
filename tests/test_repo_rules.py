"""House rule: no em dash anywhere in the repo, except where it is data.

The pinned kit assets use it as the missing-value glyph and must keep their
bytes, and the tradekit fixtures are copied verbatim; everything else writes
" - " in prose and an escape in code.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
EXEMPT = {
    "finsharpe_views/assets/fs_tokens.css",
    "finsharpe_views/assets/fs_view_kit.css",
    "finsharpe_views/assets/fs_view_kit.js",
    "tests/fixtures/view_template.html",
    "tests/fixtures/view_template.tradekit.html",
}


def _tracked() -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [f for f in out.splitlines() if f]


def test_no_em_dash_outside_the_pinned_files() -> None:
    files = _tracked()
    if not files:
        pytest.skip("not a git checkout")
    offenders = [f for f in files if f not in EXEMPT and "\u2014".encode() in (ROOT / f).read_bytes()]
    assert not offenders, offenders
