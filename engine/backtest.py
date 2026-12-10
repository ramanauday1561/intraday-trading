"""Causal multi-day replay over all 5-minute history Yahoo provides (~60 sessions).

python -m engine.backtest [--date YYYY-MM-DD] [--no-news-fetch]

At each 15-min checkpoint (10:00-14:30 IST) the engine sees only bars up to that moment and only
headlines published BEFORE that moment (Google News RSS items carry their own pubDate). Entry is the
next bar's open; stop/target are walked bar by bar (stop wins ties); open trades exit at 15:15 (exits.EXIT_HHMM).
Each stock takes at most one trade per day. Two variants run on identical data: WITH news and
WITHOUT news, so the contribution of the fundamental pillar is measurable."""
import argparse
import json
import math
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from . import demo as demomod
from . import news as newsmod
from . import evaluate, exits
from .config import ENTRY_FIRST_BAR, ENTRY_LAST_BAR, COST_CAPITAL, COST_RISK_PCT, INDEX_SYMBOLS, IST, LEVERAGE, UNIVERSE
from . import charges
from .config import EXIT_TARGET_MODE, DAY_MAX_OPEN_SAME

# How trades are filled and walked (2026-12-04, docs/IMPROVEMENT_LOG.md; backtest experiments only).
#   "5m"          = as always: entry at the next 5-minute bar's open, stop/target/breakeven checked on 5-minute bars
#   "1m"          = same entry moment, but walked on 1-minute bars (archive 1m/, engine.download_kite --interval minute)
#   "1m_pullback" = a LIMIT entry PULLBACK_R stop-distances better than the signal price, valid PULLBACK_MIN minutes
#                   from the next bar; no fill, no trade. Walked on 1-minute bars from the fill.
FILL_MODE = __import__("os").environ.get("FILL_MODE", "5m")
PULLBACK_R, PULLBACK_MIN = 0.2, 30
_MIN1 = {}


def _min1_day(sym, date):
    """One session's 1-minute bars for a stock (None when the 1-minute archive has none)."""
    if sym not in _MIN1:
        from . import archive
        df = archive.load_bars(sym + ".NS", "1m")
        _MIN1[sym] = {} if df is None else {d: g for d, g in df.groupby(df.index.date)}
    return _MIN1[sym].get(date)


def pullback_fill(long_, ref, sd, bars, r=PULLBACK_R, minutes=PULLBACK_MIN):
    """(index of the fill bar, fill price) for a LIMIT at ref -/+ r*sd valid `minutes` from bars[0], or None."""
    limit = ref - r * sd if long_ else ref + r * sd
    t_end = bars.index[0] + pd.Timedelta(minutes=minutes)
    for k, (ts, b) in enumerate(bars.iterrows()):
        if ts >= t_end:
            return None
        if (b["low"] <= limit) if long_ else (b["high"] >= limit):
            return k, (min(limit, b["open"]) if long_ else max(limit, b["open"]))   # gap through: the open is better
    return None


def bars_for_fill(sig, later5, sym, date, cut_ts):
    """The bars simulate() walks, by FILL_MODE: 5-minute (as always), or 1-minute from the same moment."""
    if FILL_MODE == "5m":
        return later5
    day = _min1_day(sym, date)
    if day is None:
        return None
    later = day[day.index >= cut_ts + pd.Timedelta(minutes=5)]                  # the next 5-minute bar's start
    if FILL_MODE == "1m" or not len(later):
        return later
    long_ = sig["direction"] == "LONG"
    got = pullback_fill(long_, sig["execution"]["entry_trigger"], sig["execution"]["stop_distance"], later)
    if got is None:
        return None
    k, px = got
    bars = later.iloc[k:].copy()
    bars.iloc[0, bars.columns.get_loc("open")] = px                              # exits.walk fills at the first open
    return bars
from .pipeline import _index_corr, to_json
from .scoring import analyse_stock

NEUTRAL_NEWS = {"score": 0.0, "items": [], "event": None, "tier1_earnings": False, "positive_catalyst": 0.0,
                "sue_proxy": 0.0, "divergence": 0.0, "engine": "none"}
RISK_LEVELS = (1.0, 5.0, 50.0)


def _frames(demo, hourly=False):
    syms = [u[0] for u in UNIVERSE]
    idx_syms = sorted(set(INDEX_SYMBOLS.values()) | {u[3] for u in UNIVERSE})
    out = {}
    if demo:
        now = datetime(2026, 10, 23, 12, 0, tzinfo=IST)
        for s in syms + idx_syms:
            m = demomod.make_symbol(s, now, "breakout" if s in idx_syms else None)
            out[s] = (pd.concat([m["hist"], m["today"]]), m["daily"])
        return out
    from .market import fetch_many
    from . import archive
    rng, itv = ("730d", "1h") if hourly else ("60d", "5m")
    i5 = fetch_many([s + ".NS" for s in syms] + idx_syms, rng, itv)
    d1 = fetch_many([s + ".NS" for s in syms] + idx_syms, "5y", "1d")
    for key, ysym in [(s, s + ".NS") for s in syms] + [(s, s) for s in idx_syms]:
        bars = i5.get(ysym)
        if not hourly:  # 5-minute: union with the repo's growing archive
            bars = archive.merge_bars(archive.load_bars(ysym), bars)
        daily = d1.get(ysym)
        if daily is None and not hourly and bars is not None:  # Yahoo daily failed: rebuild it from the archive
            from .market import daily_from_intraday
            daily = daily_from_intraday(bars)
        out[key] = (bars, daily)
    return out


def _fetch_news(start, end, window_days=7, workers=4):
    """Weekly windows per symbol -> list of items (each with its own publication timestamp)."""
    windows, d = [], start
    while d <= end:
        windows.append((d, min(d + timedelta(days=window_days), end + timedelta(days=1)))); d += timedelta(days=window_days)
    jobs = [(sym, name, a, b) for sym, name, *_ in UNIVERSE for a, b in windows]
    def one(j):
        sym, name, a, b = j
        return sym, newsmod.fetch_symbol_news_range(name, sym, a, b)
    items = defaultdict(list)
    with ThreadPoolExecutor(workers) as ex:
        for sym, got in ex.map(one, jobs):
            items[sym] += got
    return {k: list({i["title"]: i for i in v}.values()) for k, v in items.items()}


def cost_per_share(entry, exit_px, sd, long_, size_mult=1.0, capital=COST_CAPITAL, risk_pct=COST_RISK_PCT):
    """Zerodha intraday charges + slippage per share, for the quantity this account would trade (engine/charges.py)."""
    q = charges.sized_qty(entry, sd, capital, risk_pct, size_mult, LEVERAGE)
    q = q or 1
    return charges.intraday(entry, exit_px, q, long_) / q


def simulate(sig, bars_after, exit_hhmm=exits.EXIT_HHMM):
    """Walk bars after the signal with the engine's exit policy. Entry = next bar open. Returns trade dict or None."""
    if bars_after is None or len(bars_after) < 2:
        return None
    long_ = sig["direction"] == "LONG"
    ex = sig["execution"]
    sd, rr = ex["stop_distance"], (None if EXIT_TARGET_MODE == "none" else ex["rr"])
    state, entry, exit_px, exit_ts, _ = exits.walk(long_, bars_after, sd, rr, ex.get("breakeven_after_r"), exit_hhmm)
    reason = {"CLOSED_1515": "EOD", "OPEN": "EOD", "STOPPED": "STOP"}.get(state, state)  # TARGET / BREAKEVEN
    stop = entry - sd if long_ else entry + sd
    target = None if rr is None else (entry + rr * sd if long_ else entry - rr * sd)
    per_share = (exit_px - entry) if long_ else (entry - exit_px)
    qty = sig["execution"]["qty"]
    cost_ps = cost_per_share(entry, exit_px, sd, long_, sig["risk"]["size_multiplier"])
    return {"cost_r": round(cost_ps / sd, 3), "net_r": round((per_share - cost_ps) / sd, 3), "symbol": sig["symbol"], "direction": sig["direction"], "setup": sig["setup"], "conviction": sig["conviction"],
            "composite": sig.get("composite", 0.0), "exit_time": exit_ts.strftime("%H:%M"),
            "regime": sig["regime"], "entry": round(entry, 2), "stop": round(stop, 2), "target": None if target is None else round(target, 2),
            "exit": round(exit_px, 2), "reason": reason, "qty": qty, "stop_distance": sd, "size_mult": sig["risk"]["size_multiplier"],
            "r_multiple": round(per_share / sd, 3), "per_share": per_share,
            "gross_pnl": round(per_share * qty, 0), "costs": round(charges.intraday(entry, exit_px, qty, long_), 0),
            "net_pnl": round(per_share * qty - charges.intraday(entry, exit_px, qty, long_), 0)}


def simulate_policy(long_, bars_after, sd, rr, breakeven, exit_hhmm=exits.EXIT_HHMM):
    """Gross R of one exit policy (see exits.walk); breakeven after +1R when `breakeven` is true."""
    _, entry, exit_px, _, _ = exits.walk(long_, bars_after, sd, rr, 1.0 if breakeven else None, exit_hhmm)
    return (1 if long_ else -1) * (exit_px - entry) / sd, entry


def exit_variants(sig, bars_after):
    """Net R of every pre-declared exit policy for this signal (see evaluate.EXIT_POLICIES)."""
    if bars_after is None or len(bars_after) < 2:
        return {}
    ex = sig["execution"]
    long_, sd0 = sig["direction"] == "LONG", ex.get("stop_distance_base", ex["stop_distance"])
    out = {}
    for pid, mult, rr, be in evaluate.EXIT_POLICIES:
        sd = sd0 * mult
        gross, entry = simulate_policy(long_, bars_after, sd, rr, be)
        out[pid] = round(gross - cost_per_share(entry, entry, sd, long_, sig["risk"]["size_multiplier"]) / sd, 4)
    return out


def _pnl_at(t, risk_pct, capital):
    """Re-size a trade for another risk % (same leverage cap)."""
    q = min(int(capital * risk_pct / 100 * t["size_mult"] / t["stop_distance"]), int(capital * LEVERAGE / t["entry"]))
    return t["per_share"] * q - charges.intraday(t["entry"], t["exit"], q, t["direction"] == "LONG")


def _stats(trades, capital, days):
    if not trades:
        return {"trades": 0}
    r = np.array([t["r_multiple"] for t in trades])
    win, loss = r[r > 0], r[r <= 0]
    daily = defaultdict(lambda: {"trades": 0, "r": 0.0, **{f"pnl_{int(x)}": 0.0 for x in RISK_LEVELS}})
    for t in trades:
        d = daily[t["date"]]
        d["trades"] += 1; d["r"] += t["r_multiple"]
        for x in RISK_LEVELS:
            d[f"pnl_{int(x)}"] += _pnl_at(t, x, capital)
    cum = np.cumsum([daily[k]["r"] for k in sorted(daily)])
    mdd_r = float((np.maximum.accumulate(cum) - cum).max()) if len(cum) else 0.0
    day_r = np.array([daily[k]["r"] for k in sorted(daily)])
    out = {"trades": len(trades), "trading_days_with_trades": len(daily), "days_tested": days,
           "win_rate_pct": round(100 * len(win) / len(r), 1), "avg_r": round(float(r.mean()), 3), "total_r": round(float(r.sum()), 1),
           "profit_factor": round(float(win.sum() / -loss.sum()), 2) if loss.sum() < 0 else None,
           "max_drawdown_r": round(mdd_r, 1), "daily_r_sharpe": round(float(day_r.mean() / day_r.std() * math.sqrt(252)), 2) if len(day_r) > 2 and day_r.std() > 0 else None,
           "avg_net_r": round(float(np.mean([t["net_r"] for t in trades])), 3), "total_net_r": round(float(sum(t["net_r"] for t in trades)), 1),
           "avg_cost_r": round(float(np.mean([t["cost_r"] for t in trades])), 3),
           "avg_r_se": round(float(r.std(ddof=1) / math.sqrt(len(r))), 3) if len(r) > 1 else None}
    for x in RISK_LEVELS:
        pn = [daily[k][f"pnl_{int(x)}"] for k in sorted(daily)]
        eq = np.cumsum(pn)
        out[f"net_pnl_risk{int(x)}"] = round(float(eq[-1]), 0)
        out[f"return_pct_risk{int(x)}"] = round(100 * float(eq[-1]) / capital, 1)
        out[f"worst_day_pct_risk{int(x)}"] = round(100 * float(min(pn)) / capital, 1)
    by = lambda key: {k: {"trades": len(v), "avg_r": round(float(np.mean([t["r_multiple"] for t in v])), 3),
                          "win_rate_pct": round(100 * sum(t["r_multiple"] > 0 for t in v) / len(v), 1)}
                      for k, v in _group(trades, key).items()}
    out["by_direction"], out["by_setup"], out["by_regime"] = by("direction"), by("setup"), by("regime")
    out["by_news"] = by("news_bucket")
    out["daily"] = [{"date": k, **{kk: round(vv, 2) for kk, vv in daily[k].items()}} for k in sorted(daily)]
    return out


def _group(trades, key):
    g = defaultdict(list)
    for t in trades:
        g[t[key]].append(t)
    return g


def run(asof=None, capital=100000.0, demo=False, only_date=None, fetch_news=True, hourly=False, after=None, diag=False, keep_candidates=False):
    asof = asof or ((10, 15) if hourly else ENTRY_FIRST_BAR)
    bar_min, step, last_label = (60, 60, 13 * 60 + 15) if hourly else (5, 15, ENTRY_LAST_BAR[0] * 60 + ENTRY_LAST_BAR[1])
    frames = _frames(demo, hourly)
    n5, nd_all = frames["^NSEI"]
    if n5 is None or nd_all is None:
        from . import market
        print("data fetch errors:", {k: len(v) for k, v in market.ERRORS.items()})
        raise SystemExit("No Nifty data (Yahoo unreachable).")
    if diag:
        from . import market
        for key in ("^NSEI", "RELIANCE"):
            df = frames[key][0]
            if df is None:
                print("diag", key, "no 5m data"); continue
            cnt = df.groupby(df.index.date).size()
            print(f"diag {key}: {cnt.index[0]}..{cnt.index[-1]} sessions={len(cnt)} full(>=60 bars)={int((cnt >= 60).sum())}")
            print("diag bars/day first 8:", dict(list(cnt.items())[:8]))
            print("diag days with <60 bars:", {str(d): int(n) for d, n in cnt.items() if n < 60})
        print("diag fetch errors:", {k: len(v) for k, v in market.ERRORS.items()})
        raise SystemExit(0)
    by_day = lambda df: {d: g for d, g in df.groupby(df.index.date)} if df is not None else {}
    stocks5 = {s: by_day(frames[s][0]) for s, *_ in UNIVERSE if frames[s][0] is not None and frames[s][1] is not None}
    idx5 = {k: by_day(v[0]) for k, v in frames.items() if k not in stocks5}
    all_days = sorted(d for d, g in idx5["^NSEI"].items() if len(g) >= (6 if hourly else 60))  # full sessions only
    days = [d for d in all_days[1:]]  # need >=1 prior session for history
    if after:  # forward test: only sessions strictly after the pre-registration date
        days = [d for d in days if d > after]
        if not days:
            return {"mode": "demo" if demo else "live", "resolution": "1h" if hourly else "5m", "period": None, "forward_after": after.isoformat(),
                    "hypothesis": evaluate.hypothesis_report([], False), "with_news": {"trades": 0}, "without_news": {"trades": 0},
                    "caveats": ["No sessions after the pre-registration date are available yet; the daily archive job will supply them."]}
    if only_date:
        days = [d for d in days if d == only_date]
        if not days:
            raise SystemExit(f"{only_date} not available in Yahoo 5-minute history.")
    news_items = {}
    if fetch_news and not demo:
        from . import archive
        news_items = _fetch_news(days[0] - timedelta(days=2), days[-1], 10 if hourly else 7)
        for sym in list(news_items) + [u[0] for u in UNIVERSE]:  # add headlines archived live
            merged = {i["title"]: i for i in news_items.get(sym, []) + archive.load_news(sym)}
            news_items[sym] = list(merged.values())
        print("news headlines available:", sum(len(v) for v in news_items.values()))
    vd = frames["^INDIAVIX"][1]
    trades = {"with_news": [], "without_news": []}
    blockers = defaultdict(int)
    bias_counts = defaultdict(int)  # neutral = composite below threshold; blocked = had a direction but a filter vetoed it
    closest = {}
    breadth = defaultdict(lambda: defaultdict(int))  # (date, checkpoint) -> how many stocks lean LONG / SHORT
    news_used = 0
    for date in days:
        prior_days = [d for d in all_days if d < date][-5:]
        nt = idx5["^NSEI"][date]
        nd = frames["^NSEI"][1]; nd = nd[[d < date for d in nd.index.date]]
        if len(nd) < 20:
            continue
        sdaily = {s: frames[s][1][[d < date for d in frames[s][1].index.date]] for s in stocks5}
        corr = _index_corr({s: v for s, v in sdaily.items() if len(v) >= 20}, nd)
        vix_prev = float(vd["close"][[d < date for d in vd.index.date]].iloc[-1]) if vd is not None and len(vd[[d < date for d in vd.index.date]]) else 14.0
        vix_day = idx5["^INDIAVIX"].get(date)
        base = datetime(date.year, date.month, date.day, tzinfo=IST)
        for t_ in range(asof[0] * 60 + asof[1], last_label + 1, step):
            cut = pd.Timestamp(base + timedelta(minutes=t_))
            ntc = nt[nt.index <= cut]
            if len(ntc) < (2 if hourly else 3):
                continue
            vix = float(vix_day[vix_day.index <= cut]["close"].iloc[-1]) if vix_day is not None and len(vix_day[vix_day.index <= cut]) else vix_prev
            nifty_chg = 100 * (float(ntc["close"].iloc[-1]) / float(nd["close"].iloc[-1]) - 1)
            for sym, name, sector, sidx, mcap in UNIVERSE:
                if sym not in stocks5 or date not in stocks5[sym] or len(sdaily[sym]) < 20:
                    continue
                seen_all = stocks5[sym][date]
                seen, later = seen_all[seen_all.index <= cut], seen_all[seen_all.index > cut]
                if len(seen) < (2 if hourly else 3) or not len(prior_days):
                    continue
                hist = pd.concat([stocks5[sym][d] for d in prior_days if d in stocks5[sym]])
                if len(hist) < (20 if hourly else 30):
                    continue
                sec_chg = nifty_chg
                s_day = idx5.get(sidx, {}).get(date)
                sd_ = frames[sidx][1] if sidx in frames else None
                if s_day is not None and sd_ is not None:
                    s_seen = s_day[s_day.index <= cut]; sd_prior = sd_[[d < date for d in sd_.index.date]]
                    if len(s_seen) and len(sd_prior):
                        sec_chg = 100 * (float(s_seen["close"].iloc[-1]) / float(sd_prior["close"].iloc[-1]) - 1)
                nw = newsmod.analyse_symbol(sym, name, mcap, news_items.get(sym, []), now=(cut + timedelta(minutes=bar_min)).tz_convert("UTC").to_pydatetime()) \
                    if news_items.get(sym) else NEUTRAL_NEWS
                for variant, nws in ((("with_news", nw), ("without_news", NEUTRAL_NEWS)) if news_items else (("with_news", nw),)):
                    ctx = {"symbol": sym, "name": name, "sector": sector, "today": seen, "hist": hist, "daily": sdaily[sym],
                           "prev_close": float(sdaily[sym]["close"].iloc[-1]), "now": cut.to_pydatetime(), "phase": "ACTIVE", "vix": vix,
                           "vix_chg": 100 * (vix / vix_prev - 1), "index_corr": corr, "index_gex": None,
                           "nifty": float(ntc["close"].iloc[-1]), "nifty_open": float(nt["open"].iloc[0]), "nifty_chg": nifty_chg,
                           "sector_chg": sec_chg, "news": nws, "options": None, "fut_oi_chg_pct": None, "capital": capital, "risk_pct": 50.0,
                           "hourly": hourly}
                    sig = analyse_stock(ctx)
                    if variant == "with_news":
                        breadth[(date.isoformat(), cut.strftime("%H:%M"))][sig["bias"]] += 1
                        for bk in sig["risk"]["blockers"]:
                            blockers[bk["code"]] += 1
                        bias_counts["neutral" if sig["bias"] == "NO_TRADE" else "blocked" if sig["direction"] == "NO_TRADE" else "signal"] += 1
                        key = (date.isoformat(), sym)
                        if key not in closest or abs(sig["composite"]) > abs(closest[key]["composite"]):
                            closest[key] = {"date": date.isoformat(), "time": cut.strftime("%H:%M"), "symbol": sym, "bias": sig["bias"],
                                            "direction": sig["direction"], "composite": sig["composite"], "conviction": sig["conviction"],
                                            "blockers": [b["code"] for b in sig["risk"]["blockers"]]}
                    if sig["direction"] == "NO_TRADE":
                        continue
                    tr = simulate(sig, bars_for_fill(sig, later, sym, date, cut))
                    if tr:
                        tr["exits"] = exit_variants(sig, later)
                        tr.update({"date": date.isoformat(), "signal_time": cut.strftime("%H:%M"), "news_score": nws["score"],
                                   "news_bucket": "news_aligned" if (abs(nws["score"]) > 0.2 and (nws["score"] > 0) == (tr["direction"] == "LONG"))
                                   else "news_opposed" if abs(nws["score"]) > 0.2 else "no_news",
                                   "contradiction": (sig["contradiction"] or {}).get("type")})
                        trades[variant].append(tr)
        print(date, {k: len(v) for k, v in trades.items()}, flush=True)
    if not news_items:  # no headlines at all: both variants are the same run, computed once
        trades["without_news"] = list(trades["with_news"])
    for v in trades.values():  # breadth at the signal's checkpoint: (stocks leaning long - short) / (long + short)
        for t in v:
            c = breadth.get((t["date"], t["signal_time"]), {})
            n = c.get("LONG", 0) + c.get("SHORT", 0)
            t["breadth"] = round((c.get("LONG", 0) - c.get("SHORT", 0)) / n, 3) if n else 0.0
    cands = trades
    trades = {k: evaluate.apply_filters(v, day_rules=True) for k, v in cands.items()}  # first signal per stock per day + day rules
    news_used = sum(abs(t["news_score"]) > 0.2 for t in trades["with_news"])
    res = {"mode": "demo" if demo else "live", "period": {"from": days[0].isoformat(), "to": days[-1].isoformat(), "sessions": len(days)},
           "resolution": "1h" if hourly else "5m",
           "scan": (f"hourly bar closes {asof[0]:02d}:{asof[1]:02d}+{asof[0]+1:02d}:{asof[1]:02d} to {(last_label//60)+1:02d}:{last_label%60:02d} IST" if hourly
                    else f"every 15 min {asof[0]:02d}:{asof[1]:02d}-14:30 IST") + ", first signal per stock per day, day rules (direction lock, -2R daily loss limit"
           + (f", at most {DAY_MAX_OPEN_SAME} open trade(s) per direction)" if DAY_MAX_OPEN_SAME else ")"),
           "capital": capital, "risk_levels_pct": list(RISK_LEVELS), "news_headlines": sum(len(v) for v in news_items.values()),
           "trades_using_news": news_used, "blocker_counts": dict(blockers),
           "bias_counts": dict(bias_counts),
           "closest_calls": sorted(closest.values(), key=lambda x: -abs(x["composite"]))[:15]}
    for k in trades:
        res[k] = _stats(trades[k], capital, len(days))
    for k in cands:
        res[k]["walk_forward"] = evaluate.walk_forward(cands[k], days)
        res[k]["exit_policies"] = evaluate.walk_forward_exits(trades[k], days)
        res[k]["candidates"] = len(cands[k])
    res["hypothesis"] = evaluate.hypothesis_report(trades["with_news"], after is None)
    res["forward_after"] = after.isoformat() if after else None
    if keep_candidates:  # for engine.experiment: raw candidates (before selection) and the session list
        res["_cands"], res["_days"] = cands["with_news"], days
        res["_breadth"] = {f"{d} {t}": dict(c) for (d, t), c in breadth.items()}
    res["trades"] = [{kk: vv for kk, vv in t.items() if kk not in ("per_share", "exits")} for t in sorted(trades["with_news"], key=lambda t: (t["date"], t["signal_time"]))][-400:]
    for t in res["trades"]:
        t.pop("exits", None)
    res["caveats"] = [
        "Headlines come from Google News RSS filtered by each item's own publication time; its historical archive can be incomplete, so news coverage on old days is thinner than live.",
        "Sentiment uses a finance lexicon (not FinBERT) unless USE_FINBERT=1. Earnings surprise is a headline beat/miss proxy.",
        "NSE derivatives (GEX, OI, IV skew) and pre-open depth are not replayable; those inputs are omitted.",
        "5-minute run: Yahoo serves ~60 sessions plus whatever the daily archive job has saved since. Hourly run: ~2 years but coarse bars (stop/target ordering inside an hour is unknowable; stops win ties), weaker order-flow signals, and thin old headlines. Treat avg R +/- its standard error, not the P&L, as the evidence.",
        "Entry = next 5-min bar open; stop wins ties inside a bar; exit by 15:15; Zerodha intraday charges (brokerage, STT, exchange, SEBI, GST, stamp) + 0.01%% slippage a side at Rs %.0f / %.0f%% risk sizing; max one trade per stock per day." % (COST_CAPITAL, COST_RISK_PCT),
        "avg R is BEFORE costs; avg net R and all P&L figures include them. Walk-forward: filters are chosen on the first 60% of sessions and judged once on the last 40%; every config tried is listed (multiple-testing disclosure). EDGE_SUPPORTED requires the 95% session-bootstrap CI of net R to exclude zero.",
        "P&L is shown at 1%%, 5%% (app default) and 50%% risk per trade; all are capped at %dx notional, and 50%% is for comparison only." % LEVERAGE]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--time", default=None)
    ap.add_argument("--hourly", action="store_true", help="1-hour bars, ~2 years of history")
    ap.add_argument("--capital", type=float, default=100000)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--no-news-fetch", action="store_true")
    ap.add_argument("--diag", action="store_true", help="print data-span diagnostics and exit")
    ap.add_argument("--after", help="forward test: only sessions after this date (YYYY-MM-DD)")
    ap.add_argument("--offline", action="store_true", help="archive bars only (ARCHIVE_DIR), no Yahoo, no news")
    ap.add_argument("--out", default="data/backtest.json")
    a = ap.parse_args()
    if a.offline:
        from . import market
        market.fetch_many = lambda *x, **k: {}
        a.no_news_fetch = True
    asof = tuple(map(int, a.time.split(":"))) if a.time else None
    only = datetime.strptime(a.date, "%Y-%m-%d").date() if a.date else None
    after = datetime.strptime(a.after, "%Y-%m-%d").date() if a.after else None
    res = run(asof, a.capital, a.demo, only, not a.no_news_fetch, a.hourly, after, a.diag)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        f.write(to_json(res))
    print("hypothesis H1:", res["hypothesis"])
    if only and "bias_counts" in res:
        print("REPLAY checks:", res["bias_counts"], "blockers:", res["blocker_counts"])
        for c in res["closest_calls"]:
            print("REPLAY", c["time"], c["symbol"], "bias", c["bias"], "final", c["direction"], "composite", c["composite"], "blockers", c["blockers"])
        for t in res["trades"]:
            print("REPLAY TRADE", t["signal_time"], t["symbol"], t["direction"], t["entry"], "->", t["exit"], t["reason"], "R", t["r_multiple"])
    for k in ("with_news", "without_news"):
        s = res[k]
        if not s.get("trades"):
            continue
        print(k, {x: s.get(x) for x in ("trades", "win_rate_pct", "avg_r", "avg_net_r", "avg_cost_r", "profit_factor", "net_pnl_risk1", "return_pct_risk1", "return_pct_risk5")})
        ep = s.get("exit_policies")
        if ep:
            print("  exit policy chosen on train:", ep["selected"], "| current:", ep["current"])
        wf = s.get("walk_forward")
        if wf and wf["selected"]:
            print("  walk-forward selected:", wf["selected"]["config"], "train", wf["selected"]["train"], "TEST", wf["selected"]["test"], wf["selected"]["test_ci95"], wf["selected"]["verdict"])
            print("  baseline test:", wf["baseline_test"], wf["baseline_test_ci95"])


if __name__ == "__main__":
    main()
