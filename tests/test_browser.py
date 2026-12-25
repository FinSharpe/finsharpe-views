"""The kit in Chromium, through finsharpe_views.testing: the harness's own
self-test on a tradekit view, the contracts on it and on an intl view, and the
intl formatters."""

from __future__ import annotations

import math
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

import finsharpe_views as fv
from finsharpe_views import testing as t

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Page

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with t.chromium() as b:
        yield b


def template_payload() -> dict[str, Any]:
    d, k, v, ix = date(2021, 10, 11), 0, 100.0, 100.0
    dates: list[str] = []
    value: list[float] = []
    index: list[float | None] = []
    while d <= date(2026, 10, 9):
        if d.weekday() < 5:
            k += 1
            v *= 1 + 0.0005 + 0.0036 * math.sin(k / 7.0)
            ix *= 1 + 0.0004 + 0.0024 * math.sin(k / 9.0)
            if k % 5 == 0:
                dates.append(d.isoformat())
                value.append(round(v, 2))
                index.append(round(ix, 2) if k > 60 else None)    # a late start: a null gap
        d += timedelta(days=1)
    return {"kind": "example", "name": "Example Holdings Ltd.", "code": "EXAMPLE",
            "category": "Diversified", "price": 1234.5, "change_pct": 0.57, "as_of": "2026-10-09",
            "series": {"dates": dates, "value": value, "index": index},
            "rows": [{"label": "Alpha", "weight_pct": 40, "return_pct": 12.3},
                     {"label": "Beta", "weight_pct": 35, "return_pct": -4.1}]}


def intl_payload() -> dict[str, Any]:
    return {"kind": "quote", "name": "Example Plc", "symbol": "EXM", "exchange": "LSE",
            "price": 1234.5, "currency": "GBX", "change_pct": -1.25, "as_of": "2026-07-01T15:30:00Z",
            "zone": "Europe/London", "market_cap": 12_345_678_900, "volume": 3_456_789}


TEMPLATE = fv.load_view(FIXTURES / "view_template.html")
INTL = fv.load_view(FIXTURES / "intl_view.html")
VIEWS = {"template": (TEMPLATE, template_payload), "intl": (INTL, intl_payload)}


# --------------------------------------------------------------------------- #
# the harness self-test: tradekit's template view renders a sample payload    #
# --------------------------------------------------------------------------- #
def test_the_view_template_renders_a_sample_payload(browser: Browser) -> None:
    with t.view_page(browser, TEMPLATE, template_payload()) as vp:
        g = vp.guest
        g.wait_for_selector(".hero-stamp")
        assert g.inner_text(".hero-title") == "Example Holdings Ltd."
        assert g.inner_text(".hero-sub") == "EXAMPLE \u00b7 Diversified"
        assert g.inner_text(".hero-figure") == "\u20b91,234.50"
        assert g.inner_text(".delta") == "\u25b2 0.57%"
        assert g.inner_text(".hero-stamp") == "As of 9 Oct 2026"
        one_year = g.evaluate("FS.el('cGrowth').__fs.N")
        t.click(vp, "#period button[data-v='Max']")
        assert g.evaluate("FS.el('cGrowth').__fs.N") > one_year > 40
        assert g.get_attribute("#period button[data-v='Max']", "aria-pressed") == "true"
        t.click(vp, "#tab-dt")
        assert g.eval_on_selector_all("#bars .wbar", "els=>els.length") == 2
        sizes = t.settle(vp)
        assert sizes[-1] == t.body_height(g)
        assert g.evaluate("FS.stats()") == {"rendered": 1, "reported": len(sizes), "height": sizes[-1]}
        t.push_result(vp, template_payload())
        assert g.evaluate("FS.stats().rendered") == 2       # a second tool result counts again
        assert not vp.errors, vp.errors


def test_the_intl_view_renders_through_its_placeholder(browser: Browser) -> None:
    with t.view_page(browser, INTL, intl_payload()) as vp:
        g = vp.guest
        g.wait_for_selector(".hero-stamp")
        assert g.inner_text(".hero-figure") == "1,234.5p"
        assert g.inner_text(".hero-stamp") == "As of 1 Jul 2026, 16:30 GMT+1"
        assert g.eval_on_selector_all(".kpi .v", "els=>els.map(e=>e.textContent)") == ["12.3Bp", "3.5M"]
        assert not vp.errors, vp.errors


# --------------------------------------------------------------------------- #
# the contracts, on both views                                                #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("view", list(VIEWS))
@pytest.mark.parametrize("hidden", t.HIDDEN_STYLES)
def test_no_height_without_a_width(browser: Browser, view: str, hidden: str) -> None:
    html, payload = VIEWS[view]
    t.check_no_height_without_width(browser, html, payload(), hidden, min_height=200)


@pytest.mark.parametrize("view", list(VIEWS))
def test_a_normal_frame_reports_its_height(browser: Browser, view: str) -> None:
    html, payload = VIEWS[view]
    t.check_reports_height(browser, html, payload())


@pytest.mark.parametrize("view", list(VIEWS))
def test_payload_strings_are_never_markup(browser: Browser, view: str) -> None:
    html, payload = VIEWS[view]
    t.check_payload_strings_are_never_markup(browser, html, payload())


@pytest.mark.parametrize("view", list(VIEWS))
@pytest.mark.parametrize("width", [360, 412])
def test_the_masthead_chip_stays_beside_its_figure(browser: Browser, view: str, width: int) -> None:
    html, payload = VIEWS[view]
    t.check_masthead_chip_beside_figure(browser, html, payload(), width)


@pytest.mark.parametrize("view", list(VIEWS))
def test_every_result_is_followed_by_one_height(browser: Browser, view: str) -> None:
    html, payload = VIEWS[view]
    t.check_one_height_per_result(browser, html, payload())


# --------------------------------------------------------------------------- #
# the error overlay's height                                                  #
# --------------------------------------------------------------------------- #
SHORT = "This fund was not found."
LONG = ("This issue is not in today's IPO feed. The feed lists only the issues that are open for bidding or opening "
        "next, and drops an issue once its bidding closes, so a past issue cannot be shown here. ") * 3


def error(message: str) -> dict[str, Any]:
    return {"kind": "error", "error": message}


def empty_height(browser: Browser, html: str, width: int) -> int:
    """How tall the page under the overlay is: the view before any data."""
    with t.view_page(browser, html, error(SHORT), f"width:{width}px;height:150px", width=width) as vp:
        return t.body_height(vp.guest)


@pytest.mark.parametrize("view", list(VIEWS))
@pytest.mark.parametrize("message", [SHORT, LONG], ids=["short", "long"])
def test_an_error_gets_the_height_its_text_needs(browser: Browser, view: str, message: str) -> None:
    html, _ = VIEWS[view]
    empty = empty_height(browser, html, 540)
    with t.view_page(browser, html, error(message), "width:540px;height:150px", width=600) as vp:
        sizes = t.heights_since_result(vp)
        text = t.overlay_text(vp.guest)
        assert text and sizes == [text["need"]], (sizes, text)
        assert (sizes[0] > empty) == (message is LONG), (sizes, empty)      # one error taller than the empty page
    t.check_error_height(browser, html, error(message))
    t.check_one_height_per_result(browser, html, error(message))


def test_an_error_that_wraps_to_more_lines_gets_more_height(browser: Browser) -> None:
    with t.view_page(browser, TEMPLATE, error(LONG), "width:540px;height:150px", width=600) as vp:
        wide = t.heights_since_result(vp)
        t.set_width(vp, 360)
        both = t.heights_since_result(vp)
        assert len(both) == 2 and both[0] == wide[0] < both[1], both         # one height for each width
        text = t.overlay_text(vp.guest)
        assert text and text["top"] >= 0 and text["bottom"] <= text["frame"] == both[1], (both, text)


@pytest.mark.parametrize("hidden", t.HIDDEN_STYLES)
def test_an_error_in_a_frame_without_a_width_posts_once_it_has_one(browser: Browser, hidden: str) -> None:
    t.check_no_height_without_width(browser, TEMPLATE, error(LONG), hidden)


def test_the_height_follows_the_view_between_an_error_and_data(browser: Browser) -> None:
    with t.view_page(browser, TEMPLATE, error(LONG)) as vp:
        g = vp.guest
        failed = t.heights_since_result(vp)
        t.push_result(vp, template_payload())
        assert t.overlay_text(g) is None
        assert t.heights_since_result(vp) == [t.body_height(g)]
        t.push_result(vp, error(LONG))
        assert t.heights_since_result(vp) == failed
        # the report under the overlay is taller than the frame now: no scrollbar for it
        assert t.body_height(g) > failed[0]
        assert g.evaluate("getComputedStyle(document.documentElement).overflowY") == "hidden"
        # hidden by the view itself, with no tool result to report after
        g.evaluate("FS.overlay(false)")
        assert t.settle(vp)[-1] == t.body_height(g) > failed[0]
        assert g.evaluate("getComputedStyle(document.documentElement).overflowY") == "auto"
        assert not vp.errors, vp.errors


def test_an_error_shown_or_reflowed_after_the_result_is_measured_again(browser: Browser) -> None:
    with t.view_page(browser, TEMPLATE, template_payload()) as vp:
        g = vp.guest
        t.settle(vp)
        g.evaluate("m => FS.overlay('Cannot render report', m)", SHORT)
        short = t.settle(vp)[-1]
        assert short == t.view_height(g) < t.body_height(g)
        # the text grows at the same width, as when the web font replaces the fallback
        g.evaluate("document.querySelector('.overlay p').style.fontSize = '40px'")
        assert t.settle(vp)[-1] == t.view_height(g) > short
        assert not vp.errors, vp.errors


def test_links_open_through_the_host(browser: Browser) -> None:
    t.check_links_open_through_host(browser)


# --------------------------------------------------------------------------- #
# the intl formatters                                                         #
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def kit(browser: Browser) -> Iterator[Page]:
    """A page with the kit and the intl script loaded, nothing else."""
    page = browser.new_page()
    page.set_content("<!doctype html><html><body><script>" + fv.FS_KIT_JS + "\nwindow.__core = Object.keys(FS);\n"
                     + fv.FS_KIT_INTL_JS + "</script></body></html>")
    yield page
    page.close()


M = "\u2212"      # the true minus
NA = "\u2014"     # what every formatter shows for a missing value

CASES = [
    # Western grouping
    ("FS.wnum(1234567.891)", "1,234,567.89"),
    ("FS.wnum(1234567.891, 0)", "1,234,568"),
    ("FS.wnum(-1234.5, 2)", M + "1,234.50"),
    ("FS.wnum(-0.001, 2)", "0.00"),
    ("FS.wnum(null)", NA),
    ("FS.wnum(NaN)", NA),
    # money
    ("FS.money(1234.5, 'USD')", "$1,234.50"),
    ("FS.money(-1234.5, 'usd')", M + "$1,234.50"),
    ("FS.money(1234.5, 'EUR')", "\u20ac1,234.50"),
    ("FS.money(12.345, 'GBP')", "\u00a312.35"),
    ("FS.money(1234.5, 'JPY')", "\u00a51,235"),
    ("FS.money(1234.5, 'CAD')", "CA$1,234.50"),
    ("FS.money(1234.5, 'INR')", "\u20b91,234.50"),
    ("FS.money(1234.5, 'USD', 0)", "$1,235"),
    ("FS.money(1234.56, 'GBX')", "1,234.6p"),
    ("FS.money(45, 'GBp')", "45.0p"),
    ("FS.money(-45, 'GBX', 2)", M + "45.00p"),
    ("FS.money(1234.5, 'XYZ')", "1,234.50 XYZ"),
    ("FS.money(1234.5)", "1,234.50"),
    ("FS.money(undefined, 'USD')", NA),
    # a currency that is not a code is never echoed (it may come from a payload)
    ("FS.money(1, '<b>x</b>')", "1.00"),
    ("FS.cmoney(1234, '<img src=x>')", "1.2K"),
    ("FS.ccy('<b>')", ""),
    # compact
    ("FS.compact(950)", "950"),
    ("FS.compact(999.96)", "1K"),
    ("FS.compact(1234)", "1.2K"),
    ("FS.compact(1000)", "1K"),
    ("FS.compact(3456789)", "3.5M"),
    ("FS.compact(999950)", "1M"),
    ("FS.compact(1.2e9)", "1.2B"),
    ("FS.compact(5e12)", "5T"),
    ("FS.compact(-3456789, 2)", M + "3.46M"),
    ("FS.compact(-0.01)", "0"),
    ("FS.compact(null)", NA),
    ("FS.cmoney(1.234e9, 'USD')", "$1.2B"),
    ("FS.cmoney(-3.4e6, 'EUR')", M + "\u20ac3.4M"),
    ("FS.cmoney(1234, 'GBX')", "1.2Kp"),
    ("FS.cmoney(1234, 'XYZ')", "1.2K XYZ"),
    ("FS.ccy('USD')", "$"),
    ("FS.ccy('GBX')", "p"),
    ("FS.ccy('XYZ')", ""),
    # stamps: New York on both sides of the US clock change, UTC, a market's zone
    ("FS.zstamp('2026-01-15T21:00:00Z', 'ET')", "15 Jan 2026, 16:00 ET"),
    ("FS.zstamp('2026-07-15T20:00:00Z', 'ET')", "15 Jul 2026, 16:00 ET"),
    ("FS.zstamp('2026-03-09T00:30:00Z', 'ET')", "8 Mar 2026, 20:30 ET"),
    ("FS.zstamp('2026-07-15T16:00:00-04:00', 'UTC')", "15 Jul 2026, 20:00 UTC"),
    ("FS.zstamp('2026-07-15 20:00', 'UTC')", "15 Jul 2026, 20:00 UTC"),
    ("FS.zstamp('2026-07-15T23:59:00+0530', 'utc')", "15 Jul 2026, 18:29 UTC"),
    ("FS.zstamp(Date.UTC(2026, 0, 2, 0, 5), 'UTC')", "2 Jan 2026, 00:05 UTC"),
    ("FS.zstamp('2026-01-15T08:00:00Z', 'Europe/London')", "15 Jan 2026, 08:00 GMT"),
    ("FS.zstamp('2026-07-15T08:00:00Z', 'Europe/London', 'London')", "15 Jul 2026, 09:00 London"),
    ("FS.zstamp('2026-07-15T08:00:00Z', 'Asia/Tokyo', 'JST')", "15 Jul 2026, 17:00 JST"),
    ("FS.zdate('2026-07-16T01:00:00Z', 'ET')", "15 Jul 2026"),
    ("FS.zstamp('not a time', 'ET')", "not a time"),
    ("FS.zstamp(null, 'ET')", ""),
    ("FS.zstamp('2026-07-15T08:00:00Z', 'Not/AZone')", "2026-07-15T08:00:00Z"),
    ("FS.zstamp('2026-07-15T08:00:00Z', 'constructor')", "2026-07-15T08:00:00Z"),
]


@pytest.mark.parametrize("expr, expected", CASES)
def test_intl_formatters(kit: Page, expr: str, expected: str) -> None:
    assert kit.evaluate(expr) == expected


def test_local_zone_stamps_use_the_viewers_zone(browser: Browser) -> None:
    ctx = browser.new_context(timezone_id="Asia/Kolkata")
    try:
        page = ctx.new_page()
        page.set_content("<script>" + fv.FS_KIT_JS + fv.FS_KIT_INTL_JS + "</script>")
        assert page.evaluate("FS.zstamp('2026-07-15T08:00:00Z', 'local')") == "15 Jul 2026, 13:30 GMT+5:30"
        assert page.evaluate("FS.zstamp('2026-07-15T08:00:00Z', 'local', 'IST')") == "15 Jul 2026, 13:30 IST"
    finally:
        ctx.close()


CORE = ["FS.num(1234567.5, 1)", "FS.inr(1234567.5)", "FS.cr(123456)", "FS.rupees(12345678)", "FS.pct(-4)",
        "FS.signpct(0.001)", "FS.fdate('2026-10-09')", "FS.fstamp('2026-10-12T12:54')", "FS.num(null)"]


def test_the_intl_script_changes_nothing_the_kit_defines(browser: Browser, kit: Page) -> None:
    core_only = browser.new_page()
    try:
        core_only.set_content("<script>" + fv.FS_KIT_JS + "</script>")
        keys = core_only.evaluate("Object.keys(FS)")
        assert kit.evaluate("window.__core") == keys
        assert kit.evaluate("n => Object.keys(FS).slice(0, n)", len(keys)) == keys
        for expr in CORE:
            assert kit.evaluate(expr) == core_only.evaluate(expr), expr
        for name in keys:
            assert kit.evaluate(f"String(FS.{name})") == core_only.evaluate(f"String(FS.{name})"), name
        added = kit.evaluate("Object.keys(FS)")[len(keys):]
        assert added == ["wnum", "money", "ccy", "compact", "cmoney", "zstamp", "zdate"]
    finally:
        core_only.close()


def test_the_intl_script_refuses_to_run_without_the_kit(browser: Browser) -> None:
    page = browser.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.set_content("<script>" + fv.FS_KIT_INTL_JS + "</script>")
        assert errors and "must come after fs_view_kit.js" in errors[0], errors
    finally:
        page.close()
