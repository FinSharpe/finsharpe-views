# finsharpe-views

The MCP Apps view kit shared by FinSharpe MCP servers: the design tokens, the
kit stylesheet and script that every `ui://` report view is built on, the
placeholder loader that inlines them, an optional international formatter
script, and a browser test harness (a fake MCP Apps host in Chromium) with the
contracts every view must keep.

Before v0.1.0 the kit lived in `mcps/finsharpe-mcp/tradekit/tools/` and was
copied byte for byte into `opstra/views/` (finsharpe-mcp ADR-0010). The third
server with views, finsharpe-global-mcp, takes it from here instead
(FinSharpe/finsharpe-global-mcp#50), and tradekit and opstra move onto it in
FinSharpe/finsharpe-mcp#139 without any change to their served HTML.

## Install

Pin an exact commit, as with `finsharpe-call-records`:

```toml
dependencies = ["finsharpe-views @ git+https://github.com/FinSharpe/finsharpe-views@<sha>"]
# and for the browser tests
dev = ["finsharpe-views[testing] @ git+https://github.com/FinSharpe/finsharpe-views@<sha>"]
```

The runtime has no dependencies, and deliberately not FastMCP: consumers pin
different FastMCP versions (tradekit 3.2.4, global 3.4.11). Python 3.10 or
newer (the lowest floor a consumer declares); developed and tested on 3.12.

## Use

A view is an HTML file with placeholders. Fill it once at import:

```python
from pathlib import Path
from fastmcp.apps import AppConfig, ResourceCSP     # your FastMCP, not ours
from finsharpe_views import FONT_RESOURCE_DOMAINS, load_view

STOCK_VIEW = load_view(Path(__file__).parent / "stock_report.html")
APP = AppConfig(csp=ResourceCSP(resource_domains=list(FONT_RESOURCE_DOMAINS)))
```

| Placeholder | Filled with | Rule |
|---|---|---|
| `/*__FS_TOKENS__*/` | `fs_tokens.css`, comments stripped | exactly once, top of `<style>` |
| `/*__FS_KIT_CSS__*/` | `fs_view_kit.css`, comments stripped | exactly once, after the tokens |
| `/*__FS_KIT_JS__*/` | `fs_view_kit.js` | exactly once, top of `<script>` |
| `/*__FS_KIT_INTL_JS__*/` | `fs_view_kit_intl.js` | optional, at most once, after the kit script |

Anything else raises `RuntimeError` naming the view, so a broken view fails at
import. `fill_view(html, name)` does the same for HTML you already hold. For a
view without the intl placeholder the output is byte for byte what tradekit's
`_fs_view.load_view` produced, but for the kit script, which 0.1.1 changed (a
test pins it on tradekit's `view_template.html`).

The kit's API is documented at the top of `fs_view_kit.js`, its class
vocabulary at the top of `fs_view_kit.css`. `tests/fixtures/view_template.html`
is a complete small view to copy, and `tests/fixtures/intl_view.html` a small
one using the intl script.

Views are white-label: the inlined assets name no brand, product or vendor
(tested), because the same views render inside client chat UIs.

### International formatters (`fs_view_kit_intl.js`)

For servers outside India. It adds to `FS` and changes nothing the kit already
defines (`FS.num` keeps Indian grouping, `FS.fstamp` keeps reading IST):

| Function | Example |
|---|---|
| `FS.wnum(n, dp)` | `1,234,567.89` |
| `FS.money(n, ccy, dp)` | `$1,234.50`, `€1,234.50`, `¥1,235`, `CA$1,234.50`; `GBX` / `GBp` as pence: `1,234.6p` |
| `FS.compact(n, dp=1)` | `950`, `1.2K`, `3.5M`, `1.2B`, `5T` (999,950 is `1M`) |
| `FS.cmoney(n, ccy, dp=1)` | `$1.2B`, `−€3.4M`, `1.2Kp` |
| `FS.ccy(ccy)` | `$`, `p`, `""` for an unknown code |
| `FS.zstamp(t, zone, label)` | `15 Jan 2026, 16:00 ET`; zone `ET`, `UTC`, `local` or an IANA zone |
| `FS.zdate(t, zone)` | `15 Jul 2026` |

Missing values show the kit's dash, negatives a true minus. Stamps take an
instant (ISO with `Z` or an offset, or epoch ms; an ISO time without one is read
as UTC), and output never depends on the viewer's locale.

## Testing your views

`finsharpe_views.testing` (install the `testing` extra and
`python -m playwright install chromium`) gives any server the fake host and the
contracts:

```python
import pytest
from finsharpe_views import testing as t

@pytest.fixture(scope="module")
def browser():
    with t.chromium("MYSERVER_REQUIRE_BROWSER_TESTS") as b:
        yield b

@pytest.mark.parametrize("hidden", t.HIDDEN_STYLES)
def test_no_height_without_a_width(browser, hidden):
    t.check_no_height_without_width(browser, STOCK_VIEW, sample_payload(), hidden, min_height=600)

def test_payload_strings_are_never_markup(browser):
    t.check_payload_strings_are_never_markup(browser, STOCK_VIEW, sample_payload())
```

The checks: `check_no_height_without_width` (no size report before the frame
has a usable width, then exactly one, FinSharpe/finsharpe-mcp#76),
`check_reports_height` (and again after a tab switch),
`check_one_height_per_result` (one size report after every tool result, even an
unchanged one), `check_error_height` (give it a payload the view answers with its
error overlay: the frame fits the text at every width, neither cut off nor left
empty),
`check_payload_strings_are_never_markup` (FinSharpe/finsharpe-mcp#72),
`check_links_open_through_host` (`ui/open-link` only) and
`check_masthead_chip_beside_figure` (360px and wider). The lower-level pieces
(`open_view`, `view_page`, `settle`, `click`, `rendered`, `idle`, `poison`,
`push_result`, `heights_since_result`, `set_width`, `overlay_text`,
`view_height`)
are exported for a view's own tests; none of them sleeps.

Without Playwright or a launchable Chromium the browser tests skip. Set
`FINSHARPE_VIEWS_REQUIRE_BROWSER_TESTS=1` (or the variable you pass to
`chromium()`) in CI and a skip becomes a failure. Install `fonts-inter` on a
Linux runner: the harness strips the Google Fonts link, so Inter must resolve
locally for the layout checks to measure the font the views ship with.

## The assets

| File | sha256 (LF, as served) |
|---|---|
| `fs_tokens.css` | `181f7182b595cf65f49b8788c241a24fe512e55ddda6a1bd9ae7a670fba0eecd` |
| `fs_view_kit.css` | `2d4d22489d0119adcd34e5ec0a1e6db46d79166ee380bde59ed8d35a1a8abc63` |
| `fs_view_kit.js` | `2b5ae81c7a9bb06bc92d4a0fb915bc94a59c5b138c1b45ba0e02f2cf8a8ae7d4` |

The two sheets are the files at FinSharpe/finsharpe-mcp@82cc856
(`tradekit/tools/`, and the identical copies in `opstra/views/`). The script was
too until 0.1.1, which made a view report the height its error overlay needs and
one height after every tool result. Hashed as committed. A Windows
checkout with `core.autocrlf=true` shows CRLF bytes and other hashes; this repo
pins LF in `.gitattributes`. `ASSET_SHA256` exports the table, and
`tests/test_assets.py` fails on any byte of difference. A change to a moved
asset is a new release, and changes the served HTML of every consumer that
takes it, so it needs a `ui://` URI bump there.

### finsharpe-quant's `fs_tokens.css`

Checked 2026-12-15: `mcps/finsharpe-quant/src/finsharpe_quant/tools/backtest/fs_tokens.css`
is **the same file**, byte for byte (sha256 `181f7182...` as committed). Its
three backtest views and the portfolio frontier view fill the same
`/*__FS_TOKENS__*/` placeholder through quant's own `_view_assets.py` (with a
logo placeholder of its own), but use their own view code, not this kit's
stylesheet or script, so only the token sheet could move here. That is not in this release; when quant next touches its views it
can take `FS_TOKENS_CSS` from this package and drop its copy.

## Development

```powershell
uv venv --python 3.12
uv pip install -e ".[dev]"
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\ruff check .
.venv\Scripts\mypy
.venv\Scripts\python -m pytest
```

CI (`.github/workflows/tests.yml`) builds the wheel, checks it ships all four
assets, installs it (not editable), and runs ruff, mypy strict and the suite
with Chromium and Inter installed and browser skips turned into failures.
