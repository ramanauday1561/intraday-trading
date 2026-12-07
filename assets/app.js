"use strict";
const DATA_URL = "data/signals.json";
const VAPID_PUBLIC = "BISlGtzJw0dzaj5ikAkMcMRqCsv4VHbSulg9dtFFWR6XKlsp4bprM8nVnw1aAwnvo7EXRksw_zcD-gfqhSymRg4"; // public half only; the private key lives in a GitHub secret
const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } },
};
const VIEWS = ["ARENA", "TODAY", "MONEY", "ACTION", "LONG", "SHORT", "ALL", "RECORD", "BACKTEST"];
// One-time move from the old 5% default to 1% (a risk the user typed in themselves is kept unless it was exactly the old default).
if (!store.get("riskDefault1", false)) { if (store.get("riskPct", null) === 5) store.set("riskPct", 1); store.set("riskDefault1", true); }
const state = { data: null, filter: VIEWS.includes(store.get("view", "ARENA")) ? store.get("view", "ARENA") : "ARENA", capital: store.get("capital", null), riskPct: store.get("riskPct", null) };

// DOM builder: text is always set via textContent, so RSS headlines can never inject markup.
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k != null && k !== false) e.append(k.nodeType ? k : document.createTextNode(String(k)));
  return e;
}
// Inline icons (Lucide-style strokes, MIT). Static markup only, so innerHTML here never touches data.
const ICONS = {
  sliders: '<path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>',
  calendar: '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
  up: '<path d="m22 7-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
  down: '<path d="m22 17-8.5-8.5-5 5L2 7"/><path d="M16 17h6v-6"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  chart: '<path d="M3 3v18h18"/><path d="M18 17V9M13 17V5M8 17v-3"/>',
  flask: '<path d="M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2h12.4a1.5 1.5 0 0 0 1.3-2L14 9V3"/><path d="M7 15h10"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  target: '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  enter: '<path d="m15 10 5 5-5 5"/><path d="M4 4v7a4 4 0 0 0 4 4h12"/>',
  exit: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  check: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  x: '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6M9 9l6 6"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  wallet: '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
  ban: '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4M12 17h.01"/>',
  layers: '<path d="m12 2 10 5-10 5L2 7l10-5z"/><path d="m2 17 10 5 10-5M2 12l10 5 10-5"/>',
  hash: '<path d="M4 9h16M4 15h16M10 3 8 21M16 3l-2 18"/>',
  percent: '<path d="M19 5 5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
  trophy: '<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6M18 9h1.5a2.5 2.5 0 0 0 0-5H18M4 22h16M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22M18 2H6v7a6 6 0 0 0 12 0V2Z"/>',
  replay: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
  back: '<path d="m15 18-6-6 6-6"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5M12 15V3"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  arena: '<path d="M3 20h18M6 20V11M12 20V5M18 20v-8"/>',
};
function ico(name, extra) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "ico" + (extra ? " " + extra : "")); s.setAttribute("aria-hidden", "true");
  s.innerHTML = ICONS[name] || "";
  return s;
}
const dirIco = (d) => (d === "LONG" ? ico("up") : d === "SHORT" ? ico("down") : ico("ban"));
const stat = (icon, k, v, c) => h("div", { class: "stat" }, h("div", { class: "k" }, ico(icon), k), h("div", { class: "v num " + (c || "") }, v));
const fact = (icon, text, c) => h("span", { class: "fact" + (c ? " " + c : "") }, ico(icon), text);
const tip = (text) => h("details", { class: "info-tip" }, h("summary", {}, ico("info"), "How"), text);
const fmt = (n, d = 2) => (n == null || Number.isNaN(n) ? "—" : Number(n).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }));
const sgn = (n, d = 2) => (n == null ? "—" : (n > 0 ? "+" : "") + fmt(n, d));
const cls = (n) => (n > 0 ? "up" : n < 0 ? "dn" : "mu");
// Replace an element's content, skipping null/false parts (optional pieces), so "null" is never printed.
const fill = (el, ...kids) => el.replaceChildren(...kids.flat().filter((k) => k != null && k !== false));
const label = (s) => String(s || "").replace(/_/g, " ").toLowerCase().replace(/^\w|\s\w/g, (m) => m.toUpperCase());

// Paper money: every suggested trade is "taken" with the ⚙ capital and risk %, sized exactly like the app's
// suggested quantity (risk / stop distance, capped at 5x capital), with 0.06% round-trip costs.
const LEVERAGE = 5;
// Zerodha intraday charges + slippage for one round trip (same schedule as engine/charges.py).
function charges(entry, exit, q, long) {
  if (!(q > 0)) return 0;
  const [buy, sell] = long ? [entry, exit] : [exit, entry], bv = buy * q, sv = sell * q;
  const brk = Math.min(20, bv * 0.0003) + Math.min(20, sv * 0.0003), exch = (bv + sv) * 0.0000297, sebi = (bv + sv) * 0.000001;
  return brk + exch + sebi + (brk + exch + sebi) * 0.18 + sv * 0.00025 + bv * 0.00003 + (bv + sv) * 0.0001;
}
function account() {
  return { cap: state.capital ?? state.data?.meta.capital ?? 100000, risk: state.riskPct ?? state.data?.meta.risk_pct ?? 1 };
}
function paper(long, fill, exit, sd, sizeMult) {
  const { cap, risk } = account();
  if (!(sd > 0) || fill == null || exit == null) return null;
  const q = Math.max(0, Math.min(Math.floor((cap * risk / 100) * (sizeMult ?? 1) / sd), Math.floor((cap * LEVERAGE) / fill)));
  const pnl = (long ? 1 : -1) * (exit - fill) * q - charges(fill, exit, q, long);
  return { q, invested: q * fill, pnl };
}
const rupees = (n) => (n < 0 ? "−₹" : "₹") + fmt(Math.abs(n), 0);
const signedRupees = (n) => (n > 0 ? "+" : "") + rupees(n);

function qty(s) {
  const risk = (state.capital ?? state.data.meta.capital) * ((state.riskPct ?? state.data.meta.risk_pct) / 100) * s.risk.size_multiplier;
  const d = s.execution.stop_distance;
  return d > 0 ? (() => { const cap = (state.capital ?? state.data.meta.capital) * 5; const qq = Math.min(Math.floor(risk / d), Math.floor(cap / s.price.ltp)); return { q: qq, risk: qq * d }; })() : { q: 0, risk };
}

// One quiet status line instead of stacked banners. Warnings only when they matter for trading right now:
// demo data, stale data during market hours, or missing stocks.
// One short status line: phase · time (· Kite · checkpoint). Warnings only when they matter right now.
function banners(offline) {
  const m = state.data.meta, hl = m.health || {};
  const phase = { ACTIVE: "Live", MORATORIUM: "Opening", PRE_OPEN: "Pre-open", LATE: "Exits only", CLOSED: "Closed" }[m.session_phase] || m.session_phase;
  const updated = new Date(m.generated_at).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hour12: false });
  const age = (Date.now() - new Date(m.generated_at)) / 60000, marketHours = m.session_phase !== "CLOSED";
  const parts = [m.mode === "demo" ? "Demo data" : phase, updated];
  if (m.mode === "live" && (hl.kite || {}).connected) parts.push("Kite");
  if (state.src === "vps") parts.push("VPS");
  if (state.server && state.server.mode === "real" && !state.server.kite && marketHours) { parts.push("no Kite login"); level = "warn"; }
  if (m.checkpoint && m.session_phase === "ACTIVE") parts.push("@" + m.checkpoint);
  let level = m.mode === "demo" ? "warn" : marketHours ? "ok" : "idle";
  if (m.mode === "live" && marketHours && age > 25) { parts.push(`${Math.round(age)} min old`); level = "warn"; }
  if (m.mode === "live" && hl.missing && hl.missing.length) { parts.push(`missing ${hl.missing.length}`); level = "warn"; }
  if (offline) { parts.push("offline"); level = "warn"; }
  fill($("status"), h("span", { class: "dot " + level }), parts.join(" · "));
}

function macro() {
  const M = state.data.macro;
  const item = (k, v, c) => h("span", { class: "strip-item" }, h("span", { class: "k" }, k), " ", h("b", { class: "num " + (c || "") }, v));
  fill($("macro"),
    item("NIFTY", `${fmt(M.nifty.ltp, 0)} ${sgn(M.nifty.chg_pct)}%`, cls(M.nifty.chg_pct)),
    M.banknifty ? item("BANK", `${fmt(M.banknifty.ltp, 0)} ${sgn(M.banknifty.chg_pct)}%`, cls(M.banknifty.chg_pct)) : null,
    item("VIX", fmt(M.india_vix, 1)));
}

async function backtest() {
  const el = $("list");
  state.btKey = state.btKey || "backtest"; state.bts = state.bts || {};
  if (state.bts[state.btKey] === undefined) {
    try { const r = await fetch(`data/${state.btKey}.json?t=${Date.now()}`, { cache: "no-store" }); state.bts[state.btKey] = r.ok ? await r.json() : null; } catch { state.bts[state.btKey] = null; }
  }
  const b = state.bts[state.btKey];
  const switcher = h("div", {}, subnav("SEASONS"), h("nav", { class: "chips" }, [["backtest", "5-min"], ["backtest_hourly", "Hourly 2y"], ["forward_test", "Forward"]].map(([k, t]) =>
    h("button", { class: "chip" + (state.btKey === k ? " on" : ""), onclick: () => { state.btKey = k; backtest(); } }, t))));
  const ci = (c) => (c ? `${sgn(c[0], 2)}…${sgn(c[1], 2)}` : "—");
  if (state.btKey === "forward_test" && b && b.hypothesis) {
    const H = b.hypothesis, O = H.opposed || {};
    const v = { INSUFFICIENT_DATA: ["clock", "Not enough data yet", ""], SUPPORTED: ["check", "Supported", "acc"], NOT_SUPPORTED: ["x", "Not supported", "dn"] }[H.verdict] || ["info", H.verdict, ""];
    return fill(el, switcher,
      h("div", { class: "hero" }, h("div", { class: "cap" }, ico("flask"), `H1 · opposed-news trades · ${b.period ? b.period.sessions + " days" : "no days yet"}`),
        h("div", { class: "big num " + cls(O.avg_net_r) }, O.trades ? sgn(O.avg_net_r, 3) + "R" : "—"),
        h("div", { class: "stats" }, stat("hash", "Trades", `${O.trades || 0}/${H.min_trades_required}`), stat("check", "Win", O.trades ? O.win_rate_pct + "%" : "—"),
          stat("percent", "95% CI", ci(H.opposed_ci95), "small"))),
      h("div", { class: "facts" }, fact(v[0], v[1], v[2]), fact("list", `Others: ${H.other_trades?.trades || 0} · ${sgn(H.other_trades?.avg_net_r ?? null, 3)}R`)),
      tip("Pre-registered: trades that oppose a material news signal earn > 0R after costs. Only sessions after 9 Nov count. See preregistration.md."));
  }
  if (!b || !b.with_news) return fill(el, switcher, h("div", { class: "empty" }, ico("flask"), h("div", { class: "big" }, "Not run yet")));
  const S = b.with_news, w = S.walk_forward, sel = w && w.selected;
  const verdict = { NO_EDGE_DEMONSTRATED: ["x", "No edge", "dn"], POSITIVE_BUT_NOT_SIGNIFICANT: ["info", "Positive, not significant", ""],
    EDGE_SUPPORTED_OUT_OF_SAMPLE: ["check", "Edge out-of-sample", "acc"] };
  const vv = sel ? verdict[sel.verdict] : null;
  fill(el, switcher,
    h("div", { class: "hero" },
      h("div", { class: "cap" }, ico("flask"), `${b.resolution} · ${b.period.sessions} days · avg per trade after costs`),
      h("div", { class: "big num " + cls(S.avg_net_r) }, sgn(S.avg_net_r, 3) + "R"),
      h("div", { class: "stats" }, stat("hash", "Trades", S.trades), stat("check", "Win", S.win_rate_pct + "%"), stat("chart", "PF", S.profit_factor ?? "—")),
      h("div", { class: "stats" }, stat("percent", "@1% risk", sgn(S.return_pct_risk1, 1) + "%", cls(S.return_pct_risk1)),
        stat("down", "Worst day", sgn(S.worst_day_pct_risk1, 1) + "%", "dn"), stat("wallet", "Cost", fmt(S.avg_cost_r, 3) + "R"))),
    w ? h("div", { class: "hero" },
      h("div", { class: "cap" }, ico("target"), `Unseen test · ${w.test_sessions[2]} days`),
      h("div", { class: "big num " + cls(w.baseline_test.avg_net_r) }, w.baseline_test.trades ? sgn(w.baseline_test.avg_net_r, 3) + "R" : "—"),
      h("div", { class: "stats" }, stat("hash", "Trades", w.baseline_test.trades || 0), stat("percent", "95% CI", ci(w.baseline_test_ci95), "small"),
        stat("check", "Win", w.baseline_test.trades ? w.baseline_test.win_rate_pct + "%" : "—"))) : null,
    vv ? h("div", { class: "facts" }, fact(vv[0], vv[1], vv[2]), fact("info", `No-news run: ${sgn(b.without_news.avg_net_r, 3)}R`)) : null,
    tip(`${b.scan}. ${b.news_headlines} headlines replayed point-in-time. ${(b.caveats || []).join(" ")}`),
    ...(b.trades || []).slice(-20).reverse().map((x) => h("div", { class: "card " + x.direction },
      h("div", { class: "tcard-top" },
        h("div", {}, h("div", { class: "sym" }, x.symbol), h("div", { class: "meta" }, h("span", { class: "pill " + x.direction }, dirIco(x.direction), x.direction), `${x.date.slice(5)} ${x.signal_time}`)),
        h("div", { class: "pnl num " + cls(x.r_multiple) }, `${sgn(x.r_multiple, 2)}R`)))));
}

// The order server on the VPS (address and passcode typed once in Settings, kept on this phone only). It also runs the
// engine and serves its files at /data/; the app shows whichever copy is newer, the VPS's or GitHub Pages'.
const SRV_DEFAULT = "https://intraday.189-72-149-115.sslip.io"; // the owner's VPS; public (only the passcode is secret)
const SRV = { url: () => String(store.get("srvUrl", "") || SRV_DEFAULT).trim().replace(/\/+$/, ""), code: () => String(store.get("srvCode", "") || "").trim() };
async function srvData(name) {
  if (!SRV.url()) return null;
  try { const r = await fetch(`${SRV.url()}/data/${name}.json?t=${Date.now()}`, { cache: "no-store", signal: AbortSignal.timeout(5000) }); return r.ok ? await r.json() : null; } catch { return null; }
}
async function api(path, method) {
  let r;
  try { r = await fetch(SRV.url() + path, { method: method || "GET", cache: "no-store", headers: { Authorization: "Bearer " + SRV.code() }, signal: AbortSignal.timeout(20000) }); }
  catch { throw new Error("The order server cannot be reached."); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "The order server answered " + r.status);
  return j;
}
async function getJSON(name) {
  if (name === "today_log" && state.src === "vps") { const v = await srvData(name); if (v) return v; }
  try { const r = await fetch(`data/${name}.json?t=${Date.now()}`, { cache: "no-store" }); return r.ok ? await r.json() : null; } catch { return null; }
}
const STATE_LABEL = { OPEN: "Open", TARGET: "Target hit", STOPPED: "Stopped out", BREAKEVEN: "Breakeven exit", CLOSED_1515: "Day-end close", PENDING: "Waiting for entry", NO_DATA: "No data" };

// Where the price sits on the trade's path: stop-loss (-1R) on the left, entry, the breakeven trigger
// (+1R) and the target (+rr R) on the right. Works the same for longs and shorts because it is in R.
function tradeBar(e, st) {
  if (st.fill == null || st.r == null) return null;
  const rr = e.rr || 2, lo = -1, span = rr - lo, be = e.breakeven_after_r;
  const pos = (r) => Math.min(100, Math.max(0, ((r - lo) / span) * 100));
  const now = pos(st.r), zero = pos(0), up = st.r >= 0;
  const moved = st.stop_now != null && st.stop_now === st.fill;
  let note;
  if (st.state === "TARGET") note = "Target reached.";
  else if (st.state === "STOPPED") note = "Stop-loss hit.";
  else if (st.state === "BREAKEVEN") note = "Came back to entry after +1R: closed at breakeven.";
  else if (st.state === "CLOSED_1515") note = `Closed at ${st.at || "day end"} at ${sgn(st.r, 2)}R.`;
  else if (st.r < 0) note = `${Math.round(-st.r * 100)}% of the way to the stop-loss.`;
  else if (be != null && st.r < be && !moved) note = `${Math.round((st.r / be) * 100)}% of the way to the breakeven trigger (then the stop moves to entry).`;
  else note = `${Math.round((st.r / rr) * 100)}% of the way to the target${moved ? "; stop is now at entry" : ""}.`;
  return h("div", { class: "tbar", "aria-label": note },
    h("div", { class: "tbar-track" },
      h("i", { class: "tbar-fill " + (up ? "up" : "dn"), style: `left:${Math.min(zero, now)}%;width:${Math.abs(now - zero)}%` }),
      h("span", { class: "tbar-tick", style: `left:${zero}%` }),
      be != null ? h("span", { class: "tbar-tick be", style: `left:${pos(be)}%` }) : null,
      h("span", { class: "tbar-dot " + (up ? "up" : "dn"), style: `left:${now}%` })),
    h("div", { class: "tbar-labels" },
      h("span", { style: "left:0" }, moved ? "SL→entry" : "SL"),
      h("span", { style: `left:${zero}%` }, "Entry"),
      be != null ? h("span", { style: `left:${pos(be)}%` }, `+${be}R`) : null,
      h("span", { style: "left:100%" }, "Target")));
}

const istToday = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
const shortDate = (d) => new Date(d + "T12:00:00+05:30").toLocaleDateString("en-IN", { timeZone: "Asia/Kolkata", weekday: "short", day: "numeric", month: "short" });

// Paper results for one day's journal (live or replayed): trades taken, booked and still-open P&L.
function dayStats(L) {
  const legs = (L.entries || []).map((e) => { const st = e.status || {}; return { e, st, p: paper(e.direction === "LONG", st.fill, st.price, e.stop_distance, e.size_mult) }; });
  const taken = legs.filter((x) => x.p && x.p.q > 0);
  const booked = taken.filter((x) => x.st.state !== "OPEN").reduce((a, x) => a + x.p.pnl, 0);
  const open = taken.filter((x) => x.st.state === "OPEN").reduce((a, x) => a + x.p.pnl, 0);
  return { taken: taken.length, booked, open, total: booked + open, wins: taken.filter((x) => x.p.pnl > 0).length };
}

// Days before live journals were saved exist only as after-close replays (Record): show them in the same shape.
function replayLog(R, date) {
  const d = (R?.days || []).find((x) => x.date === date);
  if (!d) return null;
  const REASON = { EOD: "CLOSED_1515", STOP: "STOPPED", TARGET: "TARGET", BREAKEVEN: "BREAKEVEN" };
  const entries = d.trades.map((t) => {
    const sgn = t.direction === "LONG" ? 1 : -1, sd = t.stop_distance;
    return { symbol: t.symbol, direction: t.direction, setup: t.setup, signal_time: t.signal_time, conviction: t.conviction, stop_distance: sd, rr: 2,
      breakeven_after_r: 1, size_mult: t.size_mult, option_idea: null, contradiction: null,
      status: { state: REASON[t.reason] || t.reason, fill: t.entry, stop: sd ? t.entry - sgn * sd : null, target: sd ? t.entry + sgn * 2 * sd : null,
        price: t.exit, at: t.reason === "EOD" ? (t.exit_time || "day end") : "", r: t.r_multiple } };
  });
  return { date, mode: "replay", entries, summary: { signals: entries.length, open: 0 } };
}

// Day rules (engine/dayrules.py): the day's first trade fixes the direction; no new trades after -2R of closed trades.
// Day rules, checks and replay differences as short icon facts instead of sentences.
function dayFacts(L, replay) {
  const es = L.entries || [], out = [];
  const closed = ["STOPPED", "BREAKEVEN", "TARGET", "CLOSED_1515"];
  if (es.length) {
    const first = es[0].direction, booked = es.reduce((a, e) => a + (closed.includes(e.status?.state) && e.status.r != null ? e.status.r : 0), 0);
    out.push(fact(first === "LONG" ? "up" : "down", first === "LONG" ? "Longs only" : "Shorts only"));
    out.push(booked <= -2 ? fact("ban", "Loss limit hit", "dn") : fact("shield", `${sgn(booked, 2)}R of −2R`));
  } else {
    const times = Object.keys(L.checks || {}).sort();
    if (times.length) {
      out.push(fact("clock", `${times.length} checks`));
      (L.checks[times[times.length - 1]].closest || []).slice(0, 2).forEach((x) =>
        out.push(fact(x.bias === "LONG" ? "up" : "down", `${x.symbol} · ${x.blockers.length ? x.blockers.map((b) => BLOCK_SHORT[b] || label(b)).join(", ") : "ok"}`)));
    }
  }
  if (replay && L.mode !== "replay" && L.checks) {
    const live = new Set(es.map((e) => e.symbol + e.direction));
    const extra = replay.entries.filter((e) => !live.has(e.symbol + e.direction));
    if (extra.length) out.push(fact("replay", `Replay: ${extra.map((e) => e.symbol).join(", ")} ${signedRupees(dayStats({ entries: extra }).total)}`, "acc"));
  }
  return out.length ? h("div", { class: "facts" }, out) : null;
}

const BLOCK_SHORT = { AGAINST_NIFTY: "vs NIFTY", LATE_ENTRY: "late", CHASE: "chasing", COST: "costs", ATR_RANGE: "range", STRUCTURE: "no breakout", HAWKES: "weak flow", LOW_CONVICTION: "weak", DAY_DIRECTION: "against day",
  DAY_LOSS_LIMIT: "loss limit", LIQUIDITY: "illiquid", UPPER_CIRCUIT: "circuit", LOWER_CIRCUIT: "circuit", SESSION_LATE: "late", SESSION_CLOSED: "closed",
  SESSION_PRE_OPEN: "pre-open", SESSION_MORATORIUM: "too early" };
const BLOCK_WORDS = { AGAINST_NIFTY: "against the market", LATE_ENTRY: "too late in the day", CHASE: "move already done", COST: "charges too high", ATR_RANGE: "not enough range left", STRUCTURE: "no clean breakout", HAWKES: "weak order flow", LOW_CONVICTION: "weak override",
  DAY_DIRECTION: "against today's direction", DAY_LOSS_LIMIT: "daily loss limit", LIQUIDITY: "low liquidity", UPPER_CIRCUIT: "near upper circuit", LOWER_CIRCUIT: "near lower circuit" };

const STATE_SHORT = { OPEN: ["clock", "Open"], TARGET: ["target", "Target"], STOPPED: ["x", "Stopped"], BREAKEVEN: ["shield", "Breakeven"],
  CLOSED_1515: ["exit", "Close"], PENDING: ["clock", "Waiting"], NO_DATA: ["alert", "No data"] };
const lvl = (icon, k, v) => h("div", { class: "lvl" }, h("div", { class: "k" }, ico(icon), k), h("div", { class: "v num" }, v));

function tradeCard(e, isLive) {
  const st = e.status || {}, oi = e.option_idea, ss = STATE_SHORT[st.state] || ["info", st.state || "—"];
  const p = paper(e.direction === "LONG", st.fill, st.price, e.stop_distance, e.size_mult);
  return h("button", { class: "card " + e.direction, onclick: () => (isLive ? openSheet(e.symbol) : null) },
    h("div", { class: "tcard-top" },
      h("div", {}, h("div", { class: "sym" }, e.symbol),
        h("div", { class: "meta" }, h("span", { class: "pill " + e.direction }, dirIco(e.direction), e.direction), ico("clock"), e.signal_time, ico(ss[0]), ss[1])),
      h("div", {}, h("div", { class: "pnl num " + cls(p?.pnl) }, p && p.q > 0 ? signedRupees(p.pnl) : "—"),
        h("div", { class: "sub num " + cls(st.r), style: "text-align:right" }, st.r != null ? sgn(st.r, 2) + "R" : ""))),
    tradeBar(e, st),
    st.fill != null ? h("div", { class: "levels" }, lvl("enter", "Entry", fmt(st.fill)), lvl("shield", "Stop", fmt(st.stop_now ?? st.stop)),
      lvl("target", "Target", fmt(st.target)), lvl(st.state === "OPEN" ? "clock" : "exit", st.state === "OPEN" ? "Now" : "Exit", fmt(st.price))) : null,
    p && p.q > 0 ? h("div", { class: "sub num", style: "margin-top:6px" }, `${p.q} sh · ${rupees(p.invested)}`) : null,
    oi ? h("div", { class: "opt " + e.direction }, ico("layers"), ` ${oi.action} ${oi.strike} · ${oi.expiry}`) : null);
}

function journalView(L, isLive, replay) {
  const A = account(), D = dayStats(L);
  return [
    h("div", { class: "hero" },
      h("div", { class: "cap" }, ico("wallet"), `Day P&L · ${rupees(A.cap)} @ ${A.risk}%`, L.mode === "replay" ? h("span", { class: "fact", style: "margin-left:auto" }, ico("replay"), "replay") : null),
      h("div", { class: "big num " + cls(D.total) }, signedRupees(D.total)),
      h("div", { class: "sm num " + cls(D.total) }, sgn((100 * D.total) / A.cap, 2) + "%"),
      h("div", { class: "stats" }, stat("hash", "Trades", D.taken), stat("check", "Booked", signedRupees(D.booked), cls(D.booked)),
        stat("clock", "Open", signedRupees(D.open), cls(D.open)))),
    dayFacts(L, replay),
    tip("Each signal is taken at the next 5-minute open with the suggested size (max 5× margin), follows its stop, breakeven and target, and closes by 15:15 (15:05 before 7 Dec 2026). Costs included. Account size in settings."),
    ...(L.entries.length ? L.entries.map((e) => tradeCard(e, isLive))
      : [h("div", { class: "empty" }, ico("clock"), h("div", { class: "big" }, "No trades"), isLive ? "Signals 10:05–14:40" : null)]),
  ];
}

async function today() {
  const el = $("list");
  const [L, I, R] = await Promise.all([getJSON("today_log"), getJSON("journal/index"), getJSON("track_record")]);
  if (state.filter !== "TODAY") return;
  const now = istToday();
  const liveLog = L && L.entries ? L : null;   // newest live journal: today's once trading starts, else the last session's
  const liveDays = new Set((I?.days || []).map((d) => d.date));
  const past = [...new Set([...liveDays, ...(R?.days || []).map((d) => d.date), ...(liveLog ? [liveLog.date] : [])])]
    .filter((d) => d !== now).sort().reverse();
  state.day = state.day || "today";
  const yesterday = new Date(Date.parse(now + "T12:00:00Z") - 864e5).toISOString().slice(0, 10);
  const chip = (k, t) => h("button", { class: "chip" + (state.day === k ? " on" : ""), onclick: () => { state.day = k; today(); } }, t);
  const days = h("nav", { class: "chips days", "aria-label": "Day" },
    chip("today", "Today"), ...past.slice(0, 10).map((d) => chip(d, d === yesterday ? "Yesterday" : shortDate(d))),
    past.length ? chip("all", "All") : null);
  // The live journal is the freshest copy of its day; saved journals and replays cover the rest.
  // If live updates were missing all day (empty list), the after-close replay is the better record of it.
  const logFor = async (d) => {
    const live = (liveLog && liveLog.date === d ? liveLog : null) || (liveDays.has(d) ? await getJSON("journal/" + d) : null);
    const replay = replayLog(R, d);
    // A live list that was checked most of the day (12+ of the 19 checkpoints) is the real record even when empty;
    // otherwise (refreshes missing) the after-close replay is the better account of the day.
    const covered = live && live.checks && Object.keys(live.checks).length >= 12;
    return live && (live.entries.length || covered || !replay || !replay.entries.length) ? live : replay || live;
  };

  if (state.day === "all") {
    const all = [...(liveLog && liveLog.date === now ? [now] : []), ...past];
    const rows = [];
    for (const d of all) {
      const log = await logFor(d);
      if (log) rows.push({ d, src: log.mode === "replay" ? "replay" : "live", ...dayStats(log) });
    }
    if (state.filter !== "TODAY" || state.day !== "all") return;
    const A = account(), total = rows.reduce((a, r) => a + r.total, 0), trades = rows.reduce((a, r) => a + r.taken, 0);
    const winDays = rows.filter((r) => r.total > 0).length, maxAbs = Math.max(1, ...rows.map((r) => Math.abs(r.total)));
    const tile = (k, v, c) => h("div", { class: "tile" }, h("div", { class: "k" }, k), h("div", { class: "v " + (c || "") }, v));
    return fill(el, days,
      h("div", { class: "hero" },
        h("div", { class: "cap" }, ico("trophy"), `All days · ${rupees(A.cap)} @ ${A.risk}%`),
        h("div", { class: "big num " + cls(total) }, signedRupees(total)),
        h("div", { class: "sm num " + cls(total) }, sgn((100 * total) / A.cap, 2) + "%"),
        h("div", { class: "stats" }, stat("check", "Days won", `${winDays}/${rows.length}`), stat("hash", "Trades", trades),
          stat("wallet", "Per day", signedRupees(rows.length ? total / rows.length : 0), cls(total)))),
      ...rows.map((r) => h("button", { class: "card dayrow", onclick: () => { state.day = r.d === now ? "today" : r.d; today(); } },
        h("div", { class: "row" }, h("div", {}, h("b", {}, r.d === now ? "Today" : shortDate(r.d)),
          h("div", { class: "meta sub", style: "display:flex;gap:5px;align-items:center" }, ico("hash"), `${r.taken}`, ico("check"), `${r.wins}`, r.src === "replay" ? ico("replay") : null)),
          h("b", { class: "num " + cls(r.total) }, signedRupees(r.total))),
        h("div", { class: "bar" }, h("span", { class: "t" }, h("i", { style: `left:${r.total >= 0 ? 50 : 50 - (50 * Math.abs(r.total)) / maxAbs}%;width:${(50 * Math.abs(r.total)) / maxAbs}%;background:var(--${r.total >= 0 ? "up" : "dn"})` }))))));
  }
  if (state.day !== "today") {
    const log = await logFor(state.day);
    if (state.filter !== "TODAY") return;
    return fill(el, days, ...(log ? journalView(log, false, replayLog(R, state.day)) : [h("div", { class: "empty" }, "No data saved for that day.")]));
  }
  if (liveLog && liveLog.date === now) {
    const log = await logFor(now);
    if (state.filter !== "TODAY" || state.day !== "today") return;
    return fill(el, days, ...journalView(log, log === liveLog, replayLog(R, now)));
  }
  // Nothing for today yet: say why in a few words, and point to the last session.
  const dow = new Date(now + "T12:00:00+05:30").getUTCDay(), weekend = dow === 0 || dow === 6;
  const last = past[0];
  fill(el, days, h("div", { class: "empty" }, ico(weekend ? "calendar" : "clock"), h("div", { class: "big" }, weekend ? "Market closed" : "Starts 10:05"),
    weekend ? null : "First update ~10:15",
    last ? h("div", { style: "margin-top:12px" }, h("button", { class: "chip on", onclick: () => { state.day = last; today(); } }, `${shortDate(last)} →`)) : null));
}

// Money: the real Kite account (whole account, after charges) and the order server's own trades.
const money2 = (n) => (n < 0 ? "−₹" : "₹") + fmt(Math.abs(n), 2);
const signed2 = (n) => (n > 0 ? "+" : "") + money2(n);
const T_STATE = { entering: "Entering", open: "Open", exiting: "Closing", closed: "Closed", practice: "Open (practice)", "not entered": "Not entered" };
async function money() {
  const el = $("list");
  if (!SRV.url() || !SRV.code()) {
    return fill(el, h("div", { class: "empty" }, ico("wallet"), h("div", { class: "big" }, "Order server not set"), "Add its address and passcode in Settings.",
      h("div", { style: "margin-top:12px" }, h("button", { class: "btn", onclick: () => $("settingsBtn").click() }, "Open Settings"))));
  }
  if (!state.money) fill(el, h("div", { class: "empty" }, "Loading…"));
  let S, M;
  try { S = await api("/api/state"); } catch (e) {
    if (state.filter === "MONEY") fill(el, h("div", { class: "empty" }, ico("alert"), h("div", { class: "big" }, "No answer"), e.message));
    return;
  }
  try { M = await api("/api/money"); } catch (e) { M = { error: e.message }; }
  if (state.filter !== "MONEY") return;
  const key = JSON.stringify([S, M]);
  if (key === state.moneyKey && el.dataset.view === "MONEY") return;   // the 15 s refresh: redraw only when something changed
  state.moneyKey = key;
  state.money = true;
  const act = async (fn, ask) => { if (!confirm(ask)) return; try { await fn(); } catch (e) { alert(e.message); } money(); };
  const T = M.today, parts = [];
  if (T) {
    parts.push(h("div", { class: "hero" },
      h("div", { class: "cap" }, ico("wallet"), "This app · today after charges"),
      h("div", { class: "big num " + cls(T.net) }, T.net ? signed2(T.net) : money2(0)),
      h("div", { class: "stats" }, stat("enter", "Started", money2(T.start), "small"), stat("wallet", "Now", money2(T.now), "small"), stat("check", "Free", money2(M.free), "small"))),
      h("div", { class: "facts" }, fact("chart", "Trades " + (T.pnl ? signed2(T.pnl) : money2(0)), T.pnl < 0 ? "dn" : ""), fact("percent", "Charges " + money2(T.charges)), fact("hash", T.trades + " trades"),
        M.kite_free == null ? null : fact("link", "Free in Kite " + money2(M.kite_free) + " (shared with NIFTY)", M.kite_free < M.capital ? "dn" : "")));
    const tower = towerStage(capitalDays(M, S.day));
    if (tower) parts.push(tower, h("div", { class: "sub", style: "margin:4px 2px 10px" }, "Each day's starting capital · olive = gain, rust = loss, yellow = today"));
  } else parts.push(h("div", { class: "facts" }, fact("alert", M.error || "No numbers", "dn")));
  const L = S.limits, mode = { real: "REAL MONEY", practice: "PRACTICE · no orders", off: "OFF" }[S.mode] || S.mode;
  parts.push(h("div", { class: "facts" }, fact(S.mode === "real" ? "zap" : "ban", mode, S.mode === "real" ? "acc" : ""), fact(S.kite ? "check" : "x", S.kite ? "Kite login ✓" : "No Kite login", S.kite ? "" : "dn"),
    fact("layers", `${money2(S.used)} of ${rupees(L.capital)} used`), fact("shield", `${L.risk_pct}% a trade · stop at −${rupees(L.max_loss_day)}`),
    S.practice_pnl ? fact("flask", "Practice " + signed2(S.practice_pnl)) : null,
    S.locked ? fact("ban", "Locked: " + S.locked, "dn") : null));
  if (!S.trades.length) parts.push(h("div", { class: "empty" }, ico("clock"), h("div", { class: "big" }, "No trades yet"), "Signals are checked 10:05–14:35"));
  for (const t of [...S.trades].reverse()) {
    const liveT = ["entering", "open", "practice"].includes(t.status), pnl = t.net ?? (t.avg_in && t.ltp && t.status !== "not entered" ? (t.side === "LONG" ? 1 : -1) * (t.ltp - t.avg_in) * t.filled : null);
    parts.push(h("div", { class: "card " + t.side, style: "cursor:default" },
      h("div", { class: "row" }, h("div", {}, h("span", { class: "sym" }, t.symbol), " ", h("span", { class: "sub" }, `${t.side === "LONG" ? "Buy" : "Sell"} ${t.filled || t.qty} · ${t.signal || ""}${t.practice ? " · practice" : ""}`)),
        h("b", { class: "num " + cls(pnl) }, pnl == null ? "—" : signed2(pnl))),
      h("div", { class: "sub num", style: "margin-top:4px" }, `${T_STATE[t.status] || t.status}${t.why ? " · " + t.why : ""}`),
      t.avg_in ? h("div", { class: "sub num", style: "margin-top:2px" }, `In ${fmt(t.avg_in)} · ${t.avg_out ? "Out " + fmt(t.avg_out) : "Now " + fmt(t.ltp)} · Stop ${fmt(t.stop)} · Target ${fmt(t.target)}`) : null,
      liveT ? h("div", { style: "margin-top:8px" }, h("button", { class: "btn ghost", onclick: () => act(() => api(`/api/trades/${t.id}/exit`, "POST"), `Close ${t.symbol} now?`) }, "Close now")) : null));
  }
  parts.push(h("div", { style: "margin:12px 0" }, h("button", { class: "btn ghost", style: "width:100%;color:var(--dn);border-color:var(--dn)",
    onclick: () => act(() => api("/api/stop", "POST"), "Close everything and take no more trades today?") }, "Stop everything")));
  const hist = (M.history || []).filter((d) => d.d !== S.day).reverse();
  for (const d of hist) parts.push(h("div", { class: "card dayrow", style: "cursor:default" }, h("div", { class: "row" }, h("div", {}, h("b", {}, shortDate(d.d)), h("div", { class: "sub" }, `${d.trades} trades · charges ${money2(d.charges || 0)}`)), h("b", { class: "num " + cls(d.net) }, signed2(d.net ?? 0)))));
  fill(el, ...parts); el.dataset.view = "MONEY";
}
setInterval(() => { if (!document.hidden && state.filter === "MONEY" && SRV.url() && SRV.code()) money(); }, 15000);

async function record() {
  const el = $("list"), R = await getJSON("track_record");
  if (state.filter !== "RECORD") return;
  if (!R || !R.days || !R.days.length) return fill(el, subnav("SEASONS"), h("div", { class: "empty" }, ico("chart"), h("div", { class: "big" }, "No record yet"), "Starts after the first close"));
  const S = R.summary, A = account();
  const maxAbs = Math.max(0.5, ...R.days.map((d) => Math.abs(d.net_r)));
  const dayPnl = (d) => d.trades.reduce((a, t) => { const p = paper(t.direction === "LONG", t.entry, t.exit, t.stop_distance, t.size_mult); return a + (p ? p.pnl : 0); }, 0);
  let bal = A.cap, peak = A.cap, maxDd = 0;
  const equity = R.days.map((d) => { const p = dayPnl(d); bal += p; peak = Math.max(peak, bal); maxDd = Math.max(maxDd, (peak - bal) / peak); return { date: d.date, pnl: p, bal }; });
  const total = bal - A.cap, pnlByDate = Object.fromEntries(equity.map((x) => [x.date, x.pnl]));
  fill(el, subnav("SEASONS"),
    h("div", { class: "hero" },
      h("div", { class: "cap" }, ico("wallet"), `Paper · ${rupees(A.cap)} @ ${A.risk}% · since ${S.from}`),
      h("div", { class: "big num " + cls(total) }, signedRupees(total)),
      h("div", { class: "sm num" }, `${rupees(bal)} · `, h("span", { class: cls(total) }, sgn((100 * total) / A.cap, 2) + "%")),
      h("div", { class: "stats" }, stat("hash", "Trades", S.trades || 0), stat("check", "Win", S.trades ? S.win_rate_pct + "%" : "—"),
        stat("down", "Max DD", fmt(100 * maxDd, 1) + "%")),
      h("div", { class: "stats" }, stat("calendar", "Days", S.sessions), stat("target", "Avg R", S.trades ? sgn(S.avg_net_r, 2) : "—", cls(S.avg_net_r)),
        stat("percent", "95% CI", S.net_r_ci95 ? `${sgn(S.net_r_ci95[0], 1)}…${sgn(S.net_r_ci95[1], 1)}` : "—", "small"))),
    tip("After-close replays of each day with the live rules. Fixed account size per trade, every trade taken, Zerodha charges included. Not real money. " + (R.note || "")),
    ...R.days.slice().reverse().map((d) => h("div", { class: "box dayrow", style: "margin-bottom:8px" },
      h("div", { class: "row" }, h("div", {}, h("b", {}, shortDate(d.date)), h("div", { class: "sub num" }, `${d.trades.length} · ${sgn(d.net_r, 2)}R`)),
        h("b", { class: "num " + cls(pnlByDate[d.date] || 0) }, signedRupees(pnlByDate[d.date] || 0))),
      h("div", { class: "bar" }, h("span", { class: "t" }, h("i", { style: `left:${d.net_r >= 0 ? 50 : 50 - 50 * Math.abs(d.net_r) / maxAbs}%;width:${50 * Math.abs(d.net_r) / maxAbs}%;background:var(--${d.net_r >= 0 ? "up" : "dn"})` }))),
      d.trades.map((t) => { const p = paper(t.direction === "LONG", t.entry, t.exit, t.stop_distance, t.size_mult);
        return h("div", { class: "hl sub num", style: "display:flex;gap:6px;align-items:center" }, dirIco(t.direction), `${t.signal_time} ${t.symbol}`,
          h("span", { style: "margin-left:auto", class: cls(t.net_r) }, `${sgn(t.net_r, 2)}R`), p ? h("b", { class: cls(p.pnl) }, signedRupees(p.pnl)) : null); }))));
}

// ---- Navigation (7 Dec 2026): five tabs; Stocks and Seasons keep their own sub-views as chips ----
const TAB_OF = { ARENA: "ARENA", TODAY: "LOG", MONEY: "TREASURY", ACTION: "STOCKS", LONG: "STOCKS", SHORT: "STOCKS", ALL: "STOCKS", RECORD: "SEASONS", BACKTEST: "SEASONS" };
const TAB_INFO = { ARENA: ["arena", "Arena"], LOG: ["calendar", "Log"], STOCKS: ["list", "Stocks"], TREASURY: ["wallet", "Treasury"], SEASONS: ["flask", "Seasons"] };
const SUB = { STOCKS: [["ACTION", "Active"], ["LONG", "Long"], ["SHORT", "Short"], ["ALL", "All"]], SEASONS: [["RECORD", "Record"], ["BACKTEST", "Tests"]] };
function markTabs() { document.querySelectorAll("#tabs .tab").forEach((t) => t.classList.toggle("on", t.dataset.t === TAB_OF[state.filter])); }
function setView(f) {
  state.filter = f; store.set("view", f);
  if (TAB_OF[f] === "STOCKS") store.set("stockView", f);
  if (TAB_OF[f] === "SEASONS") store.set("seasonView", f);
  markTabs(); if (state.data) list();
}
const subnav = (group) => h("nav", { class: "chips", "aria-label": TAB_INFO[group][1] },
  SUB[group].map(([f, t]) => h("button", { class: "chip" + (state.filter === f ? " on" : ""), onclick: () => setView(f) }, t)));

// ---- 3D (Three.js r160, bundled in assets/vendor). One renderer for the whole app: iOS drops WebGL contexts under
// memory pressure, so it is created once, reused by every 3D view, redrawn only when data changes (no animation loop),
// and rebuilt if the context is lost. Without WebGL, or with "reduce motion", the views fall back to flat lists. ----
const G3 = {};
const webgl = () => { try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch { return false; } };
const want3D = () => webgl() && !matchMedia("(prefers-reduced-motion: reduce)").matches;
async function three() { if (!G3.T) G3.T = await import("./vendor/three.module.min.js"); return G3.T; }
function renderer3(T) {
  if (G3.r && !G3.lost) return G3.r;
  const r = new T.WebGLRenderer({ antialias: true, powerPreference: "low-power" });
  r.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap;
  r.toneMapping = T.ACESFilmicToneMapping; r.outputColorSpace = T.SRGBColorSpace;
  r.domElement.addEventListener("webglcontextlost", (e) => { e.preventDefault(); G3.lost = true; });
  r.domElement.addEventListener("webglcontextrestored", () => { G3.lost = false; G3.r = null; if (state.data) list(); });
  G3.r = r; G3.lost = false; return r;
}
const C3 = { sand: 0xEDC9AF, sandDk: 0xD9B393, card: 0xF7E8D8, olive: 0x4B5320, oliveLt: 0x7A8450, yellow: 0xF9A900, gain: 0x3F6B2A, loss: 0xA4442E, ink: 0x2B2F14 };
function kit3(T, scene) {
  const mat = (c, o = {}) => new T.MeshStandardMaterial(Object.assign({ color: c, roughness: .62, metalness: .02 }, o));
  return {
    mat,
    ground() {
      const g = new T.PlaneGeometry(40, 40, 100, 100); g.rotateX(-Math.PI / 2);
      const p = g.attributes.position;
      for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i); p.setY(i, .16 * Math.sin(x * .35) * Math.cos(z * .3) - .04 * (x * x + z * z) / 40); }
      g.computeVertexNormals();
      const m = new T.Mesh(g, mat(C3.sandDk, { roughness: .95 })); m.receiveShadow = true; scene.add(m);
    },
    tube(pts, colorOf, radius = .055) {
      const curve = new T.CatmullRomCurve3(pts, false, "centripetal"), segs = Math.max(24, pts.length * 5);
      const g = new T.TubeGeometry(curve, segs, radius, 12, false), cols = [], col = new T.Color();
      for (let i = 0; i <= segs; i++) { col.set(colorOf(i / segs)); for (let j = 0; j <= 12; j++) cols.push(col.r, col.g, col.b); }
      g.setAttribute("color", new T.Float32BufferAttribute(cols, 3));
      const m = new T.Mesh(g, mat(0xffffff, { vertexColors: true, roughness: .4 })); m.castShadow = true; scene.add(m);
    },
    roundedBox(w, hgt, d, r, color, glow) {
      const s = new T.Shape(), x = -w / 2 + r, y = -d / 2 + r, iw = w - 2 * r, id = d - 2 * r;
      s.moveTo(x, y); s.lineTo(x + iw, y); s.quadraticCurveTo(x + iw + r, y, x + iw + r, y + r); s.lineTo(x + iw + r, y + id);
      s.quadraticCurveTo(x + iw + r, y + id + r, x + iw, y + id + r); s.lineTo(x, y + id + r); s.quadraticCurveTo(x - r, y + id + r, x - r, y + id);
      s.lineTo(x - r, y + r); s.quadraticCurveTo(x - r, y, x, y);
      const g = new T.ExtrudeGeometry(s, { depth: Math.max(.01, hgt - 2 * r * .6), bevelEnabled: true, bevelThickness: r * .6, bevelSize: r * .4, bevelSegments: 5, curveSegments: 8 });
      g.rotateX(-Math.PI / 2); g.translate(0, r * .6, 0);
      const m = new T.Mesh(g, mat(color, glow ? { emissive: color, emissiveIntensity: .35 } : {})); m.castShadow = m.receiveShadow = true; return m;
    },
  };
}
// Draw one 3D scene into `stage`. build(T, scene, kit) returns { width, minHeight, pos, look, yShift, labels: [[text, Vector3, cls]], picks: [mesh] }.
async function stage3D(stage, build) {
  const T = await three();
  if (!stage.isConnected) return;
  const r = renderer3(T);
  if (G3.scene) G3.scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) [].concat(o.material).forEach((m) => m.dispose()); });
  const scene = new T.Scene(); G3.scene = scene;
  scene.background = new T.Color(C3.sand); scene.fog = new T.Fog(C3.sand, 18, 34);
  scene.add(new T.HemisphereLight(0xFFF6E8, 0xC9A27F, 1.25));
  const sun = new T.DirectionalLight(0xFFF1DC, 1.6); sun.position.set(-6, 14, 8); sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024); sun.shadow.radius = 5;
  Object.assign(sun.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12, near: 1, far: 40 }); scene.add(sun);
  const cam = new T.OrthographicCamera(-1, 1, 1, -1, -60, 120);
  const out = build(T, scene, kit3(T, scene));
  const layer = h("div", { class: "arena-labels" });
  const tags = (out.labels || []).map(([t, p, c]) => { const el = h("div", { class: "alabel " + (c || "") }, t); layer.append(el); return [el, p]; });
  stage.prepend(r.domElement); stage.append(layer);
  const draw = () => {
    const w = stage.clientWidth, hh = stage.clientHeight; if (!w || !hh || !stage.isConnected) return;
    r.setSize(w, hh, false); r.domElement.style.width = "100%"; r.domElement.style.height = "100%";
    const half = Math.max(out.width, (out.minHeight || 0) * w / hh) / 2, halfH = half * hh / w, ys = out.yShift || 0;
    Object.assign(cam, { left: -half, right: half, top: halfH + ys, bottom: -halfH + ys });
    cam.position.set(...out.pos); cam.lookAt(new T.Vector3(...out.look)); cam.updateProjectionMatrix();
    r.render(scene, cam);
    for (const [el, p] of tags) { const v = p.clone().project(cam); el.style.left = ((v.x + 1) / 2 * w) + "px"; el.style.top = ((1 - v.y) / 2 * hh) + "px"; }
  };
  draw();
  if (G3.ro) G3.ro.disconnect();
  G3.ro = new ResizeObserver(draw); G3.ro.observe(stage);
  if (out.picks && out.picks.length) {
    const ray = new T.Raycaster(), ptr = new T.Vector2();
    stage.onclick = (ev) => {
      const b = stage.getBoundingClientRect();
      ptr.set(((ev.clientX - b.left) / b.width) * 2 - 1, -((ev.clientY - b.top) / b.height) * 2 + 1);
      ray.setFromCamera(ptr, cam);
      const hit = ray.intersectObjects(out.picks, false)[0];
      if (hit && hit.object.userData.sym) openSheet(hit.object.userData.sym);
    };
  }
}

// ---- Arena: today's board. Stocks as pillars (left = short, right = long, height = conviction), olive rings = the rules
// blocking each one, the yellow pillar + beam = a trade taken today (or a live signal). NIFTY's day as a tube across the back. ----
const CHECKS = Array.from({ length: 19 }, (_, i) => { const m = 600 + 15 * i; return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; });
async function arena() {
  const el = $("list");
  const L = await getJSON("today_log");
  if (state.filter !== "ARENA") return;
  const now = istToday(), log = L && L.entries ? L : null, isToday = !!log && log.date === now;
  const entries = log ? log.entries : [], traded = new Set(isToday ? entries.map((e) => e.symbol) : []);
  const done = new Set(Object.keys((log && log.checks) || {})), fired = new Set(entries.map((e) => e.signal_time));
  const gates = h("div", { class: "gates" }, CHECKS.map((t) => h("span", { class: "gate" + (done.has(t) ? " done" : "") + (fired.has(t) ? " sig" : "") + (t > "13:30" ? " late" : ""), title: t })), "🏁");
  const treasury = h("div", { class: "v num" }, "—"), treasurySub = h("div", { class: "s" }, SRV.code() ? "loading…" : "add the order server in Settings");
  const shield = h("div", { class: "v num" }, "—"), shieldBar = h("i", { style: "width:0%" });
  const D = log ? dayStats(log) : null;
  const battle = h("div", { class: "hudcard", style: "margin-top:8px" },
    h("div", { class: "row" }, h("div", { class: "k" }, `Battle log · ${entries.length} ${entries.length === 1 ? "trade" : "trades"}${log && !isToday ? " · " + shortDate(log.date) : ""}`),
      D && D.taken ? h("b", { class: "num " + cls(D.total) }, signedRupees(D.total)) : null),
    entries.length ? entries.map((e) => { const st = e.status || {}, ss = STATE_SHORT[st.state] || ["info", st.state || "—"];
      return h("button", { class: "row", style: "width:100%;font:inherit;color:inherit;background:none;border:0;border-top:1px solid var(--line);padding:8px 0 4px;margin-top:6px;cursor:pointer;text-align:left",
        onclick: () => (isToday ? openSheet(e.symbol) : null) },
        h("div", {}, h("div", { class: "sym" }, e.symbol, " ", h("span", { class: "pill " + e.direction }, dirIco(e.direction), e.direction)),
          h("div", { class: "sub" }, `${e.signal_time} → ${st.at || ss[1]}`)),
        h("div", { class: "v num " + cls(st.r), style: "font-size:20px" }, st.r != null ? sgn(st.r, 2) + "R" : "—")); })
      : h("div", { class: "sub", style: "margin-top:6px" }, isToday ? "No trades yet · signals 10:05–14:40" : "No trades"));
  const stage = h("div", { class: "arena-stage" });
  fill(el,
    h("div", { class: "hudgrid" },
      h("div", { class: "hudcard" }, h("div", { class: "k" }, "Treasury"), treasury, treasurySub),
      h("div", { class: "hudcard" }, h("div", { class: "k" }, "Loss shield"), shield, h("div", { class: "meter" }, shieldBar))),
    h("div", { class: "hudcard", style: "margin-bottom:8px" }, h("div", { class: "row" }, h("span", { class: "k" }, "Quest · 19 checkpoints"), h("span", { class: "k" }, "10:00 → 15:15")), gates),
    stage, battle,
    tip("Pillars: left = short, right = long, height = conviction; olive rings = rules blocking it; yellow = a trade taken today or a live signal. Tap a pillar for its details."));
  el.dataset.view = "ARENA";
  // Treasury and the loss shield come from the order server (passcode in Settings); filled in after the board is drawn.
  if (SRV.code()) Promise.all([api("/api/money"), api("/api/state")]).then(([M, S]) => {
    if (state.filter !== "ARENA") return;
    const T0 = M.today || {}, start = T0.start ?? M.capital, nowV = T0.now ?? start, cap = S.limits.max_loss_day;
    const left = Math.max(0, cap + Math.min(0, T0.net || 0));
    treasury.textContent = rupees(start); fill(treasurySub, "now ", h("b", { class: cls(T0.net || 0) }, rupees(nowV)), T0.trades ? ` · ${T0.trades} trades` : "");
    shield.textContent = rupees(left) + " left"; shieldBar.style.width = Math.round(100 * left / cap) + "%";
  }).catch(() => { treasurySub.textContent = "order server not reachable"; });
  if (!want3D()) {
    const near = state.data.signals.filter((s) => s.bias !== "NO_TRADE").sort((a, b) => Math.abs(b.composite) - Math.abs(a.composite)).slice(0, 8);
    return fill(stage, h("div", { class: "stage-fallback" }, h("div", { class: "k" }, "Nearest candidates (3D off)"), near.map((s) =>
      h("button", { class: "card " + s.bias, style: "padding:8px 10px", onclick: () => openSheet(s.symbol) },
        h("div", { class: "row" }, h("b", {}, s.symbol), h("span", { class: "sub" }, s.risk.blockers.length ? s.risk.blockers.map((b) => BLOCK_SHORT[b.code] || label(b.code)).join(", ") : "signal"))))));
  }
  const sigs = state.data.signals, N = state.data.macro.nifty;
  try {
    await stage3D(stage, (T, scene, k) => {
      const labels = [], picks = [];
      k.ground();
      if (N.path && N.path.length > 2) {
        const v = N.path.map((p) => p[1]), o = N.open ?? v[0], lo = Math.min(...v), hi = Math.max(...v);
        const pts = v.map((x, i) => new T.Vector3(-4.2 + 8.4 * i / (v.length - 1), 1.7 + 1.4 * (x - o) / ((hi - lo) || 1), -6.2));
        k.tube(pts, (t) => v[Math.min(v.length - 1, Math.round(t * (v.length - 1)))] >= o ? C3.olive : C3.loss);
        labels.push([`NIFTY ${fmt(N.ltp, 0)} · ${sgn(N.chg_pct)}%`, new T.Vector3(-.2, 3.7, -6.2), ""]);
      }
      const live = sigs.filter((s) => s.bias !== "NO_TRADE"), top = new Set(live.slice().sort((a, b) => Math.abs(b.composite) - Math.abs(a.composite)).slice(0, 5).map((s) => s.symbol));
      sigs.forEach((s, i) => {
        const isLive = s.bias !== "NO_TRADE", hot = traded.has(s.symbol) || s.direction !== "NO_TRADE";
        const x = isLive ? Math.max(-1, Math.min(1, s.composite / .7)) * 3.1 : (((i * 37) % 9) - 4) * .42;
        const z = -4.2 + (i % 7) * 1.25, hgt = isLive ? .45 + 2.4 * Math.min(100, s.conviction) / 100 : .22;
        const color = hot ? C3.yellow : !isLive ? C3.card : s.bias === "LONG" ? C3.gain : C3.loss;
        const m = new T.Mesh(new T.CapsuleGeometry(isLive ? .17 : .12, Math.max(.01, hgt - .34), 8, 18), k.mat(color, hot ? { emissive: C3.yellow, emissiveIntensity: .45 } : {}));
        m.position.set(x, hgt / 2 + .05, z); m.castShadow = true; m.userData.sym = s.symbol; scene.add(m); picks.push(m);
        (s.risk.blockers || []).filter((b) => !b.code.startsWith("SESSION_")).forEach((b, j) => {
          const ring = new T.Mesh(new T.TorusGeometry(.27 + j * .075, .014, 8, 40), k.mat(C3.olive, { transparent: true, opacity: .5 }));
          ring.rotation.x = Math.PI / 2; ring.position.set(x, .12 + j * .2, z); scene.add(ring);
        });
        if (hot) {
          const halo = new T.Mesh(new T.TorusGeometry(.42, .03, 10, 56), k.mat(C3.yellow, { emissive: C3.yellow, emissiveIntensity: .8 })); halo.rotation.x = Math.PI / 2; halo.position.set(x, .06, z); scene.add(halo);
          const beam = new T.Mesh(new T.CylinderGeometry(.035, .035, 8, 12, 1, true), new T.MeshBasicMaterial({ color: C3.yellow, transparent: true, opacity: .45 })); beam.position.set(x, hgt + 4.1, z); scene.add(beam);
          labels.push([`${s.symbol} · ${traded.has(s.symbol) ? "traded" : "signal"}`, new T.Vector3(x, hgt + .45, z), "hot"]);
        } else if (top.has(s.symbol)) labels.push([s.symbol, new T.Vector3(x, hgt + .45, z), ""]);
      });
      labels.push(["← short", new T.Vector3(-2.0, -.15, 4.6), "quiet"], ["long →", new T.Vector3(2.9, -.15, 4.6), "quiet"]);
      return { width: 9.6, minHeight: 9, pos: [6, 10, 12], look: [0, .8, -1.2], yShift: .3, labels, picks };
    });
  } catch (e) { fill(stage, h("div", { class: "empty" }, ico("alert"), "3D view unavailable")); }
}

// Treasury tower: one rounded slab per day, height = that day's starting capital; colour = the day's result.
function capitalDays(M, today) {
  const rows = (M.history || []).filter((d) => !M.since || d.d >= M.since).sort((a, b) => (a.d < b.d ? -1 : 1));
  const out = [];
  let start = M.capital;                                   // today's start; earlier days found by stepping back
  for (let i = rows.length - 1; i >= 0; i--) {
    const d = rows[i];
    if (d.d !== today) start -= d.net || 0;
    out.unshift({ d: d.d, start: d.d === today ? M.capital : start, net: d.net || 0, today: d.d === today });
  }
  return out.slice(-10);
}
function towerStage(days) {
  if (!want3D() || days.length < 2) return null;
  const stage = h("div", { class: "arena-stage tower" });
  const lo = Math.min(...days.map((d) => d.start)) * .985, hi = Math.max(...days.map((d) => d.start));
  stage3D(stage, (T, scene, k) => {
    const labels = [], n = days.length, gap = Math.min(.9, 7.2 / n), x0 = -gap * (n - 1) / 2;
    k.ground();
    days.forEach((d, i) => {
      const c = d.today ? C3.yellow : d.net > 0 ? C3.gain : d.net < 0 ? C3.loss : C3.oliveLt;
      const hgt = .3 + 2.4 * (d.start - lo) / ((hi - lo) || 1);
      const b = k.roundedBox(gap * .68, hgt, gap * .68, .07, c, d.today); b.position.set(x0 + i * gap, 0, -1.5); scene.add(b);
      if (i === 0 || d.today) labels.push([rupees(d.start), new T.Vector3(x0 + i * gap, hgt + .4, -1.5), d.today ? "hot" : ""]);
      labels.push([d.d.slice(8), new T.Vector3(x0 + i * gap, -.25, .2), "quiet"]);
    });
    return { width: 8.8, minHeight: 4.5, pos: [4, 5, 10], look: [0, 1.4, -1.5], yShift: -.2, labels };
  }).catch(() => fill(stage, h("div", { class: "empty" }, "3D view unavailable")));
  return stage;
}

function list() {
  markTabs();
  $("list").dataset.view = "";
  if (state.filter === "ARENA") return arena();
  if (state.filter === "TODAY") return today();
  if (state.filter === "MONEY") return money();
  if (state.filter === "RECORD") return record();
  if (state.filter === "BACKTEST") return backtest();
  const f = state.filter, rows = state.data.signals.filter((s) => f === "ALL" || (f === "ACTION" ? s.direction !== "NO_TRADE" : s.direction === f));
  const el = $("list");
  if (!rows.length) return fill(el, subnav("STOCKS"), h("div", { class: "empty" }, ico("zap"), h("div", { class: "big" }, f === "ACTION" ? "No setups now" : "Nothing here")));
  fill(el, subnav("STOCKS"), ...rows.map((s) => {
    const e = s.execution, act = s.direction !== "NO_TRADE";
    const tags = [];
    if (s.contradiction) tags.push(h("span", { class: "tag w" }, label(s.contradiction.type)));
    s.risk.warnings.slice(0, 2).forEach((w) => tags.push(h("span", { class: "tag " + (w.level === "high" ? "r" : "w") }, ico("alert"), " ", label(w.code))));
    s.risk.blockers.slice(0, 3).forEach((b) => tags.push(h("span", { class: "tag" }, ico("ban"), " ", BLOCK_SHORT[b.code] || label(b.code))));
    return h("button", { class: "card " + s.direction, onclick: () => openSheet(s.symbol) },
      h("div", { class: "tcard-top" },
        h("div", {}, h("div", { class: "sym" }, s.symbol),
          h("div", { class: "meta" }, h("span", { class: "pill " + s.direction }, dirIco(s.direction), act ? s.direction : "NO TRADE"), label(s.setup))),
        h("div", {}, h("div", { class: "price-big num" }, "₹" + fmt(s.price.ltp)), h("div", { class: "sub num " + cls(s.price.chg_pct), style: "text-align:right" }, sgn(s.price.chg_pct) + "%"))),
      act ? h("div", { class: "levels" }, lvl("enter", "Entry", fmt(e.entry_trigger)), lvl("shield", "Stop", fmt(e.stop)), lvl("target", "Target", fmt(e.target)),
        lvl("hash", "Qty", qty(s).q)) : null,
      e.option_idea ? h("div", { class: "opt " + s.direction }, ico("layers"), ` ${e.option_idea.action} ${e.option_idea.strike} · ${e.option_idea.expiry}`) : null,
      tags.length ? h("div", { class: "tags" }, tags) : null);
  }));
}

function bar(name, score, weight) {
  const pct = Math.abs(score) * 50, left = score >= 0 ? 50 : 50 - pct;
  return h("div", { class: "bar" }, h("span", { class: "n" }, name), h("span", { class: "t" }, h("i", { style: `left:${left}%;width:${pct}%;background:var(--${score >= 0 ? "up" : "dn"})` })),
    h("span", { class: "x" }, `${sgn(score)} ×${(weight * 100) | 0}%`));
}
const kv = (k, v) => h("div", { class: "kv" }, h("div", { class: "k" }, k), h("div", { class: "v" }, v));

function openSheet(sym) {
  const s = state.data.signals.find((x) => x.symbol === sym); if (!s) return;
  const e = s.execution, r = s.risk, mi = s.microstructure, q = qty(s), act = s.direction !== "NO_TRADE";
  $("sheetTitle").textContent = `${s.symbol} · ${s.direction === "NO_TRADE" ? "No trade" : s.direction}`;
  const b = $("sheetBody"); fill(b);
  b.append(h("div", { class: "hero" },
    h("div", { class: "cap" }, h("span", { class: "pill " + s.direction }, dirIco(s.direction), act ? s.direction : "NO TRADE"), label(s.setup)),
    h("div", { class: "big num" }, "₹" + fmt(s.price.ltp)), h("div", { class: "sm num " + cls(s.price.chg_pct) }, sgn(s.price.chg_pct) + "%"),
    act ? h("div", { class: "levels" }, lvl("enter", "Entry", fmt(e.entry_trigger)), lvl("shield", "Stop", fmt(e.stop)), lvl("target", "Target", fmt(e.target)), lvl("hash", "Qty", q.q)) : null));
  const reasons = [...r.warnings.map((w) => fact("alert", label(w.code), w.level === "high" ? "dn" : "")), ...r.blockers.map((x) => fact("ban", BLOCK_WORDS[x.code] || label(x.code)))];
  if (s.contradiction) reasons.push(fact("info", label(s.contradiction.type), "acc"));
  if (reasons.length) b.append(h("div", { class: "facts" }, reasons),
    tip([...r.warnings.map((w) => w.message), ...r.blockers.map((x) => x.message), s.contradiction ? s.contradiction.note : ""].filter(Boolean).join(" ")));
  const oi = e.option_idea;
  if (oi) b.append(h("div", { class: "box opt-box " + s.direction },
      h("div", { class: "opt-big" }, ico("layers"), ` ${oi.action} ${oi.strike} · ${oi.expiry} (${oi.days_to_expiry}d)`),
      oi.live ? h("div", { class: "sub" }, `${oi.tradingsymbol} · lot ${oi.lot_size} · ≈ ${rupees(oi.lot_cost)}`) : null,
      h("div", { class: "levels" }, lvl("wallet", "Premium", fmt(oi.premium_est)), lvl("shield", "Exit ≤", fmt(oi.premium_stop_est)), lvl("target", "Target", fmt(oi.premium_target_est)),
        lvl("info", oi.live ? "live" : "est.", oi.live ? "Kite" : "model"))));
  b.append(h("h4", {}, "Risk"),
    h("div", { class: "grid" },
      kv("Risk : Reward", e.risk_reward), kv("Stop distance", `₹${fmt(e.stop_distance)} (${fmt(e.stop_distance_pct)}%)`),
      kv("Move stop to entry at", e.breakeven_trigger != null ? `₹${fmt(e.breakeven_trigger)} (+${e.breakeven_after_r}R)` : "—"),
      e.gap_close_target ? kv("Gap close", "₹" + fmt(e.gap_close_target)) : null,
      kv("Capital at risk", act ? "₹" + fmt(q.risk, 0) : "—"),
      kv("VWAP fail-safe", "₹" + fmt(e.invalidation_vwap)), kv("Daily ATR", `₹${fmt(s.price.atr_daily)} (${fmt(s.price.atr_pct)}%)`)),
    tip(`${s.thesis} Invalidation: ${e.invalidation_text}`),
    h("h4", {}, "Scores · " + label(s.regime)),
    bar("Fundamental", s.pillars.fundamental.score, s.pillars.fundamental.weight), bar("Price action", s.pillars.price_action.score, s.pillars.price_action.weight),
    bar("Institutional", s.pillars.institutional.score, s.pillars.institutional.weight), bar("Macro", s.pillars.macro.score, s.pillars.macro.weight),
    h("div", { class: "sub" }, `Composite ${sgn(s.composite)}`),
    h("h4", {}, "Microstructure"),
    h("div", { class: "grid" }, kv("Order-flow imbalance", sgn(mi.ofi)), kv("VPIN (toxicity)", fmt(mi.vpin) + (mi.toxic ? " ⚠" : "")),
      kv("Hawkes branching B/S", `${fmt(mi.hawkes_buy)} / ${fmt(mi.hawkes_sell)}`), kv("VWAP", "₹" + fmt(s.price.vwap)),
      kv("POC", "₹" + fmt(mi.poc)), kv("Value area", `${fmt(mi.val)} – ${fmt(mi.vah)}`),
      kv("F&O quadrant", label(mi.oi_quadrant)), kv("IV skew (put−call)", mi.iv_skew == null ? "n/a" : sgn(mi.iv_skew)),
      kv("ADX / gap", `${fmt(s.price.adx, 0)} / ${sgn(s.price.gap_pct)}%`), kv("Avg turnover", "₹" + fmt(s.price.turnover_cr, 0) + " cr")),
    h("h4", {}, "Exchange limits"),
    h("div", { class: "grid" }, kv("Circuit band", `±${r.circuit.band_pct}%`), kv("To upper / lower", `${fmt(r.circuit.dist_upper_pct, 1)}% / ${fmt(r.circuit.dist_lower_pct, 1)}%`),
      kv("India VIX · σ/day", `${fmt(r.vix, 1)} · ${fmt(r.expected_daily_move_pct)}%`), kv("Size multiplier", "×" + r.size_multiplier),
      ...(r.lpp.applicable ? [kv("LPP band (30s ref, modelled)", `${fmt(r.lpp.lower)} – ${fmt(r.lpp.upper)}`), kv(`${r.lpp.option} entry limit`, `₹${fmt(r.lpp.entry_limit)} · ${r.lpp.headroom_pct}% headroom`)] : [])),
    h("h4", {}, `Catalysts${s.fundamental.engine ? " · " + s.fundamental.engine : ""}`),
    h("div", { class: "box" }, s.fundamental.headlines.length ? s.fundamental.headlines.map((x) =>
      h("div", { class: "hl" }, x.url ? h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, x.title) : x.title,
        h("div", { class: "sub" }, `${x.source} · Tier ${x.tier} ${label(x.event)} · sentiment ${sgn(x.sentiment)}${x.mcap_ratio_pct ? " · order = " + x.mcap_ratio_pct + "% of mcap" : ""}`))) : h("span", { class: "muted" }, "No material headlines in the last 36h.")),
    tip(state.data.meta.disclaimer));
  $("sheet").hidden = false; $("sheet").scrollTop = 0;
  history.pushState({ sheet: sym }, "");
}
function closeSheet() { $("sheet").hidden = true; }

function foot() {
  const m = state.data.meta;
  $("foot").textContent = `Updated ${new Date(m.generated_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST · ${m.mode.toUpperCase()} · ${m.analysed}/${m.universe_size} analysed · ${m.sources.join(" · ")}`;
}

function render() { banners(); macro(); list(); foot(); }

async function load(manual) {
  try {
    const [r, v, sv] = await Promise.all([fetch(`${DATA_URL}?t=${Date.now()}`, { cache: "no-store" }).catch(() => null), srvData("signals"), srvData("server")]);
    const pg = r && r.ok ? await r.json() : null;
    if (!pg && !v) throw new Error("no data");
    const useVps = !!v && (!pg || new Date(v.meta.generated_at) >= new Date(pg.meta.generated_at));
    state.data = useVps ? v : pg; state.src = useVps ? "vps" : "pages"; state.server = sv;
    render();
    const sym = new URLSearchParams(location.search).get("sym");
    if (sym && !state.deepLinked) { state.deepLinked = true; openSheet(sym); }
  } catch (err) {
    if (!state.data) fill($("list"), h("div", { class: "empty" }, "Unable to load data. Check your connection and pull to refresh."));
    else if (manual) banners(true);
  }
}

$("tabs").addEventListener("click", (ev) => {
  const b = ev.target.closest("button"); if (!b) return;
  const t = b.dataset.t;
  setView(t === "STOCKS" ? store.get("stockView", "ACTION") : t === "SEASONS" ? store.get("seasonView", "RECORD") : { ARENA: "ARENA", LOG: "TODAY", TREASURY: "MONEY" }[t]);
  scrollTo(0, 0);
});
$("refreshBtn").onclick = () => load(true);
$("closeSheet").onclick = () => history.back();
window.addEventListener("popstate", closeSheet);
function refreshKiteUI() {
  const m = state.data?.meta || {}, k = (m.health || {}).kite || {};
  const sv = state.server;
  $("kiteBtn").hidden = !m.kite_api_key;
  $("kiteStatus").textContent = sv ? (sv.kite ? "✓ Logged in today · order server ready" : "Not logged in today. Log in before 10:00: it is the same login as the NIFTY app, once a day for both.")
    : !m.kite_api_key ? "Not set up (add KITE_API_KEY / KITE_API_SECRET secrets)."
    : k.connected ? `✓ Connected · ${k.bars_from_kite || 0} prices · ${k.option_chains || 0} chains` : "Not connected · free data";
}
$("kiteBtn").onclick = () => {
  const key = state.data?.meta?.kite_api_key;
  if (key) location.href = `https://kite.zerodha.com/connect/login?v=3&api_key=${encodeURIComponent(key)}`;
};
$("settingsBtn").onclick = () => { refreshNotifUI(); refreshKiteUI(); $("srvUrl").value = SRV.url(); $("srvCode").value = SRV.code(); $("capital").value = state.capital ?? state.data?.meta.capital ?? 100000; $("riskPct").value = state.riskPct ?? state.data?.meta.risk_pct ?? 1; $("settings").showModal(); };
$("settings").addEventListener("close", () => {
  const c = parseFloat($("capital").value), r = parseFloat($("riskPct").value);
  if (c > 0 && r > 0 && r <= 100) { state.capital = c; state.riskPct = r; store.set("capital", c); store.set("riskPct", r); }
  const before = SRV.url() + SRV.code();
  store.set("srvUrl", $("srvUrl").value.trim()); store.set("srvCode", $("srvCode").value.trim());
  if (before !== SRV.url() + SRV.code()) return load();
  if (state.data) list(); // paper-money figures depend on the account size
});
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
setInterval(() => { if (!document.hidden) load(); }, 120000);

// Push notifications (iOS 16.4+: only works when opened from the Home Screen icon)
const isStandalone = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
const urlKey = (b64) => { const p = "=".repeat((4 - (b64.length % 4)) % 4); const raw = atob((b64 + p).replace(/-/g, "+").replace(/_/g, "/")); return Uint8Array.from(raw, (c) => c.charCodeAt(0)); };
function showSub(sub) {
  $("subJson").value = JSON.stringify(sub); $("subBox").hidden = false; $("notifTest").hidden = false;
  $("notifStatus").textContent = "✓ On for this phone";
  $("notifBtn").textContent = "Re-show subscription";
}
async function refreshNotifUI() {
  if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
    $("notifStatus").textContent = isStandalone() ? "This browser does not support web push (iOS 16.4 or newer needed)." : "Open the app from its Home Screen icon to enable notifications.";
    $("notifBtn").hidden = true; return;
  }
  if (Notification.permission === "denied") { $("notifStatus").textContent = "Notifications are blocked for this app. On iPhone: Settings → Notifications → Intraday → Allow."; return; }
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription();
  if (sub) showSub(sub); else $("notifStatus").textContent = "New LONG/SHORT signals, market hours";
}
$("notifBtn").onclick = async () => {
  try {
    if (await Notification.requestPermission() !== "granted") { $("notifStatus").textContent = "Permission not granted."; return; }
    const reg = await navigator.serviceWorker.ready;
    const sub = (await reg.pushManager.getSubscription()) || await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlKey(VAPID_PUBLIC) });
    showSub(sub);
  } catch (err) { $("notifStatus").textContent = "Could not enable notifications: " + err.message; }
};
$("notifTest").onclick = async () => {
  const reg = await navigator.serviceWorker.ready;
  reg.showNotification("Intraday Quant Desk", { body: "Local test: this phone can show notifications.", icon: "icons/icon-192.png", tag: "local-test" });
};
$("copySub").onclick = async () => {
  try { await navigator.clipboard.writeText($("subJson").value); $("copySub").textContent = "Copied ✓"; }
  catch { $("subJson").select(); document.execCommand("copy"); $("copySub").textContent = "Copied ✓"; }
};

// PWA install
let deferred;
window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); deferred = e; $("installBtn").hidden = false; });
$("installBtn").onclick = async () => { if (!deferred) return; deferred.prompt(); await deferred.userChoice; deferred = null; $("installBtn").hidden = true; };
window.addEventListener("appinstalled", () => { $("installBtn").hidden = true; });
const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone;
if (/iphone|ipad|ipod/i.test(navigator.userAgent) && !standalone && !store.get("iosHintSeen", false)) $("iosHint").hidden = false;
$("iosClose").onclick = () => { $("iosHint").hidden = true; store.set("iosHintSeen", true); };
// Updates: the service worker serves the cached app first, so a new release used to appear only on the
// launch after next. Check for a new version on open/resume and reload once the new one takes control.
if ("serviceWorker" in navigator) {
  const hadController = !!navigator.serviceWorker.controller; // false on first install: nothing to refresh
  let reloading = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (!hadController || reloading) return;
    reloading = true;
    location.reload();
  });
  window.addEventListener("load", () => navigator.serviceWorker.register("sw.js").then((reg) => {
    document.addEventListener("visibilitychange", () => { if (!document.hidden) reg.update().catch(() => {}); });
  }).catch(() => {}));
}
document.querySelectorAll("#tabs .tab").forEach((c) => { const t = TAB_INFO[c.dataset.t]; if (t) c.replaceChildren(ico(t[0]), t[1]); });
$("settingsBtn").replaceChildren(ico("sliders")); $("refreshBtn").replaceChildren(ico("refresh")); $("installBtn").replaceChildren(ico("download"));
$("closeSheet").replaceChildren(ico("back"));
markTabs(); // restore last view
load();
