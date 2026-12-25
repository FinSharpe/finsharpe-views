"""The loader: tradekit's output for the same view, and its refusals."""

from __future__ import annotations

import ast
from importlib import metadata
from pathlib import Path

import pytest

import finsharpe_views as fv

FIXTURES = Path(__file__).parent / "fixtures"
TEMPLATE = FIXTURES / "view_template.html"


def test_output_matches_tradekits_loader_on_a_tradekit_view() -> None:
    # view_template.tradekit.html is what tradekit/tools/_fs_view.load_view
    # returned for view_template.html at FinSharpe/finsharpe-mcp@82cc856,
    # written as UTF-8 bytes. The kit script has changed since (0.1.1), so the
    # one tradekit inlined gives way to today's; everything around it must match.
    tradekit = (FIXTURES / "view_template.tradekit.html").read_bytes()
    before, opening, rest = tradekit.partition(b"<script>\n")
    views_own = b'\n(function(){\n  "use strict";\n  var esc=FS.esc'
    assert opening and rest.count(views_own) == 1
    expected = before + opening + fv.FS_KIT_JS.encode("utf-8") + rest[rest.index(views_own):]
    assert fv.load_view(TEMPLATE).encode("utf-8") == expected
    assert fv.fill_view(TEMPLATE.read_bytes().decode("utf-8"), "t").encode("utf-8") == expected


def test_a_crlf_checkout_of_a_view_gives_the_same_output() -> None:
    # tradekit read views as text (universal newlines); load_view does too
    crlf = TEMPLATE.read_bytes().replace(b"\n", b"\r\n")
    p = FIXTURES.parent / ".crlf_view.html"
    try:
        p.write_bytes(crlf)
        assert fv.load_view(p) == fv.load_view(TEMPLATE)
    finally:
        p.unlink()


def test_each_placeholder_is_filled_once_and_comments_stripped() -> None:
    out = fv.load_view(TEMPLATE)
    for placeholder in ("/*__FS_TOKENS__*/", "/*__FS_KIT_CSS__*/", "/*__FS_KIT_JS__*/"):
        assert placeholder not in out
    assert out.count(fv.FS_TOKENS_INLINE) == 1
    assert out.count(fv.FS_KIT_CSS_INLINE) == 1
    assert out.count(fv.FS_KIT_JS) == 1
    assert "Source of truth" not in out           # the token sheet's header comment
    assert fv.FS_KIT_INTL_JS not in out


_GOOD = "<style>/*__FS_TOKENS__*/\n/*__FS_KIT_CSS__*/</style><script>/*__FS_KIT_JS__*/\n</script>"


@pytest.mark.parametrize("html, says", [
    (_GOOD.replace("/*__FS_TOKENS__*/", ""), "expected exactly one /*__FS_TOKENS__*/ placeholder, found 0"),
    (_GOOD.replace("/*__FS_KIT_CSS__*/", "/*__FS_KIT_CSS__*/" * 2),
     "/*__FS_KIT_CSS__*/ placeholder, found 2"),
    (_GOOD.replace("/*__FS_KIT_JS__*/", ""), "/*__FS_KIT_JS__*/ placeholder, found 0"),
    (_GOOD.replace("\n</script>", "/*__FS_KIT_INTL_JS__*/" * 2 + "</script>"), "at most one"),
    (_GOOD.replace("<script>", "<script>/*__FS_KIT_INTL_JS__*/"), "must come after"),
])
def test_a_view_with_a_bad_placeholder_is_refused(html: str, says: str) -> None:
    with pytest.raises(RuntimeError, match=r"^my_view\.html: ") as e:
        fv.fill_view(html, "my_view.html")
    assert says in str(e.value)


def test_the_intl_placeholder_is_optional_and_filled_after_the_kit() -> None:
    out = fv.fill_view(_GOOD.replace("\n</script>", "\n/*__FS_KIT_INTL_JS__*/\n</script>"))
    assert out.index(fv.FS_KIT_JS) < out.index(fv.FS_KIT_INTL_JS)
    assert "__FS_KIT_INTL_JS__" not in out
    assert "__FS_KIT_INTL_JS__" not in fv.fill_view(_GOOD)


def test_font_csp_domains_are_plain_data() -> None:
    assert fv.FONT_RESOURCE_DOMAINS == ("https://fonts.googleapis.com", "https://fonts.gstatic.com")


def test_the_package_does_not_depend_on_fastmcp() -> None:
    # every requirement belongs to an extra: the runtime needs nothing
    for req in metadata.requires("finsharpe-views") or []:
        assert "extra ==" in req, req
    for src in Path(fv.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(src.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert not any(a.name.split(".")[0] == "fastmcp" for a in node.names), src.name
            elif isinstance(node, ast.ImportFrom):
                assert (node.module or "").split(".")[0] != "fastmcp", src.name
