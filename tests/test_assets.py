"""The four assets: the three moved from tradekit are the bytes the package says
they are, the sheets still byte for byte what tradekit served, and every asset
that ships names no brand or vendor."""

from __future__ import annotations

import hashlib
import os
import re
from importlib import resources

import pytest

import finsharpe_views as fv

ASSETS = resources.files("finsharpe_views").joinpath("assets")

# What tradekit-mcp served from tradekit/tools/ (and opstra from opstra/views/,
# and finsharpe-quant's backtest views for the token sheet) at
# FinSharpe/finsharpe-mcp@82cc856, hashed as committed (LF line endings).
TRADEKIT_SHA256 = {
    "fs_tokens.css": "181f7182b595cf65f49b8788c241a24fe512e55ddda6a1bd9ae7a670fba0eecd",
    "fs_view_kit.css": "2d4d22489d0119adcd34e5ec0a1e6db46d79166ee380bde59ed8d35a1a8abc63",
}
# The kit script was one of them until 0.1.1 (the error overlay's height). A new
# hash here is a new release: it changes every consumer's served HTML.
KIT_JS_SHA256 = "2b5ae81c7a9bb06bc92d4a0fb915bc94a59c5b138c1b45ba0e02f2cf8a8ae7d4"
PINNED_SHA256 = {**TRADEKIT_SHA256, "fs_view_kit.js": KIT_JS_SHA256}


def test_every_pinned_asset_is_listed() -> None:
    assert fv.ASSET_SHA256 == PINNED_SHA256


@pytest.mark.parametrize("name", sorted(PINNED_SHA256))
def test_each_asset_is_the_bytes_it_is_pinned_to(name: str) -> None:
    data = ASSETS.joinpath(name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == PINNED_SHA256[name]
    assert b"\r" not in data


def test_the_module_constants_are_the_files() -> None:
    assert fv.FS_TOKENS_CSS.encode() == ASSETS.joinpath("fs_tokens.css").read_bytes()
    assert fv.FS_KIT_CSS.encode() == ASSETS.joinpath("fs_view_kit.css").read_bytes()
    assert fv.FS_KIT_JS.encode() == ASSETS.joinpath("fs_view_kit.js").read_bytes()
    assert fv.FS_KIT_INTL_JS.encode() == ASSETS.joinpath("fs_view_kit_intl.js").read_bytes()


@pytest.mark.parametrize("sheet", [fv.FS_TOKENS_CSS, fv.FS_KIT_CSS])
def test_comment_stripping_is_safe_for_both_sheets(sheet: str) -> None:
    # strip_css_comments is a regex: safe only with no string or url() in which
    # a "/*" could sit
    assert "url(" not in sheet
    for literal in re.findall(r"\"[^\"\n]*\"|'[^'\n]*'", fv.strip_css_comments(sheet)):
        assert "/*" not in literal and "*/" not in literal


_BRANDS = re.compile(r"finsharpe|tradekit|opstra|definedge|alpha ?vantage|claude|anthropic", re.IGNORECASE)


@pytest.mark.parametrize("name, text", [
    ("fs_tokens.css (inlined)", fv.FS_TOKENS_INLINE),
    ("fs_view_kit.css (inlined)", fv.FS_KIT_CSS_INLINE),
    ("fs_view_kit.js", fv.FS_KIT_JS_INLINE),
    ("fs_view_kit_intl.js", fv.FS_KIT_INTL_JS_INLINE),
])
def test_what_a_view_inlines_names_no_brand_or_vendor(name: str, text: str) -> None:
    assert not _BRANDS.findall(text), name


def test_the_intl_script_holds_no_placeholder_and_no_raw_em_dash() -> None:
    for placeholder in ("__FS_TOKENS__", "__FS_KIT_CSS__", "__FS_KIT_JS__", "__FS_KIT_INTL_JS__"):
        assert placeholder not in fv.FS_KIT_INTL_JS
    assert "\u2014" not in fv.FS_KIT_INTL_JS


@pytest.mark.skipif(not os.environ.get("FINSHARPE_VIEWS_EXPECT_WHEEL"), reason="only where CI installs the wheel")
def test_ci_tests_the_installed_wheel_not_the_checkout() -> None:
    assert "site-packages" in (fv.__file__ or ""), fv.__file__
