/* View kit script: the shared runtime of every report view.
 *
 * Inlined by _fs_view.load_view into the view's FS_KIT_JS placeholder, which
 * sits at the top of the view's script element, before the view's own code. It
 * defines one global, FS. Its comments ship with the view, so they name no
 * product, brand or vendor.
 *
 * Text and numbers
 *   FS.el(id)              document.getElementById (an element passes through)
 *   FS.esc(s)              HTML-escape. Every string from the payload that is
 *                          written into innerHTML goes through it; prefer
 *                          textContent where no markup is needed.
 *   FS.num(n, dp)          Indian grouping, true minus: 1,23,456.70 / -> "—" when missing
 *   FS.inr(n, dp=2)        "₹1,23,456.70"
 *   FS.cr(n)               value in crore -> "₹4,156 Cr" / "₹10.90L Cr" / "₹0.45 Cr"
 *   FS.lakhCr(n)           value in lakh  -> shown in crore, as FS.cr
 *   FS.rupees(n)           value in rupees -> "₹8,450" / "₹4.20 L" / "₹1.25 Cr"
 *   FS.pct(n, dp=1)        "12.3%", "−4.0%" (a figure that rounds to zero has no sign)
 *   FS.signpct(n, dp=2)    "+12.30%", "−4.00%", "0.00%"
 *   FS.cls(n)              "pos" | "neg" | "" for colouring by sign
 *   FS.fdate(s)            "2026-10-09" -> "9 Oct 2026"; "2026-10" -> "Oct 2026"
 *   FS.fstamp(s)           "2026-10-12T12:54" or "12:54 IST · 12 Oct 2026"
 *                          -> "12 Oct 2026, 12:54 IST" (times read as IST)
 *   FS.clean(s)            tidy vendor text: stray "#" and doubled spaces out
 *   FS.minus(s)            a true minus before a number in prose
 *
 * Layout
 *   FS.masthead({title, subtitle, figure, label, figureCls, delta, stamp}[, root])
 *       Fills <header class="hero"> (or root) with the four-line masthead:
 *       title (two lines at most), subtitle (an array; empty items dropped,
 *       three kept, joined " · "), a figure row (figure text, an optional quiet
 *       label, at most one delta chip) and the stamp line. delta is a number
 *       (a % change, drawn "▲ 0.57%") or {text, cls, title}. All text is set
 *       with textContent.
 *   FS.tabs(nav, [[id, label], ...], onShow) -> {select(id), active(), ids}
 *       Builds the pill row into nav (buttons #tab-<id>) and shows the
 *       section #p-<id> of the selected tab. onShow(id) runs on every switch
 *       (draw that tab's canvases there); the height is reported after it.
 *   FS.seg(box, [[value, label, enabled?], ...], value, onChange) -> {value(), set(v)}
 *       Segmented control (period or tenure switch). onChange(value) runs on
 *       a press; values come back as strings.
 *   FS.kpis(box, [[label, value, note, cls], ...])   stat tiles, all text escaped
 *   FS.kv(box, [[key, value, cls], ...])             key/value rows, escaped
 *   FS.hbars(box, [{label, value, text, cls, pre}], {max})
 *       DOM horizontal bars. label and text are escaped; pre is trusted
 *       markup built from constants only (e.g. a type tag).
 *   FS.fades()             refresh the edge fade of every sideways scroller
 *   FS.overlay(title, msg) show the error overlay; FS.overlay(false) hides it
 *   FS.status(text)        write the #status line, if the view has one
 *   FS.layout()            fades + size report; call after changing the DOM
 *
 * Canvas charts (colours are re-read from the tokens on every draw)
 *   FS.palette() -> C      current colours: ink ink2 muted faint grid primary
 *                          bench hi area c4 c5 c6 pos neg negC posC card font,
 *                          fonts ax / lab, and ramp (a categorical list)
 *   FS.prep(canvas, cssH) -> {x, w, h}    DPR-correct 2D context, cleared
 *   FS.nice(lo, hi) -> {lo, hi, ticks}    round axis bounds and ticks
 *   FS.gutter(x, labels)   y-axis gutter as wide as the widest label
 *   FS.fit(x, s, maxW)     ellipsise a canvas label to a width
 *   FS.rr(x, X, y, w, h, r)    filled rounded rect
 *   FS.hline(x, x0, x1, y)     grid line
 *   FS.noChart(canvas, h, msg) "Data unavailable" placeholder
 *   FS.bindTip(canvas, tip, fn(mx, my, tip)) / FS.showTip(tip, x, y, html) / FS.hideTip(tip)
 *       hover tips for bespoke charts; html must already be escaped.
 *   FS.lineChart(canvas, {height, dates, series:[{name, values, color, dash,
 *       area, width}], fmt, axisFmt, baseline, tip, tipFmt})
 *       Multi-series line chart. values may hold null (the line breaks).
 *       color is a palette key ("primary", "bench", "hi", "pos", "neg",
 *       "c4"...), a "--fs-*" token or a CSS colour. fmt formats a value for
 *       the tip (and the axis unless axisFmt is given); baseline draws a
 *       dashed reference line (e.g. 100); tipFmt(i) returns tip markup.
 *   FS.barChart(canvas, {height, labels, series:[{name, values, color}],
 *       fmt, horizontal, valueLabels, tip})
 *       Grouped bars around a zero line, signed values allowed. Vertical by
 *       default (labels along the x axis); horizontal draws one row per label
 *       with value labels at the bar ends ("first" series by default, "all"
 *       or "none").
 *
 * Host bridge
 *   FS.bridge({name, version, render(payload), redraw()}) -> {reportSize, redraw}
 *       The MCP-Apps handshake: ui/initialize (protocol 2026-01-26, inline
 *       display mode), the host theme on <html data-theme>, then
 *       ui/notifications/initialized. render(structuredContent) runs on every
 *       tool-result (null when there is none); redraw() runs after a theme
 *       change, a width change, late fonts and an OS colour-scheme flip. The
 *       height is reported after each.
 *   FS.link(url, text, cls) -> <a> for an http(s) address, a <span> otherwise
 *                          (the text is set as text). Every http(s) link in
 *                          the view opens through the host: a click asks for
 *                          ui/open-link, since a sandboxed frame without
 *                          allow-popups cannot open a window itself.
 *   FS.openLink(url)       ask the host to open an http(s) address
 *   FS.reportSize()        post ui/notifications/size-changed with the height
 *                          the view needs: the body's, or while the error
 *                          overlay shows, its text and padding. Posted when it
 *                          changed, and exactly once after every tool result
 *                          even when it did not, since a host may wait for a
 *                          height after the data. Nothing is posted while the
 *                          view has no usable width (a WebView not yet laid
 *                          out, a hidden frame): that height is measured at a
 *                          bogus width. The resize that brings the width posts
 *                          it.
 *   FS.stats() -> {rendered, reported, height}
 *                          What to wait on instead of sleeping: rendered
 *                          counts the tool results handled (render, then the
 *                          layout and size report after it, done); reported
 *                          counts the size-changed notifications posted, and
 *                          height is the last height posted (0 before one).
 *                          Reading them changes nothing, and nothing in the
 *                          view depends on them.
 *
 * Minimal view (view_template.html is a complete one to copy). Markup:
 *   <header class="hero"></header>
 *   <nav class="tabs" id="tabs"></nav>
 *   <section class="panel" id="p-ov"><div class="card"><div class="chart">
 *     <canvas id="cMain"></canvas><div class="tip" id="tipMain"></div></div></div></section>
 * and the view's script, after the kit placeholder:
 *   (function(){
 *     var model=null, tabs=FS.tabs("tabs", [["ov","Overview"]], draw);
 *     function draw(){ if(!model)return; FS.palette();
 *       FS.lineChart("cMain", {height:220, dates:model.dates,
 *         series:[{name:"Value", values:model.values, color:"primary", area:true}],
 *         fmt:FS.inr, tip:"tipMain"}); }
 *     FS.bridge({name:"example-view", version:"1.0.0",
 *       render:function(p){ if(!p||p.kind==="error"){FS.overlay("Cannot render", p&&p.error);return;}
 *         FS.overlay(false); model=p;
 *         FS.masthead({title:p.name, subtitle:[p.code], figure:FS.inr(p.price),
 *                      delta:p.change_pct, stamp:"As of "+FS.fdate(p.date)});
 *         tabs.select("ov"); },
 *       redraw:draw});
 *   })();
 */
var FS = (function () {
  "use strict";
  var doc = document;
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  // below this many CSS px the view is not laid out yet (#76); real frames are 280px and up
  var MIN_WIDTH = 120;

  function el(id) { return typeof id === "string" ? doc.getElementById(id) : id; }
  function esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // ---- formatters ----
  function bad(n) { return n === undefined || n === null || isNaN(n); }
  function num(n, dp) {
    return bad(n) ? "—" : Number(n).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp }).replace(/^-/, "−");
  }
  function inr(n, dp) { return bad(n) ? "—" : "₹" + num(n, dp === undefined ? 2 : dp); }
  function cr(n) {
    if (bad(n)) return "—";
    var a = Math.abs(n);
    return a >= 1e5 ? "₹" + (n / 1e5).toFixed(2) + "L Cr" : a >= 1 ? "₹" + num(n, 0) + " Cr" : "₹" + num(n, 2) + " Cr";
  }
  function lakhCr(n) { return bad(n) ? "—" : cr(n / 100); }
  function rupees(n) {
    if (bad(n)) return "—";
    var a = Math.abs(n);
    return a >= 1e7 ? "₹" + (n / 1e7).toFixed(2) + " Cr" : a >= 1e5 ? "₹" + (n / 1e5).toFixed(2) + " L" : "₹" + num(n, 0);
  }
  // a figure that rounds to zero carries no sign ("0.0%", never "−0.0%")
  function pct(n, dp) {
    if (bad(n)) return "—";
    var a = Math.abs(Number(n)).toFixed(dp === undefined ? 1 : dp);
    return (n < 0 && Number(a) !== 0 ? "−" : "") + a + "%";
  }
  function signpct(n, dp) {
    if (bad(n)) return "—";
    var a = Math.abs(Number(n)).toFixed(dp === undefined ? 2 : dp);
    return (Number(a) === 0 ? "" : (n >= 0 ? "+" : "−")) + a + "%";
  }
  function cls(n) { return bad(n) ? "" : (n >= 0 ? "pos" : "neg"); }
  // "2025-09-18" -> "18 Sep 2025", "2025-09" -> "Sep 2025"; anything else passes through
  function fdate(s) {
    if (!s) return "";
    var m = /^(\d{4})-(\d{2})(?:-(\d{2}))?/.exec(String(s));
    if (!m) return String(s);
    var mo = MON[+m[2] - 1] || m[2];
    return m[3] ? (+m[3]) + " " + mo + " " + m[1] : mo + " " + m[1];
  }
  // a date with its IST wall-clock time: "12 Oct 2026, 12:54 IST"
  function fstamp(s) {
    if (!s) return "";
    s = String(s);
    var m = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}):(\d{2})/.exec(s);
    if (m) return fdate(m[1]) + ", " + m[2] + ":" + m[3] + " IST";
    // the server's own stamp (_masthead.as_of_ist): "18:45 IST · 09 Oct 2026"
    m = /^(\d{1,2}):(\d{2}) IST · (.+)$/.exec(s);
    if (m) return m[3].replace(/^0(\d)/, "$1") + ", " + (m[1].length < 2 ? "0" : "") + m[1] + ":" + m[2] + " IST";
    return fdate(s);
  }
  function clean(s) { return String(s === null || s === undefined ? "" : s).replace(/#+/g, "").replace(/\s{2,}/g, " ").trim(); }
  function minus(s) { return String(s).replace(/(^|[\s(])-(?=\d)/g, "$1−"); }

  // ---- size reporting and the sideways-scroll fades ----
  var HOST = window.parent, nextId = 1, pending = {}, lastH = 0;
  // held: a tool result is being rendered, so nothing is posted until it is done.
  // owed: a tool result was rendered and no height has been posted since.
  var held = false, owed = false;
  // what FS.stats() reads: tool results handled, heights posted
  var counts = { rendered: 0, reported: 0 };
  function post(m) { try { HOST.postMessage(m, "*"); } catch (e) { /* host gone */ } }
  function request(method, params) {
    var id = nextId++;
    post({ jsonrpc: "2.0", id: id, method: method, params: params || {} });
    return new Promise(function (res, rej) { pending[id] = { res: res, rej: rej }; });
  }
  function notify(method, params) { post({ jsonrpc: "2.0", method: method, params: params || {} }); }
  function usableWidth() {
    return Math.min(window.innerWidth || 0, doc.documentElement.clientWidth || 0) >= MIN_WIDTH;
  }
  // The overlay is fixed to the frame, so its text never changes the body's
  // height, and its own box is as tall as the frame: reported, that would come
  // back as the next frame height and never shrink. Its content is measured.
  function neededHeight() {
    var o = el("fs-overlay");
    if (!o || !o.classList.contains("show")) return Math.ceil(doc.body.scrollHeight);
    var s = getComputedStyle(o);
    return Math.ceil(o.firstElementChild.getBoundingClientRect().height + parseFloat(s.paddingTop) + parseFloat(s.paddingBottom));
  }
  function reportSize() {
    // A view with no usable width (a WebView before its first layout, a frame
    // inside display:none) lays the body out at a bogus width, so its height
    // is wrong. Post nothing then: the resize that brings the width, and the
    // ResizeObserver on <body>, run this again.
    if (held || !usableWidth() || !doc.body) return;
    // body, not <html>: the frame height floors <html>, so a shorter tab could never shrink it
    var hgt = neededHeight();
    if (!owed && Math.abs(hgt - lastH) < 2) return;
    owed = false;
    lastH = hgt;
    notify("ui/notifications/size-changed", { height: hgt, width: Math.ceil(doc.documentElement.scrollWidth) });
    counts.reported++;
  }
  function stats() { return { rendered: counts.rendered, reported: counts.reported, height: lastH }; }
  function fadeOne(t) {
    if (!t.__fsFade) { t.__fsFade = 1; t.addEventListener("scroll", function () { fadeOne(t); }, { passive: true }); }
    t.classList.toggle("fade-r", t.scrollLeft + t.clientWidth < t.scrollWidth - 1);
    t.classList.toggle("fade-l", t.scrollLeft > 1);
  }
  function fades() { doc.querySelectorAll(".tbl,.tabs,.seg,[data-fade]").forEach(fadeOne); }
  // A figure, its label and a chip that do not fit one row would push the chip
  // onto a line of its own. Stacked, the chip stays beside the figure and the
  // label becomes a caption under them. Measured on every layout, because the
  // answer changes with the width.
  function fitHero() {
    doc.querySelectorAll(".hero-fig").forEach(function (fig) {
      fig.classList.remove("hero-stacked");
      var f = fig.querySelector(".hero-figure"), d = fig.querySelector(".delta"), l = fig.querySelector(".hero-label");
      if (!f || !d || !l || !d.textContent || !l.textContent || !usableWidth()) return;
      // wrapped = the chip starts below the figure, not merely centred lower on its line
      if (d.getBoundingClientRect().top >= f.getBoundingClientRect().bottom - 1) fig.classList.add("hero-stacked");
    });
  }
  function layout() { fitHero(); fades(); reportSize(); }
  // Reports a height that moved on its own (a late font, a wrapped line):
  // bridge() observes <body>, and overlay() the box around its text, which
  // <body> does not grow with.
  //
  // fitHero first: when a hidden or zero-width frame is given its width, this
  // observer runs before the redraw does, and the hero was last fitted with no
  // width at all. Reporting straight away posted the unfitted height and then
  // the fitted one, 7px apart (ipo and results heroes, Chromium 153 and 156 on
  // Windows, 2026-10-14): two heights for one width, which is #76's shape.
  // When the fit does flip the hero, the body resizes inside this callback and
  // Chromium logs "ResizeObserver loop completed with undelivered
  // notifications" once in the frame's console; the follow-up notification is
  // delivered next frame and reports nothing new. Fitting in the window resize
  // handler instead does not help: it runs after this observer (measured).
  var sizer = window.ResizeObserver ? new ResizeObserver(function () { fitHero(); reportSize(); }) : null;

  // ---- masthead ----
  function node(tag, className, text) {
    var n = doc.createElement(tag);
    if (className) n.className = className;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }
  function masthead(spec, root) {
    root = el(root) || doc.querySelector("header.hero");
    if (!root) return;
    spec = spec || {};
    var sub = (spec.subtitle || []).filter(function (s) {
      return s !== null && s !== undefined && String(s).trim() !== "";
    }).slice(0, 3);
    root.textContent = "";
    var h1 = node("h1", "hero-title", spec.title || "");
    if (spec.title) h1.title = String(spec.title);   // the whole name, when two lines clamp it
    root.appendChild(h1);
    root.appendChild(node("p", "hero-sub", sub.join(" · ")));
    var fig = node("div", "hero-fig");
    if (spec.figure !== null && spec.figure !== undefined && spec.figure !== "") {
      fig.appendChild(node("span", "hero-figure fs-num" + (spec.figureCls ? " " + spec.figureCls : ""), spec.figure));
      if (spec.label) fig.appendChild(node("span", "hero-label", spec.label));
      var d = spec.delta, chip = null;
      if (typeof d === "number" && !isNaN(d)) {
        var a = Math.abs(d).toFixed(2);
        chip = node("span", "delta fs-num " + (Number(a) === 0 ? "" : cls(d)), (Number(a) === 0 ? "" : (d > 0 ? "▲ " : "▼ ")) + a + "%");
      } else if (d && d.text) {
        chip = node("span", "delta fs-num " + (d.cls || ""), d.text);
      }
      if (chip) {
        var t = (d && d.title) || spec.deltaTitle;
        if (t) { chip.title = t; chip.setAttribute("aria-label", t + " " + chip.textContent); }
        fig.appendChild(chip);
      }
    }
    root.appendChild(fig);
    root.appendChild(node("p", "hero-stamp fs-num", spec.stamp || ""));
  }

  // ---- tabs and the segmented control ----
  function reveal(btn) {
    var nav = btn && btn.parentNode;
    if (!nav) return;
    var nr = nav.getBoundingClientRect(), br = btn.getBoundingClientRect();
    // scroll the row itself; scrollIntoView would also scroll the host page
    if (br.left < nr.left) nav.scrollLeft -= nr.left - br.left + 24;
    else if (br.right > nr.right) nav.scrollLeft += br.right - nr.right + 24;
  }
  function tabs(nav, defs, onShow) {
    nav = el(nav);
    var ids = defs.map(function (d) { return String(d[0]); }), cur = null;
    nav.setAttribute("role", "tablist");
    nav.innerHTML = defs.map(function (d) {
      return '<button class="tab" type="button" role="tab" id="tab-' + esc(d[0]) + '" aria-controls="p-' + esc(d[0]) + '" aria-selected="false">' + esc(d[1]) + "</button>";
    }).join("");
    function select(id) {
      cur = String(id);
      ids.forEach(function (t) {
        var a = t === cur, b = el("tab-" + t), p = el("p-" + t);
        b.classList.toggle("active", a);
        b.setAttribute("aria-selected", a ? "true" : "false");
        if (p) p.classList.toggle("active", a);
      });
      reveal(el("tab-" + cur));
      if (onShow) { try { onShow(cur); } catch (e) { /* a failed chart leaves its own canvas blank */ } }
      layout();
    }
    ids.forEach(function (t) { el("tab-" + t).addEventListener("click", function () { select(t); }); });
    return { select: select, active: function () { return cur || ids[0]; }, ids: ids };
  }
  function seg(box, opts, value, onChange) {
    box = el(box);
    box.classList.add("seg");
    box.setAttribute("role", "group");
    box.innerHTML = opts.map(function (o) {
      return '<button type="button" data-v="' + esc(o[0]) + '"' + (o[2] === false ? " disabled" : "") + ">" + esc(o[1]) + "</button>";
    }).join("");
    var btns = Array.prototype.slice.call(box.querySelectorAll("button"));
    function set(v) {
      value = String(v);
      btns.forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-v") === value ? "true" : "false"); });
    }
    btns.forEach(function (b) {
      b.addEventListener("click", function () {
        set(b.getAttribute("data-v"));
        if (onChange) { try { onChange(value); } catch (e) { /* keep the control alive */ } }
        layout();
      });
    });
    set(value);
    return { value: function () { return value; }, set: set };
  }

  // ---- DOM blocks ----
  function kpis(box, cells) {
    el(box).innerHTML = cells.map(function (c) {
      return '<div class="kpi"><div class="k">' + esc(c[0]) + '</div><div class="v fs-num' + (c[3] ? " " + esc(c[3]) : "") + '">' + esc(c[1]) + "</div>" +
        (c[2] ? '<div class="n">' + esc(c[2]) + "</div>" : "") + "</div>";
    }).join("");
  }
  function kv(box, rows) {
    el(box).innerHTML = rows.map(function (r) {
      return '<div class="kv"><span class="k">' + esc(r[0]) + '</span><span class="v' + (r[2] ? " " + esc(r[2]) : "") + '">' + esc(r[1]) + "</span></div>";
    }).join("");
  }
  function hbars(box, rows, o) {
    o = o || {};
    var mx = o.max || Math.max.apply(null, rows.map(function (r) { return Math.abs(r.value || 0); })) || 1;
    el(box).innerHTML = rows.map(function (r) {
      var w = Math.max(o.minPct === undefined ? 2 : o.minPct, Math.abs(r.value || 0) / mx * 100);
      return '<div class="wbar"><div class="lab"><span class="nm">' + (r.pre || "") + esc(r.label) + '</span><span class="v fs-num">' +
        esc(r.text !== undefined ? r.text : pct(r.value)) + '</span></div><div class="track"><div class="fill' + (r.cls ? " " + esc(r.cls) : "") +
        '" style="width:' + Math.min(100, w).toFixed(1) + '%"></div></div></div>';
    }).join("");
  }
  function overlay(title, msg) {
    var o = el("fs-overlay"), root = doc.documentElement;
    if (title === false) {
      if (!o) return;
      o.classList.remove("show");
      root.style.overflow = "";
      reportSize();
      return;
    }
    if (!o) {
      o = node("div", "overlay");
      o.id = "fs-overlay";
      o.setAttribute("role", "alert");
      var inner = node("div");
      inner.appendChild(node("h3"));
      inner.appendChild(node("p"));
      o.appendChild(inner);
      doc.body.appendChild(o);
      if (sizer) sizer.observe(inner);
    }
    o.querySelector("h3").textContent = title || "Cannot render report";
    o.querySelector("p").textContent = msg || "no data received";
    o.classList.add("show");
    // the frame takes the overlay's height, and the page under it may be taller: no scrollbar for that
    root.style.overflow = "hidden";
    reportSize();
  }
  function status(text) { var s = el("status"); if (s) s.textContent = text || ""; }

  // ---- canvas ----
  var C = {};
  function palette() {
    var cs = getComputedStyle(doc.documentElement);
    function v(n) { return cs.getPropertyValue(n).trim(); }
    C = {
      ink: v("--fs-ink"), ink2: v("--fs-ink-2"), muted: v("--fs-muted"), faint: v("--fs-faint"), grid: v("--fs-chart-grid"),
      primary: v("--fs-chart-primary"), bench: v("--fs-chart-benchmark"), hi: v("--fs-chart-highlight"), area: v("--fs-chart-area"),
      c4: v("--fs-chart-4"), c5: v("--fs-chart-5"), c6: v("--fs-chart-6"),
      pos: v("--fs-positive"), neg: v("--fs-negative"), negC: v("--fs-negative-container"), posC: v("--fs-positive-container"),
      card: v("--fs-card"), font: v("--fs-font") || "sans-serif"
    };
    C.ax = "500 10px " + C.font;
    C.lab = "500 11px " + C.font;
    C.ramp = [C.primary, C.hi, C.bench, C.c4, C.c5, C.c6, C.ink2, C.faint];
    return C;
  }
  function color(c, i) {
    if (!c) return C.ramp[(i || 0) % C.ramp.length];
    if (C[c]) return C[c];
    if (String(c).indexOf("--") === 0) return getComputedStyle(doc.documentElement).getPropertyValue(c).trim();
    return c;
  }
  function prep(cv, cssH) {
    cv = el(cv);
    if (!C.font) palette();
    var dpr = window.devicePixelRatio || 1, w = cv.clientWidth || 600, h = cssH || cv.clientHeight || 200;
    cv.style.height = h + "px";
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    var x = cv.getContext("2d");
    x.setTransform(dpr, 0, 0, dpr, 0, 0);
    x.clearRect(0, 0, w, h);
    x.font = C.lab;
    x.lineJoin = "round";
    return { x: x, w: w, h: h };
  }
  function rr(x, X, y, w, h, r) { if (x.roundRect) { x.beginPath(); x.roundRect(X, y, w, h, r); x.fill(); } else x.fillRect(X, y, w, h); }
  function hline(x, x0, x1, y) {
    x.strokeStyle = C.grid; x.lineWidth = 1;
    x.beginPath(); x.moveTo(x0, Math.round(y) + 0.5); x.lineTo(x1, Math.round(y) + 0.5); x.stroke();
  }
  // a round axis: [lo,hi] widened to round bounds, with ~n evenly spaced round ticks
  // (the fewest intervals, 3 to 5, that leave no more than 40% of the axis empty)
  function nice(lo, hi) {
    if (!(hi > lo)) hi = lo + 1;
    var best = null;
    for (var n = 3; n <= 5; n++) {
      var raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
      var st = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p, a = Math.floor(lo / st + 1e-9) * st, b = Math.ceil(hi / st - 1e-9) * st;
      if (!best || b - a < best.hi - best.lo - 1e-9) best = { lo: a, hi: b, st: st };
      if ((b - a) / (hi - lo) <= 1.4) break;
    }
    var t = [];
    for (var v = best.lo; v <= best.hi + best.st * 1e-6; v += best.st) t.push(Math.abs(v) < best.st * 1e-9 ? 0 : v);
    return { lo: best.lo, hi: best.hi, ticks: t };
  }
  // the y-axis gutter: as wide as the widest tick label, so no label is clipped
  function gutter(x, labels) { var w = 20; labels.forEach(function (s) { w = Math.max(w, x.measureText(s).width); }); return Math.ceil(w) + 10; }
  // fit a canvas label to a width, ending in an ellipsis only when it must
  function fit(x, s, maxW) {
    s = String(s || "");
    if (x.measureText(s).width <= maxW) return s;
    while (s.length > 1 && x.measureText(s + "…").width > maxW) s = s.slice(0, -1);
    return s.trim() + "…";
  }
  function noChart(cv, h, msg) {
    cv = el(cv);
    if (!cv) return;
    cv.__fs = null;
    var P = prep(cv, h || cv.clientHeight || 200), x = P.x;
    x.fillStyle = C.muted; x.font = "400 13px " + C.font; x.textAlign = "center"; x.textBaseline = "middle";
    x.fillText(msg || "Data unavailable", P.w / 2, P.h / 2);
  }
  function showTip(tip, px, py, html) {
    tip.innerHTML = html;
    var pw = tip.parentNode.clientWidth, tw = tip.offsetWidth, th = tip.offsetHeight;
    tip.style.left = Math.max(tw / 2, Math.min(pw - tw / 2, px)) + "px";
    tip.style.top = Math.max(th + 10, py) + "px";
    tip.style.opacity = 1;
  }
  function hideTip(tip) { if (tip) tip.style.opacity = 0; }
  function bindTip(cv, tip, fn) {
    cv = el(cv); tip = el(tip);
    if (!cv || !tip) return;
    cv.addEventListener("mousemove", function (e) { var r = cv.getBoundingClientRect(); fn(e.clientX - r.left, e.clientY - r.top, tip); });
    cv.addEventListener("mouseleave", function () { hideTip(tip); });
  }
  function finite(v) { return v !== null && v !== undefined && !isNaN(v) && isFinite(v); }

  function lineChart(cv, o) {
    cv = el(cv);
    if (!C.font) palette();
    var dates = o.dates || [], N = dates.length, H = o.height || 220;
    var series = (o.series || []).filter(function (s) { return s && s.values && s.values.length === N; });
    var vals = [];
    series.forEach(function (s) { s.values.forEach(function (v) { if (finite(v)) vals.push(+v); }); });
    if (N < 2 || !vals.length) { noChart(cv, H); return null; }
    var P = prep(cv, H), x = P.x, w = P.w, h = P.h;
    var fmt = o.fmt || function (v) { return num(v, 1); }, axisFmt = o.axisFmt || fmt;
    var padR = 8, padT = 8, padB = 18;
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
    if (lo === hi) { lo -= 1; hi += 1; }
    var nk = nice(lo, hi); lo = nk.lo; hi = nk.hi;
    x.font = C.ax;
    var labs = nk.ticks.map(axisFmt), x0 = gutter(x, labs), pw = w - x0 - padR, ph = h - padT - padB;
    var X = function (i) { return x0 + (N <= 1 ? 0 : i / (N - 1) * pw); }, Y = function (v) { return padT + (1 - (v - lo) / (hi - lo)) * ph; };
    nk.ticks.forEach(function (v, k) {
      var y = Y(v); hline(x, x0, x0 + pw, y);
      x.fillStyle = C.faint; x.textAlign = "right"; x.textBaseline = "middle"; x.fillText(labs[k], x0 - 8, y);
    });
    if (finite(o.baseline) && o.baseline >= lo && o.baseline <= hi) {
      var yb = Math.round(Y(o.baseline)) + 0.5;
      x.strokeStyle = C.faint; x.lineWidth = 1; x.setLineDash([3, 4]);
      x.beginPath(); x.moveTo(x0, yb); x.lineTo(x0 + pw, yb); x.stroke(); x.setLineDash([]);
    }
    // runs of consecutive values: a null breaks the line (and the area)
    function runs(arr) {
      var out = [], cur = null;
      for (var i = 0; i < N; i++) {
        if (finite(arr[i])) { if (!cur) { cur = []; out.push(cur); } cur.push(i); } else cur = null;
      }
      return out;
    }
    series.forEach(function (s, si) {
      if (!s.area) return;
      runs(s.values).forEach(function (r) {
        x.beginPath(); x.moveTo(X(r[0]), padT + ph);
        r.forEach(function (i) { x.lineTo(X(i), Y(+s.values[i])); });
        x.lineTo(X(r[r.length - 1]), padT + ph); x.closePath();
        x.fillStyle = s.areaColor ? color(s.areaColor) : C.area; x.fill();
      });
    });
    // the first series is drawn last, on top
    for (var si = series.length - 1; si >= 0; si--) {
      var s = series[si];
      x.setLineDash(s.dash ? [5, 3] : []);
      x.strokeStyle = color(s.color, si);
      x.lineWidth = s.width || (si === 0 ? 2 : 1.5);
      runs(s.values).forEach(function (r) {
        x.beginPath();
        r.forEach(function (i, k) { var px = X(i), py = Y(+s.values[i]); if (k) x.lineTo(px, py); else x.moveTo(px, py); });
        if (r.length === 1) { x.arc(X(r[0]), Y(+s.values[r[0]]), 1.5, 0, 2 * Math.PI); }
        x.stroke();
      });
      x.setLineDash([]);
    }
    var xf = o.xFmt || fdate;
    x.font = C.ax; x.fillStyle = C.faint; x.textBaseline = "bottom";
    x.textAlign = "left"; x.fillText(xf(dates[0]), x0, h - 2);
    x.textAlign = "right"; x.fillText(xf(dates[N - 1]), x0 + pw, h - 2);
    cv.__fs = { kind: "line", X: X, Y: Y, N: N, x0: x0, pw: pw, dates: dates, series: series, fmt: fmt, tipFmt: o.tipFmt, xFmt: xf };
    if (o.tip && !cv.__fsTip) {
      cv.__fsTip = 1;
      bindTip(cv, o.tip, function (mx, my, tip) {
        var g = cv.__fs;
        if (!g || g.kind !== "line") { hideTip(tip); return; }
        var i = Math.round((mx - g.x0) / g.pw * (g.N - 1));
        if (i < 0 || i >= g.N) { hideTip(tip); return; }
        var html = g.tipFmt ? g.tipFmt(i) : null, py = null;
        if (html === null || html === undefined) {
          html = esc(g.xFmt(g.dates[i]));
          g.series.forEach(function (s) {
            var v = s.values[i];
            if (!finite(v)) return;
            html += (g.series.length > 1 ? " · " + esc(s.name || "") + " " : " · ") + "<b>" + esc(g.fmt(+v)) + "</b>";
          });
        }
        for (var k = 0; k < g.series.length && py === null; k++) if (finite(g.series[k].values[i])) py = g.Y(+g.series[k].values[i]);
        showTip(tip, g.X(i), py === null ? my : py, html);
      });
    }
    return cv.__fs;
  }

  function barChart(cv, o) {
    cv = el(cv);
    if (!C.font) palette();
    var labels = o.labels || [], n = labels.length, H = o.height || 200;
    var series = (o.series || []).filter(function (s) { return s && s.values; });
    var vals = [];
    series.forEach(function (s) { s.values.forEach(function (v) { if (finite(v)) vals.push(+v); }); });
    if (!n || !vals.length) { noChart(cv, H); return null; }
    var P = prep(cv, H), x = P.x, w = P.w, h = P.h, m = series.length;
    var fmt = o.fmt || function (v) { return signpct(v, 1); };
    var posMax = Math.max(0, Math.max.apply(null, vals)), negMax = Math.max(0, -Math.min.apply(null, vals));
    var g;
    if (o.horizontal) {
      x.font = C.ax;
      var padL = gutter(x, labels.map(String)) - 2, LBL = o.valueLabels === "none" ? 6 : 46;
      var avail = w - padL - LBL - (negMax ? LBL : 0), span = (posMax + negMax) || 1, scale = avail / span;
      var zero = padL + (negMax ? LBL : 0) + negMax * scale, rowH = (h - 8) / n;
      x.strokeStyle = C.grid; x.lineWidth = 1;
      x.beginPath(); x.moveTo(Math.round(zero) + 0.5, 4); x.lineTo(Math.round(zero) + 0.5, h - 4); x.stroke();
      labels.forEach(function (lab, i) {
        var top = 4 + rowH * i, gap = 3, bh = Math.max(3, Math.min(m > 1 ? 11 : 14, (rowH * 0.66 - gap * (m - 1)) / m));
        var y0 = top + rowH / 2 - (bh * m + gap * (m - 1)) / 2;
        x.fillStyle = C.faint; x.font = C.ax; x.textAlign = "left"; x.textBaseline = "middle"; x.fillText(String(lab), 0, top + rowH / 2);
        series.forEach(function (s, si) {
          var v = s.values[i];
          if (!finite(v)) return;
          var len = v * scale, yy = y0 + si * (bh + gap);
          x.fillStyle = color(s.color, si); rr(x, Math.min(zero, zero + len), yy, Math.abs(len), bh, 3);
          if (o.valueLabels === "all" || (o.valueLabels !== "none" && si === 0)) {
            x.fillStyle = v >= 0 ? C.pos : C.neg; x.font = C.lab; x.textBaseline = "middle";
            x.textAlign = v >= 0 ? "left" : "right"; x.fillText(fmt(+v), zero + len + (v >= 0 ? 5 : -5), yy + bh / 2);
          }
        });
      });
      g = { kind: "hbar", rowH: rowH, top: 4, n: n };
    } else {
      x.font = C.ax;
      var nk = nice(-negMax, posMax), lo = nk.lo, hi = nk.hi;
      var tl = nk.ticks.map(o.axisFmt || fmt), x0 = gutter(x, tl), padT = 8, padB = 20, pw = w - x0 - 4, ph = h - padT - padB;
      var Y = function (v) { return padT + (1 - (v - lo) / (hi - lo)) * ph; }, grp = pw / n;
      var bw = Math.max(2, Math.min(22, (grp * 0.7) / m));
      nk.ticks.forEach(function (v, k) {
        var y = Y(v); hline(x, x0, x0 + pw, y);
        x.fillStyle = C.faint; x.textAlign = "right"; x.textBaseline = "middle"; x.fillText(tl[k], x0 - 8, y);
      });
      var every = Math.max(1, Math.ceil(30 / grp));
      labels.forEach(function (lab, i) {
        var gx = x0 + grp * i + grp / 2, left = gx - (bw * m + 2 * (m - 1)) / 2;
        series.forEach(function (s, si) {
          var v = s.values[i];
          if (!finite(v)) return;
          var y1 = Y(Math.max(0, v)), y2 = Y(Math.min(0, v));
          x.fillStyle = color(s.color, si); rr(x, left + si * (bw + 2), y1, bw, Math.max(1, y2 - y1), v >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3]);
        });
        if (i % every === 0 || i === n - 1) {
          x.fillStyle = C.faint; x.font = C.ax; x.textAlign = "center"; x.textBaseline = "top"; x.fillText(String(lab), gx, padT + ph + 6);
        }
      });
      g = { kind: "vbar", x0: x0, grp: grp, n: n, Y: Y, top: padT };
    }
    g.labels = labels; g.series = series; g.fmt = fmt; g.tipFmt = o.tipFmt;
    cv.__fs = g;
    if (o.tip && !cv.__fsTip) {
      cv.__fsTip = 1;
      bindTip(cv, o.tip, function (mx, my, tip) {
        var q = cv.__fs;
        if (!q || (q.kind !== "hbar" && q.kind !== "vbar")) { hideTip(tip); return; }
        var i = q.kind === "hbar" ? Math.floor((my - q.top) / q.rowH) : Math.floor((mx - q.x0) / q.grp);
        if (i < 0 || i >= q.n) { hideTip(tip); return; }
        var html = q.tipFmt ? q.tipFmt(i) : null;
        if (html === null || html === undefined) {
          html = esc(q.labels[i]);
          q.series.forEach(function (s) {
            html += " · " + (q.series.length > 1 ? esc(s.name || "") + " " : "") + "<b>" + esc(finite(s.values[i]) ? q.fmt(+s.values[i]) : "—") + "</b>";
          });
        }
        if (q.kind === "hbar") showTip(tip, mx, q.top + q.rowH * i + q.rowH / 2, html);
        else showTip(tip, q.x0 + q.grp * i + q.grp / 2, q.top + 4, html);
      });
    }
    return g;
  }

  // ---- links: opened by the host, never by the frame ----
  var HTTP = /^https?:\/\/[^\s"<>]+$/i;
  function link(url, text, className) {
    var ok = typeof url === "string" && HTTP.test(url);
    var a = node(ok ? "a" : "span", className, text);
    if (ok) { a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; }
    return a;
  }
  function openLink(url) {
    if (typeof url !== "string" || !HTTP.test(url)) return;
    // a host without ui/open-link answers with an error: then try the frame itself
    request("ui/open-link", { url: url }).catch(function () {
      try { window.open(url, "_blank", "noopener"); } catch (e) { /* blocked by the sandbox */ }
    });
  }
  function onLinkClick(ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest("a[href]") : null;
    if (!a) return;
    var url = a.getAttribute("href");
    if (!HTTP.test(url || "")) return;
    ev.preventDefault();
    openLink(url);
  }

  // ---- host bridge ----
  var opts = {}, raf = 0;
  function applyTheme(t) { if (t === "light" || t === "dark") doc.documentElement.setAttribute("data-theme", t); }
  function redraw() {
    if (opts.redraw) { try { opts.redraw(); } catch (e) { /* a failed chart leaves its own canvas blank */ } }
    layout();
  }
  function rerender() { cancelAnimationFrame(raf); raf = requestAnimationFrame(redraw); }
  function bridge(o) {
    opts = o || {};
    window.addEventListener("message", function (ev) {
      if (ev.source !== HOST) return;
      var msg = ev.data;
      if (!msg || msg.jsonrpc !== "2.0") return;
      if (msg.id !== undefined && msg.id !== null && (msg.result !== undefined || msg.error !== undefined)) {
        var pr = pending[msg.id];
        if (pr) { delete pending[msg.id]; if (msg.error) pr.rej(msg.error); else pr.res(msg.result); }
        return;
      }
      switch (msg.method) {
        case "ui/notifications/tool-result": {
          var data = msg.params && msg.params.structuredContent;
          held = true;
          try { opts.render(data || null); } catch (e) { overlay("Cannot render report", String((e && e.message) || e)); }
          held = false;
          owed = true;
          layout();
          counts.rendered++;
          break;
        }
        case "ui/notifications/host-context-changed":
          try { var hc = msg.params || {}; if (hc.theme) applyTheme(hc.theme); redraw(); } catch (e) { /* ignore */ }
          break;
        default: break;
      }
    });
    request("ui/initialize", {
      appInfo: { name: opts.name || "report-view", version: opts.version || "1.0.0" },
      appCapabilities: { availableDisplayModes: ["inline"] },
      protocolVersion: "2026-01-26"
    }).then(function (res) {
      var hc = res && res.hostContext;
      if (hc && hc.theme) applyTheme(hc.theme);
      redraw();
      notify("ui/notifications/initialized", {});
      status("MCP App · handshake complete, awaiting data");
    }).catch(function (err) { status("MCP App · ui/initialize failed: " + ((err && (err.message || err.code)) || err)); });
    status("MCP App · handshaking");
    // Redraw on a WIDTH change only. The host sizes the frame to the height this
    // view reports, so a height-only resize is our own report coming back; a
    // redraw there clears the canvases, shifts the height, and loops.
    var lastW = window.innerWidth;
    window.addEventListener("resize", function () { if (window.innerWidth === lastW) return; lastW = window.innerWidth; rerender(); });
    // an OS theme flip (no host theme set) and a late-arriving font both change what a canvas should show
    try { window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", rerender); } catch (e) { /* old engines */ }
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(rerender);
    if (sizer) sizer.observe(doc.body);
    doc.addEventListener("visibilitychange", function () { reportSize(); });
    doc.addEventListener("click", onLinkClick);
    return { reportSize: reportSize, redraw: rerender };
  }

  return {
    el: el, esc: esc, num: num, inr: inr, cr: cr, lakhCr: lakhCr, rupees: rupees, pct: pct, signpct: signpct, cls: cls,
    fdate: fdate, fstamp: fstamp, clean: clean, minus: minus,
    masthead: masthead, tabs: tabs, seg: seg, kpis: kpis, kv: kv, hbars: hbars, fades: fades, overlay: overlay,
    status: status, layout: layout,
    palette: palette, prep: prep, nice: nice, gutter: gutter, fit: fit, rr: rr, hline: hline, noChart: noChart,
    bindTip: bindTip, showTip: showTip, hideTip: hideTip, lineChart: lineChart, barChart: barChart,
    link: link, openLink: openLink, bridge: bridge, reportSize: reportSize, stats: stats
  };
})();
