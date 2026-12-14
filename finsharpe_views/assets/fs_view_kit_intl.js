/* View kit, international formatters: an optional addition to FS.
 *
 * Inlined into the view's FS_KIT_INTL_JS placeholder, which sits after the
 * kit script's placeholder. It adds the formatters a view about markets
 * outside India needs, and changes nothing the kit already defines: FS.num
 * keeps Indian grouping and FS.fstamp keeps reading IST. Its comments ship with
 * the view, so they name no product, brand or vendor.
 *
 * Every formatter returns "\u2014" (an em dash, as the kit does) for a missing
 * value, and writes a negative with a true minus. Output never depends on the
 * browser's own locale or zone, except where "local" is asked for.
 *
 *   FS.wnum(n, dp)          Western grouping: 1,234,567.89; dp fixed when
 *                           given, else up to 2 decimals as needed
 *   FS.money(n, ccy, dp)    "$1,234.56", "€1,234.56", "£12.34",
 *                           "¥1,235", "CA$1,234.56" (ISO 4217 code; dp
 *                           defaults to the currency's own minor unit).
 *                           GBX / GBp is a price in pence: "1,234.5p"
 *                           (dp default 1, trailing zero kept: "45.0p").
 *                           An unknown code: "1,234.56 XYZ"; none, or
 *                           anything but three letters: the number alone.
 *   FS.compact(n, dp=1)     "950", "1.2K", "3.4M", "1.2B", "5T"; a trailing
 *                           ".0" is dropped, and 999,950 is "1M", not "1000K"
 *   FS.cmoney(n, ccy, dp=1) compact money: "$1.2B", "−€3.4M",
 *                           GBX: "1.2Kp"
 *   FS.ccy(ccy)             the prefix money uses: "$", "€", "CA$"; "p" for
 *                           pence (a suffix); "" for an unknown code
 *   FS.zstamp(t, zone, label)
 *                           an instant on a zone's wall clock, in the shape
 *                           of the kit's FS.fstamp: "12 Oct 2026, 16:00 ET".
 *                           t is an ISO string with Z or an offset, or epoch
 *                           milliseconds; an ISO string with no offset is read
 *                           as UTC. zone is "ET" (New York), "UTC", "local"
 *                           (the viewer's own zone) or any IANA zone
 *                           ("Europe/London"). label overrides the zone's
 *                           name in the output; by default it is "ET", "UTC",
 *                           or the short name the browser gives the zone.
 *   FS.zdate(t, zone)       the date alone on that clock: "12 Oct 2026"
 */
(function (FS) {
  "use strict";
  if (!FS || typeof FS.num !== "function") throw new Error("fs_view_kit_intl.js must come after fs_view_kit.js");
  var MISSING = "\u2014", MINUS = "\u2212";
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var ZONES = { ET: ["America/New_York", "ET"], UTC: ["UTC", "UTC"] };
  var PENCE = { GBX: 1, GBp: 1 };

  function bad(n) { return n === undefined || n === null || n === "" || isNaN(n) || !isFinite(n); }
  // a figure that rounds to zero at the shown precision carries no sign
  function signed(n, body, shown) { return (n < 0 && Number(shown) !== 0 ? MINUS : "") + body; }

  function group(a, minDp, maxDp) {
    return a.toLocaleString("en-US", { minimumFractionDigits: minDp, maximumFractionDigits: maxDp });
  }
  function wnum(n, dp) {
    if (bad(n)) return MISSING;
    n = Number(n);
    var a = Math.abs(n), s = dp === undefined ? group(a, 0, 2) : group(a, dp, dp);
    return signed(n, s, s.replace(/,/g, ""));
  }

  // a currency code is three letters; anything else is ignored, never echoed into the output
  function code(ccy) {
    var c = ccy === undefined || ccy === null ? "" : String(ccy).trim();
    return /^[A-Za-z]{3}$/.test(c) ? c : "";
  }
  function isPence(c) { return PENCE[c] === 1 || c.toUpperCase() === "GBX"; }
  // the currency's symbol and minor unit from the en-US locale, or null for a code it rejects
  function currencyInfo(c) {
    if (!/^[A-Za-z]{3}$/.test(c)) return null;
    try {
      var f = new Intl.NumberFormat("en-US", { style: "currency", currency: c.toUpperCase() });
      var sym = "";
      f.formatToParts(1).forEach(function (p) { if (p.type === "currency") sym = p.value; });
      return { sym: sym, dp: f.resolvedOptions().maximumFractionDigits };
    } catch (e) { return null; }
  }
  function ccy(c) {
    c = code(c);
    if (!c) return "";
    if (isPence(c)) return "p";
    var info = currencyInfo(c);
    // a symbol that is only the code itself means the locale has none for it
    return info && info.sym.toUpperCase() !== c.toUpperCase() ? info.sym : "";
  }
  function money(n, c, dp) {
    if (bad(n)) return MISSING;
    n = Number(n);
    c = code(c);
    var a = Math.abs(n), s;
    if (c && isPence(c)) {
      s = group(a, dp === undefined ? 1 : dp, dp === undefined ? 1 : dp);
      return signed(n, s + "p", s.replace(/,/g, ""));
    }
    var info = c ? currencyInfo(c) : null;
    var d = dp === undefined ? (info ? info.dp : 2) : dp;
    s = group(a, d, d);
    var sym = c ? ccy(c) : "";
    if (c && !sym) return signed(n, s + " " + c.toUpperCase(), s.replace(/,/g, ""));
    return signed(n, sym + s, s.replace(/,/g, ""));
  }

  var TIERS = [[1, ""], [1e3, "K"], [1e6, "M"], [1e9, "B"], [1e12, "T"]];
  function trim(s) { return s.indexOf(".") < 0 ? s : s.replace(/0+$/, "").replace(/\.$/, ""); }
  // [digits, suffix] for a = |n|, rounded to dp; a value that rounds up to 1000 moves to the next tier
  function compactParts(a, dp) {
    var i = 0;
    while (i < TIERS.length - 1 && a >= TIERS[i + 1][0]) i++;
    var v = (a / TIERS[i][0]).toFixed(dp);
    if (Number(v) >= 1000 && i < TIERS.length - 1) v = (a / TIERS[++i][0]).toFixed(dp);
    return [trim(v), TIERS[i][1]];
  }
  function compact(n, dp) {
    if (bad(n)) return MISSING;
    n = Number(n);
    var p = compactParts(Math.abs(n), dp === undefined ? 1 : dp);
    return signed(n, p[0] + p[1], p[0]);
  }
  function cmoney(n, c, dp) {
    if (bad(n)) return MISSING;
    n = Number(n);
    c = code(c);
    var p = compactParts(Math.abs(n), dp === undefined ? 1 : dp), body = p[0] + p[1];
    if (c && isPence(c)) return signed(n, body + "p", p[0]);
    var sym = c ? ccy(c) : "";
    if (c && !sym) return signed(n, body + " " + c.toUpperCase(), p[0]);
    return signed(n, sym + body, p[0]);
  }

  // ---- stamps ----
  function instant(t) {
    if (t === undefined || t === null || t === "") return null;
    if (typeof t === "number") return isFinite(t) ? new Date(t) : null;
    var s = String(t).trim();
    var m = /^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?))?\s*(Z|[+-]\d{2}:?\d{2})?$/i.exec(s);
    if (!m) return null;
    var off = m[3] ? (m[3].toUpperCase() === "Z" ? "Z" : m[3].replace(/^([+-]\d{2})(\d{2})$/, "$1:$2")) : "Z";
    var d = new Date(m[1] + "T" + (m[2] || "00:00") + off);
    return isNaN(d.getTime()) ? null : d;
  }
  function zoneOf(zone) {
    if (zone === undefined || zone === null || zone === "local") {
      return [Intl.DateTimeFormat().resolvedOptions().timeZone, null];
    }
    var k = String(zone), own = Object.prototype.hasOwnProperty;
    var z = own.call(ZONES, k) ? ZONES[k] : own.call(ZONES, k.toUpperCase()) ? ZONES[k.toUpperCase()] : null;
    return z ? [z[0], z[1]] : [String(zone), null];
  }
  function wall(d, tz) {
    var parts = {};
    new Intl.DateTimeFormat("en-US", {
      timeZone: tz, year: "numeric", month: "numeric", day: "numeric",
      hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZoneName: "short"
    }).formatToParts(d).forEach(function (p) { parts[p.type] = p.value; });
    return parts;
  }
  function zparts(t, zone) {
    var d = instant(t);
    if (!d) return null;
    var z = zoneOf(zone), p;
    try { p = wall(d, z[0]); } catch (e) { return null; }
    var date = (+p.day) + " " + MON[+p.month - 1] + " " + p.year;
    // en-US names a zero offset "GMT+0"; say "GMT"
    var name = z[1] || (p.timeZoneName || z[0]).replace(/^GMT\+0$/, "GMT");
    return { date: date, time: p.hour + ":" + p.minute, name: name };
  }
  function zstamp(t, zone, label) {
    var p = zparts(t, zone);
    if (!p) return t === undefined || t === null ? "" : String(t);
    return p.date + ", " + p.time + " " + (label || p.name);
  }
  function zdate(t, zone) {
    var p = zparts(t, zone);
    return p ? p.date : (t === undefined || t === null ? "" : String(t));
  }

  var add = { wnum: wnum, money: money, ccy: ccy, compact: compact, cmoney: cmoney, zstamp: zstamp, zdate: zdate };
  Object.keys(add).forEach(function (k) {
    if (Object.prototype.hasOwnProperty.call(FS, k)) throw new Error("FS." + k + " is already defined");
    FS[k] = add[k];
  });
})(typeof FS === "undefined" ? undefined : FS);
