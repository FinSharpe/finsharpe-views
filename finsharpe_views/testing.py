"""A fake MCP Apps host in Chromium, and the contracts every kit view must keep.

Install with the ``testing`` extra (``finsharpe-views[testing]``: Playwright and
pytest) and a Chromium (``python -m playwright install chromium``). Importing
this module needs neither; the functions that drive a browser do.

The host (:data:`HOST`) answers ``ui/initialize`` with a light theme, pushes one
``ui/notifications/tool-result`` once the view says ``initialized`` (more with
:func:`push_result`), records every ``ui/notifications/size-changed`` height and
resizes the frame to it. Real hosts ignore a height that comes before the data,
so it also marks how many had come when each result was sent
(:func:`heights_since_result`). The view runs in a ``sandbox="allow-scripts"`` iframe, the way
client chats frame it.

The contracts, each a function over ``(browser, html, payload)``:

* :func:`check_no_height_without_width`: a frame with no usable width (zero
  wide, or ``display:none``) posts no height; once it is given a width it posts
  exactly one, equal to the view's real height (FinSharpe/finsharpe-mcp#76);
* :func:`check_reports_height`: a normal frame reports its height, and again
  after a tab switch;
* :func:`check_one_height_per_result`: every tool result is followed by exactly
  one height, even when it is the height the host already has;
* :func:`check_error_height`: a view showing its error overlay reports the
  height of that text, no less and no more, again when the frame narrows and
  widens;
* :func:`check_payload_strings_are_never_markup`: every string in the payload
  (and every label-like dict key) is replaced with markup, every tab opened and
  every chart hovered, and no injected element may exist afterwards
  (FinSharpe/finsharpe-mcp#72);
* :func:`check_links_open_through_host`: an http(s) link opens only through
  ``ui/open-link``, and nothing else becomes a link;
* :func:`check_masthead_chip_beside_figure`: at 360px (and other widths) the
  masthead's delta chip never drops to a line of its own.

Without Playwright or a launchable Chromium the browser tests skip, so a
developer machine still runs everything else. In CI a skip would turn these
contracts into a green run that exercised none of them, so with
:data:`REQUIRE_ENV` (or a server's own variable, passed as ``extra_envs``) set
to ``1`` both skips become failures.

Nothing here sleeps. The view runs in its own renderer process and the host
resizes it after every height it posts, so a fixed wait is either too short or
wasted; every helper waits on a state instead, read from ``FS.stats()``.
"""

from __future__ import annotations

import importlib
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any, NoReturn, cast

from finsharpe_views import FS_KIT_JS

if TYPE_CHECKING:
    from playwright.sync_api import Browser, ElementHandle, Frame, Page, Playwright

REQUIRE_ENV = "FINSHARPE_VIEWS_REQUIRE_BROWSER_TESTS"

# Frame styles with no usable width: a zero-size frame (still runs animation
# frames) and a hidden one (runs none).
HIDDEN_STYLES = ("width:0;height:0", "display:none;width:360px")
NORMAL_STYLE = "width:360px;height:150px"


def browser_tests_required(*extra_envs: str) -> bool:
    """Whether :data:`REQUIRE_ENV` or any of ``extra_envs`` is set to 1 / true / yes."""
    return any(
        os.environ.get(name, "").strip().lower() in {"1", "true", "yes"} for name in (REQUIRE_ENV, *extra_envs)
    )


def _skip(reason: str) -> NoReturn:
    import pytest

    pytest.skip(reason)


def _fail(reason: str) -> NoReturn:
    import pytest

    pytest.fail(reason)


def import_playwright(*extra_envs: str) -> ModuleType:
    """``playwright.sync_api``; skipped without it unless browsers are required."""
    if browser_tests_required(*extra_envs):
        return importlib.import_module("playwright.sync_api")
    try:
        return importlib.import_module("playwright.sync_api")
    except ImportError:
        _skip("Playwright is not installed (install finsharpe-views[testing])")


def launch_chromium(p: Playwright, *extra_envs: str) -> Browser:
    """The first Chromium Playwright can launch: its own, then the overrides."""
    candidates = [None, os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"), "/opt/pw-browsers/chromium"]
    errors = []
    for exe in candidates:
        if exe is not None and not Path(exe).exists():
            continue
        try:
            return p.chromium.launch(executable_path=exe)
        except Exception as exc:  # any launch failure means "try the next one"
            errors.append(f"{exe or 'bundled'}: {exc}")
    if browser_tests_required(*extra_envs):
        _fail(f"{REQUIRE_ENV} (or {', '.join(extra_envs) or 'no other variable'}) is set but no Chromium "
              "launched:\n" + "\n".join(errors))
    _skip("no Chromium that Playwright can launch")


@contextmanager
def chromium(*extra_envs: str) -> Iterator[Browser]:
    """A launched Chromium for a test module, e.g. as a module-scoped fixture::

        @pytest.fixture(scope="module")
        def browser():
            with chromium("MYSERVER_REQUIRE_BROWSER_TESTS") as b:
                yield b
    """
    sync_api = import_playwright(*extra_envs)
    with sync_api.sync_playwright() as p:
        b = launch_chromium(p, *extra_envs)
        try:
            yield b
        finally:
            b.close()


# --------------------------------------------------------------------------- #
# the fake host                                                               #
# --------------------------------------------------------------------------- #
HOST = """<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<style>html,body{margin:0;padding:0;} iframe{border:0;display:block;}</style></head>
<body><iframe id="f" sandbox="allow-scripts" style="%(style)s"></iframe>
<script>
var f=document.getElementById('f');var PAYLOAD=%(payload)s;
window.__sizes=[];window.__marks=[];window.__sent=false;
function pushResult(p){window.__marks.push(window.__sizes.length);f.contentWindow.postMessage({jsonrpc:'2.0',method:'ui/notifications/tool-result',params:{structuredContent:p,content:[]}},'*');}
window.addEventListener('message',function(ev){var m=ev.data;if(!m||m.jsonrpc!=='2.0')return;
  if(m.method==='ui/initialize'){f.contentWindow.postMessage({jsonrpc:'2.0',id:m.id,result:{protocolVersion:'2026-01-26',hostContext:{theme:'light'},hostInfo:{name:'test-host',version:'1'}}},'*');}
  else if(m.method==='ui/notifications/initialized'){pushResult(PAYLOAD);window.__sent=true;}
  else if(m.method==='ui/notifications/size-changed'){window.__sizes.push(m.params.height);f.style.height=m.params.height+'px';}
});
f.srcdoc=%(html)s;
</script></body></html>"""

# A host that only answers the handshake and ui/open-link, recording each URL.
LINK_HOST = """<!doctype html><html><body><iframe id="f" sandbox="allow-scripts" style="width:360px;height:200px"></iframe>
<script>
var f=document.getElementById('f');window.__asked=[];window.__flushed=0;
window.addEventListener('message',function(ev){var m=ev.data;if(!m||m.jsonrpc!=='2.0')return;
  if(m.method==='ui/initialize'){f.contentWindow.postMessage({jsonrpc:'2.0',id:m.id,result:{protocolVersion:'2026-01-26',hostContext:{theme:'light'}}},'*');}
  else if(m.method==='ui/open-link'){window.__asked.push(m.params.url);f.contentWindow.postMessage({jsonrpc:'2.0',id:m.id,result:{}},'*');}
  else if(m.method==='test/flush'){window.__flushed=m.params.n;}
});
f.srcdoc=%(html)s;
</script></body></html>"""

_FONT_LINKS = re.compile(r"<link[^>]+fonts\.(?:googleapis|gstatic)\.com[^>]*>")


def strip_font_links(html: str) -> str:
    """``html`` without its Google Fonts links. The font is a view's one external
    load: with no network it arrives late or never and adds a legitimate second
    height report, so the harness removes it."""
    return _FONT_LINKS.sub("", html)


def js_literal(o: Any) -> str:
    """``o`` as a JSON literal that is safe inside an inline ``<script>``."""
    return json.dumps(o).replace("</", "<\\/")


@dataclass
class ViewPage:
    """A host page with a view in its frame, and the page errors the view raised."""

    page: Page
    errors: list[str] = field(default_factory=list)

    @property
    def guest(self) -> Frame:
        return self.page.frames[1]

    def close(self) -> None:
        self.page.close()


def open_view(browser: Browser, html: str, payload: Any, style: str = NORMAL_STYLE, width: int = 360) -> ViewPage:
    """Load a filled view into the fake host and wait until it has rendered
    ``payload``. Close the returned page (or use :func:`view_page`)."""
    page = browser.new_page(viewport={"width": width, "height": 800})
    vp = ViewPage(page)
    page.on("pageerror", lambda e: vp.errors.append(str(e)))
    page.set_content(HOST % {"payload": js_literal(payload), "html": js_literal(strip_font_links(html)),
                             "style": style})
    page.wait_for_function("window.__sent===true")
    rendered(vp.guest)
    return vp


@contextmanager
def view_page(browser: Browser, html: str, payload: Any, style: str = NORMAL_STYLE,
              width: int = 360) -> Iterator[ViewPage]:
    """:func:`open_view` as a context manager that closes the page."""
    vp = open_view(browser, html, payload, style, width)
    try:
        yield vp
    finally:
        vp.close()


# --------------------------------------------------------------------------- #
# waiting on states, never on the clock                                       #
# --------------------------------------------------------------------------- #
# Frame conditions poll on an interval: a display:none frame runs no animation
# frames, so Playwright's default rAF polling never returns there. This is how
# often a condition is checked, not how long anything is waited for.
POLL_MS = 25

# The view's work that no message drives waits on the font promise and on
# animation frames: rerender() is a rAF, and ResizeObserver callbacks run in
# the frame after a layout change. Two frames after the fonts settle, all of it
# has run, and FS.stats() says what it amounted to.
_IDLE = """async frames => {
  await document.fonts.ready;
  if (frames) await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  return FS.stats();
}"""

_CLICKS = """() => {
  if (window.__clicks === undefined) {
    window.__clicks = 0;
    addEventListener('click', () => { window.__clicks++; }, true);
  }
  return window.__clicks;
}"""


def rendered(guest: Frame, n: int = 1) -> None:
    """Wait until the view has rendered its n-th tool result and laid it out."""
    guest.wait_for_function("n => typeof FS === 'object' && FS.stats().rendered >= n", arg=n, polling=POLL_MS)


def idle(guest: Frame, frames: bool = True) -> dict[str, int]:
    """Let the view run out of queued work; returns its ``FS.stats()``.

    ``frames=False`` for a display:none frame, which runs no animation frames:
    there only message-driven work can run, and it has all run by the time this
    evaluation does.
    """
    return cast("dict[str, int]", guest.evaluate(_IDLE, frames))


def settle(vp: ViewPage) -> list[int]:
    """Wait until the view and its host agree; returns every height posted.

    Agree means: the view has nothing queued, the host has received every height
    the view says it posted, the frame is as tall as the latest of them, and one
    more idle round after that resize changes nothing; then the host must hold
    exactly what the view posted. A height the resize provokes is posted inside
    a round, so a second, wrong report is in the returned list rather than
    still in flight.
    """
    guest, page, before = vp.guest, vp.page, None
    for _ in range(10):
        stats = idle(guest)
        page.wait_for_function("n => window.__sizes.length >= n", arg=stats["reported"])
        if stats["reported"]:
            guest.wait_for_function("() => window.innerHeight === FS.stats().height", polling=POLL_MS)
        if stats == before:
            sizes = cast("list[int]", page.evaluate("window.__sizes"))
            assert len(sizes) == stats["reported"], ("the host and the view disagree", sizes, stats)
            assert not sizes or sizes[-1] == stats["height"], ("the host and the view disagree", sizes, stats)
            return sizes
        before = stats
    raise AssertionError(f"the view never stopped reporting heights: {page.evaluate('window.__sizes')}")


def click(vp: ViewPage, target: str | ElementHandle) -> None:
    """Click in the view once it has settled; return once the view has handled it.

    Settled first: the host resizes the frame after each height the view posts,
    and a click aimed before that resize lands where the element used to be.
    Handled after: the frame is its own renderer process, and Playwright's click
    can return before the view has seen the event. ``target`` is a selector or
    an element handle in the view.
    """
    guest = vp.guest
    settle(vp)
    n = guest.evaluate(_CLICKS)
    if isinstance(target, str):
        guest.click(target)
    else:
        target.click()
    guest.wait_for_function("n => window.__clicks > n", arg=n, polling=POLL_MS)


def push_result(vp: ViewPage, payload: Any) -> None:
    """Send the view another tool result; return once it has rendered it."""
    n = cast(int, vp.guest.evaluate("FS.stats().rendered"))
    vp.page.evaluate("p => pushResult(p)", payload)
    rendered(vp.guest, n + 1)


def heights_since_result(vp: ViewPage) -> list[int]:
    """Settle, then every height the host got after it sent the latest tool result."""
    sizes = settle(vp)
    return sizes[cast(int, vp.page.evaluate("window.__marks[window.__marks.length-1]")):]


def set_width(vp: ViewPage, width: int) -> None:
    """Give the frame another width; return once the view has it."""
    vp.page.evaluate("w => { document.getElementById('f').style.width = w + 'px'; }", width)
    vp.guest.wait_for_function("w => window.innerWidth === w", arg=width, polling=POLL_MS)


def body_height(guest: Frame) -> int:
    return cast(int, guest.evaluate("Math.ceil(document.body.scrollHeight)"))


# Where the error overlay's text sits in the frame, from the heading and the
# message themselves rather than the box the kit measures.
_OVERLAY_TEXT = """() => {
  const o = document.querySelector('.overlay.show'); if (!o) return null;
  const s = getComputedStyle(o);
  const top = o.querySelector('h3').getBoundingClientRect().top, bottom = o.querySelector('p').getBoundingClientRect().bottom;
  return {top, bottom, frame: window.innerHeight,
          need: Math.ceil(bottom - top + parseFloat(s.paddingTop) + parseFloat(s.paddingBottom))};
}"""


def overlay_text(guest: Frame) -> dict[str, float] | None:
    """The error overlay's text: its ``top`` and ``bottom`` in the frame, the
    ``frame`` height, and the height the text and its padding ``need``. ``None``
    while no overlay shows."""
    return cast("dict[str, float] | None", guest.evaluate(_OVERLAY_TEXT))


def view_height(guest: Frame) -> int:
    """The height the view should report: its error overlay's text and padding
    while that shows, its body otherwise."""
    text = overlay_text(guest)
    return int(text["need"]) if text else body_height(guest)


# --------------------------------------------------------------------------- #
# the contracts                                                               #
# --------------------------------------------------------------------------- #
def check_no_height_without_width(browser: Browser, html: str, payload: Any, hidden: str,
                                  min_height: int = 0) -> None:
    """With no usable width (``hidden`` is one of :data:`HIDDEN_STYLES`) the view
    posts nothing; given 360px it posts exactly one height, its real one.
    ``min_height`` guards against measuring the empty shell instead of the
    rendered view."""
    with view_page(browser, html, payload, hidden) as vp:
        stats = idle(vp.guest, frames=not hidden.startswith("display:none"))
        assert stats["reported"] == 0, "posted a height measured without a width"
        assert vp.page.evaluate("window.__sizes") == []
        vp.page.evaluate("var f=document.getElementById('f');f.style.display='block';f.style.width='360px';")
        vp.page.wait_for_function("window.__sizes.length>0")
        sizes = settle(vp)
        real = view_height(vp.guest)
        assert sizes == [real], sizes
        assert real > min_height, (real, min_height)
        assert not vp.errors, vp.errors


def check_reports_height(browser: Browser, html: str, payload: Any, tab: str | None = ".tab:last-child") -> None:
    """A normal frame reports its real height, and again after clicking ``tab``
    (a selector; skipped when ``None`` or when the view has no such element)."""
    with view_page(browser, html, payload) as vp:
        sizes = settle(vp)
        real = view_height(vp.guest)
        assert sizes and abs(sizes[-1] - real) < 2, (sizes, real)
        if tab and vp.guest.query_selector(tab):
            click(vp, tab)
            after = settle(vp)
            assert abs(after[-1] - view_height(vp.guest)) < 2
        assert not vp.errors, vp.errors


def check_one_height_per_result(browser: Browser, html: str, payload: Any) -> None:
    """Every tool result is followed by exactly one height, the view's real one,
    including a second, identical result that leaves the height as it was. A
    host that waits for a height after the data would otherwise wait for ever."""
    with view_page(browser, html, payload) as vp:
        for _ in range(2):
            sizes = heights_since_result(vp)
            assert sizes == [view_height(vp.guest)], (sizes, view_height(vp.guest))
            push_result(vp, payload)
        assert heights_since_result(vp) == [view_height(vp.guest)]
        assert not vp.errors, vp.errors


def check_error_height(browser: Browser, html: str, payload: Any, widths: tuple[int, ...] = (540, 360)) -> None:
    """``payload`` makes the view show its error overlay: at each width the frame
    is as tall as the overlay's text and padding, so nothing is cut off and
    nothing is left empty, and back at the first width it is as tall as it was
    there (the overlay fills the frame, so a view that measured the overlay's
    own box could only ever grow)."""

    def fits(width: int) -> int:
        text = overlay_text(vp.guest)
        assert text is not None, "the view shows no error overlay for this payload"
        assert text["top"] >= 0 and text["bottom"] <= text["frame"], ("the error is cut off", width, text)
        assert text["frame"] == text["need"], ("the frame is not the height the error needs", width, text)
        return int(text["frame"])

    with view_page(browser, html, payload, f"width:{widths[0]}px;height:150px", width=max(widths) + 40) as vp:
        sizes = heights_since_result(vp)
        assert len(sizes) == 1, ("not one height after the error", sizes)
        first = fits(widths[0])
        for width in widths[1:]:
            set_width(vp, width)
            settle(vp)
            fits(width)
        set_width(vp, widths[0])
        settle(vp)
        assert fits(widths[0]) == first
        assert not vp.errors, vp.errors


HOSTILE = '"><img src=x onerror="window.__xss=1"><b class="xss">x</b>'


def poison(o: Any, keep: frozenset[str] = frozenset({"kind"}), key: str | None = None) -> Any:
    """Every string in ``o`` prefixed with :data:`HOSTILE`, except the values of
    the keys in ``keep`` (values a view branches on rather than prints)."""
    if isinstance(o, dict):
        return {k: (v if k in keep else poison(v, keep, k)) for k, v in o.items()}
    if isinstance(o, list):
        return [poison(v, keep, key) for v in o]
    if isinstance(o, str):
        return HOSTILE + o
    return o


def poison_keys(o: Any) -> Any:
    """Dict keys printed as labels (a key whose value is a list of strings) too."""
    if isinstance(o, dict):
        return {(HOSTILE + k if isinstance(v, list) and all(isinstance(x, str) for x in v) else k): poison_keys(v)
                for k, v in o.items()}
    if isinstance(o, list):
        return [poison_keys(v) for v in o]
    return o


def check_payload_strings_are_never_markup(browser: Browser, html: str, payload: Any,
                                           keep: frozenset[str] = frozenset({"kind"}),
                                           title: str | None = ".hero-title") -> None:
    """Poison every payload string, open every tab and hover every chart: no
    injected element may exist, and ``title`` (a selector) shows the text."""
    with view_page(browser, html, poison_keys(poison(payload, keep))) as vp:
        guest = vp.guest
        if title:
            guest.wait_for_selector(title)
        for tab in cast("list[str]", guest.eval_on_selector_all(".tab", "els=>els.map(e=>e.id)")):
            click(vp, "#" + tab)
            # hover every chart so the tips render their payload-derived labels;
            # a dispatched event's handlers have run when dispatch_event returns
            for box in guest.query_selector_all(".panel.active canvas"):
                bb = box.bounding_box()
                if bb and bb["width"] > 0:
                    for fx in (0.1, 0.5, 0.9):
                        box.dispatch_event("mousemove", {"clientX": bb["x"] + bb["width"] * fx,
                                                         "clientY": bb["y"] + bb["height"] * 0.5})
        injected = guest.evaluate(
            "({img:document.querySelectorAll('img').length, b:document.querySelectorAll('.xss').length,"
            " xss:!!window.__xss})")
        assert injected == {"img": 0, "b": 0, "xss": False}, injected
        if title:
            assert guest.inner_text(title).startswith('"><img')


def check_links_open_through_host(browser: Browser, kit_js: str = FS_KIT_JS) -> None:
    """An http(s) link made with ``FS.link`` opens through ``ui/open-link``; any
    other address becomes a span and asks for nothing."""
    guest_html = (
        "<!doctype html><html><body><div id='box'></div><script>" + kit_js +
        "FS.el('box').appendChild(FS.link('https://example.com/news?id=1','headline','a1'));"
        "FS.el('box').appendChild(FS.link('javascript:alert(1)','bad','a2'));"
        "FS.bridge({name:'t',render:function(){}});</script></body></html>")
    page = browser.new_page(viewport={"width": 400, "height": 300})
    try:
        page.set_content(LINK_HOST % {"html": js_literal(guest_html)})
        g = page.frames[1]
        g.wait_for_selector(".a1")
        assert g.evaluate("document.querySelector('.a2').tagName") == "SPAN"

        def asked_after_clicking(selector: str, n: int) -> list[str]:
            clicks = g.evaluate(_CLICKS)
            g.click(selector)
            g.wait_for_function("n => window.__clicks > n", arg=clicks, polling=POLL_MS)
            # one frame's messages arrive in order: once this marker is in, so is
            # anything the click asked for
            g.evaluate("n => parent.postMessage({jsonrpc:'2.0', method:'test/flush', params:{n}}, '*')", n)
            page.wait_for_function("n => window.__flushed === n", arg=n)
            return cast("list[str]", page.evaluate("window.__asked"))

        assert asked_after_clicking(".a1", 1) == ["https://example.com/news?id=1"]
        assert asked_after_clicking(".a2", 2) == ["https://example.com/news?id=1"]
    finally:
        page.close()


def check_masthead_chip_beside_figure(browser: Browser, html: str, payload: Any, width: int = 360) -> None:
    """When a figure, its label and a chip do not fit one row, the chip stays
    beside the figure (the label drops under them as a caption) rather than
    taking a line of its own. Views with no chip pass."""
    with view_page(browser, html, payload, f"width:{width}px;height:150px", width=width + 40) as vp:
        settle(vp)
        rows = vp.guest.evaluate("""() => {
          const fig = document.querySelector('.hero-fig'); if (!fig) return null;
          const f = fig.querySelector('.hero-figure'), d = fig.querySelector('.delta');
          if (!f || !d || !d.textContent) return null;
          const fr = f.getBoundingClientRect(), dr = d.getBoundingClientRect();
          return {chipTop: dr.top, figTop: fr.top, figBottom: fr.bottom};
        }""")
        if rows is not None:
            assert rows["chipTop"] < rows["figBottom"], rows
        assert not vp.errors, vp.errors


__all__ = [
    "HIDDEN_STYLES",
    "HOST",
    "HOSTILE",
    "LINK_HOST",
    "NORMAL_STYLE",
    "POLL_MS",
    "REQUIRE_ENV",
    "ViewPage",
    "body_height",
    "browser_tests_required",
    "check_error_height",
    "check_links_open_through_host",
    "check_masthead_chip_beside_figure",
    "check_no_height_without_width",
    "check_one_height_per_result",
    "check_payload_strings_are_never_markup",
    "check_reports_height",
    "chromium",
    "click",
    "heights_since_result",
    "idle",
    "import_playwright",
    "js_literal",
    "launch_chromium",
    "open_view",
    "overlay_text",
    "poison",
    "poison_keys",
    "push_result",
    "rendered",
    "set_width",
    "settle",
    "strip_font_links",
    "view_height",
    "view_page",
]
