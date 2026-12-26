"""The MCP Apps view kit shared by FinSharpe MCP servers.

A view is a self-contained HTML file with placeholders, filled once at import by
:func:`fill_view` (or :func:`load_view` for a file):

* ``/*__FS_TOKENS__*/`` at the top of its ``<style>``: ``fs_tokens.css``, the
  design tokens, so every view reads the same ``--fs-*`` variables;
* ``/*__FS_KIT_CSS__*/`` right after it: ``fs_view_kit.css``, the kit
  stylesheet (masthead, pill tabs, cards, tables, chips, KPI tiles, the
  segmented control, notices, form controls, the error overlay);
* ``/*__FS_KIT_JS__*/`` at the top of its ``<script>``: ``fs_view_kit.js``, the
  kit runtime, one global ``FS`` with the formatters, the masthead and tab
  builders, canvas charts and the one MCP Apps bridge;
* optionally ``/*__FS_KIT_INTL_JS__*/`` after the kit script:
  ``fs_view_kit_intl.js``, which adds to ``FS`` the formatters a server outside
  India needs (money in any currency, Western grouping, compact K / M / B,
  stamps in ET, UTC or a market's own zone) and changes nothing already there.

The first three are required exactly once each, the fourth at most once and
only after the kit script; anything else raises, so a view that lost one fails
at import rather than shipping unstyled or without its bridge.

The two sheets are inlined with their comments stripped (the token sheet's
header names repositories and a product, and the same views render inside
client chats, white-label). The scripts keep their comments, which are the API
docs and name no brand or vendor.

The two sheets are byte-identical to the copies tradekit and opstra served
before this package existed; the kit script was too until 0.1.1, which reports
the error overlay's height. ``ASSET_SHA256`` pins all three and a test checks it.

The one external load of a view is Inter from Google Fonts: a view's ``ui://``
resource must declare :data:`FONT_RESOURCE_DOMAINS` in
``_meta.ui.csp.resourceDomains``. This package does not depend on FastMCP;
build the CSP with your own version, e.g.
``AppConfig(csp=ResourceCSP(resource_domains=list(FONT_RESOURCE_DOMAINS)))``.
"""

from __future__ import annotations

import re
from importlib import resources
from os import PathLike
from pathlib import Path

__version__ = "0.1.1"


def _asset(name: str) -> str:
    raw = resources.files(__name__).joinpath("assets").joinpath(name).read_bytes()
    return raw.decode("utf-8")


FS_TOKENS_PLACEHOLDER = "/*__FS_TOKENS__*/"
FS_KIT_CSS_PLACEHOLDER = "/*__FS_KIT_CSS__*/"
FS_KIT_JS_PLACEHOLDER = "/*__FS_KIT_JS__*/"
FS_KIT_INTL_JS_PLACEHOLDER = "/*__FS_KIT_INTL_JS__*/"

# asset file -> its sha256 as committed (LF line endings)
ASSET_SHA256: dict[str, str] = {
    "fs_tokens.css": "181f7182b595cf65f49b8788c241a24fe512e55ddda6a1bd9ae7a670fba0eecd",
    "fs_view_kit.css": "2d4d22489d0119adcd34e5ec0a1e6db46d79166ee380bde59ed8d35a1a8abc63",
    "fs_view_kit.js": "2b5ae81c7a9bb06bc92d4a0fb915bc94a59c5b138c1b45ba0e02f2cf8a8ae7d4",
}

FS_TOKENS_CSS = _asset("fs_tokens.css")
FS_KIT_CSS = _asset("fs_view_kit.css")
FS_KIT_JS = _asset("fs_view_kit.js")
FS_KIT_INTL_JS = _asset("fs_view_kit_intl.js")

_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_TRAILING_SPACE = re.compile(r"[ \t]+$", re.MULTILINE)
_BLANK_LINES = re.compile(r"\n{2,}")


def strip_css_comments(css: str) -> str:
    """``css`` without its comments, or the padding and blank lines they leave.

    Safe only for a sheet with no string or ``url()`` that could hold a ``/*``,
    which a test pins for both sheets.
    """
    bare = _TRAILING_SPACE.sub("", _CSS_COMMENT.sub("", css))
    return _BLANK_LINES.sub("\n", bare).strip() + "\n"


# What a view actually inlines: every rule of each sheet, none of its prose.
FS_TOKENS_INLINE = strip_css_comments(FS_TOKENS_CSS)
FS_KIT_CSS_INLINE = strip_css_comments(FS_KIT_CSS)
FS_KIT_JS_INLINE = FS_KIT_JS
FS_KIT_INTL_JS_INLINE = FS_KIT_INTL_JS

# placeholder -> what replaces it, in the order they are filled
_REQUIRED = (
    (FS_TOKENS_PLACEHOLDER, FS_TOKENS_INLINE),
    (FS_KIT_CSS_PLACEHOLDER, FS_KIT_CSS_INLINE),
    (FS_KIT_JS_PLACEHOLDER, FS_KIT_JS_INLINE),
)

# Origins the Google Fonts <link> needs: the stylesheet host and the font host.
FONT_RESOURCE_DOMAINS: tuple[str, ...] = ("https://fonts.googleapis.com", "https://fonts.gstatic.com")


def fill_view(html: str, name: str = "view") -> str:
    """``html`` with the tokens and the kit inlined; ``name`` labels errors.

    Raises ``RuntimeError`` if a required placeholder is missing or repeated,
    if the intl placeholder is repeated, or if it comes before the kit script
    it extends. For a view without the intl placeholder the output is byte for
    byte what tradekit's ``load_view`` produced, but for the kit script, which
    0.1.1 changed.
    """
    for placeholder, _inline in _REQUIRED:
        count = html.count(placeholder)
        if count != 1:
            raise RuntimeError(f"{name}: expected exactly one {placeholder} placeholder, found {count}")
    intl = html.count(FS_KIT_INTL_JS_PLACEHOLDER)
    if intl > 1:
        raise RuntimeError(f"{name}: expected at most one {FS_KIT_INTL_JS_PLACEHOLDER} placeholder, found {intl}")
    if intl and html.index(FS_KIT_INTL_JS_PLACEHOLDER) < html.index(FS_KIT_JS_PLACEHOLDER):
        raise RuntimeError(f"{name}: {FS_KIT_INTL_JS_PLACEHOLDER} must come after {FS_KIT_JS_PLACEHOLDER}")
    # Placeholders are all counted before any is replaced, so text an asset
    # brings in can never be mistaken for one.
    for placeholder, inline in _REQUIRED:
        html = html.replace(placeholder, inline)
    if intl:
        html = html.replace(FS_KIT_INTL_JS_PLACEHOLDER, FS_KIT_INTL_JS_INLINE)
    return html


def load_view(path: str | PathLike[str]) -> str:
    """Read a view's HTML file (UTF-8) and :func:`fill_view` it."""
    p = Path(path)
    return fill_view(p.read_text(encoding="utf-8"), p.name)


__all__ = [
    "ASSET_SHA256",
    "FONT_RESOURCE_DOMAINS",
    "FS_KIT_CSS",
    "FS_KIT_CSS_INLINE",
    "FS_KIT_CSS_PLACEHOLDER",
    "FS_KIT_INTL_JS",
    "FS_KIT_INTL_JS_INLINE",
    "FS_KIT_INTL_JS_PLACEHOLDER",
    "FS_KIT_JS",
    "FS_KIT_JS_INLINE",
    "FS_KIT_JS_PLACEHOLDER",
    "FS_TOKENS_CSS",
    "FS_TOKENS_INLINE",
    "FS_TOKENS_PLACEHOLDER",
    "__version__",
    "fill_view",
    "load_view",
    "strip_css_comments",
]
