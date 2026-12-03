"""What, if anything, predicts a stock's move from a checkpoint to 15:05? A feature study with an out-of-sample check.

    ARCHIVE_DIR=/var/lib/intraday-history python -m engine.research

For every stock and session, at each checkpoint (10:15, 11:15, 12:15, 13:15 bar closes) it measures simple features
known at that moment, and the forward return to the 15:00 bar's close (= the 15:05 exit), in % of price.
Sessions are split 60/40 by date (TRAIN / TEST), as in every other test here.

Part 1, one feature at a time: rank correlation with the forward return (IC) in TRAIN and TEST, and the forward
return of its top and bottom fifth. A feature can only pay if, traded in the direction TRAIN says, its TEST spread
clears the round-trip cost (~0.126% of price at the server's sizing, engine/charges.py).
Part 2, all features together: a linear model fitted on TRAIN only, applied to TEST; a trade is taken only when the
predicted move exceeds the cost, in the predicted direction. Reported: TEST trades, mean net % a trade, its 95%
session-bootstrap CI, and the same in R at the median stop (net % / stop %).
Read-only: no live setting changes.
"""
import argparse
from collections import defaultdict

import numpy as np

from . import archive, evaluate
from .config import INDEX_SYMBOLS, UNIVERSE
from .signals_lab import _daily_atr, _days, _idx

CHECKS = [(10, 15), (11, 15), (12, 15), (13, 15)]
EXIT = (15, 0)
COST_PCT = 0.126          # Zerodha intraday round trip + 0.01% slippage a side, % of price (engine/charges.py)
FEATURES = ["r_open", "gap", "r_prev", "rel_nifty", "nifty_open", "vwap_dist", "range_pos", "vol_ratio",
            "r_30m", "atr_pct"]
WHY = {"r_open": "% move since the open", "gap": "% gap at the open", "r_prev": "yesterday's % move",
       "rel_nifty": "move since open minus NIFTY's", "nifty_open": "NIFTY's move since its open",
       "vwap_dist": "distance from VWAP in daily ATRs", "range_pos": "where in today's range (0 low, 1 high)",
       "vol_ratio": "volume so far vs its 20-day norm", "r_30m": "% move in the last 30 minutes",
       "atr_pct": "daily ATR in % (volatility)"}


def rows(data, nifty):
    """One dict per stock x session x checkpoint: features, forward % move, stop % (0.7 daily ATR, as live)."""
    out = []
    for sym, (days, atr) in data.items():
        keys = sorted(days)
        vol_hist = {}
        for k, d in enumerate(keys):
            day, nd = days[d], nifty.get(d)
            a, prev = atr.get(d, (np.nan, np.nan))
            if nd is None or not np.isfinite(a) or not np.isfinite(prev) or k < 21:
                continue
            ie, je = _idx(day, EXIT), _idx(nd, EXIT)
            if ie is None or je is None:
                continue
            prev2 = days[keys[k - 1]]["close"].iloc[0] if k else np.nan
            o, c, h, lo, v = (day[x].to_numpy() for x in ("open", "close", "high", "low", "volume"))
            tp = (h + lo + c) / 3
            cumv = np.cumsum(v)
            vwap = np.cumsum(tp * v) / np.where(cumv > 0, cumv, np.nan)
            n_open = nd["open"].iloc[0]
            for hm in CHECKS:
                i, j = _idx(day, hm), _idx(nd, hm)
                if i is None or j is None or i < 6 or i >= ie:
                    continue
                past = [days[keys[m]]["volume"].iloc[:i + 1].sum() for m in range(k - 20, k)]
                base = np.mean(past) if past else np.nan
                px = c[i]
                hi_, lo_ = h[:i + 1].max(), lo[:i + 1].min()
                r = {"date": d.isoformat(), "sym": sym, "check": f"{hm[0]:02d}:{hm[1]:02d}",
                     "r_open": 100 * (px / o[0] - 1), "gap": 100 * (o[0] / prev - 1),
                     "r_prev": 100 * (prev / prev2 - 1) if prev2 else np.nan,
                     "nifty_open": 100 * (nd["close"].iloc[j] / n_open - 1),
                     "vwap_dist": (px - vwap[i]) / a, "range_pos": (px - lo_) / (hi_ - lo_) if hi_ > lo_ else 0.5,
                     "vol_ratio": cumv[i] / base if base and base > 0 else np.nan,
                     "r_30m": 100 * (px / c[i - 6] - 1), "atr_pct": 100 * a / px,
                     "fwd": 100 * (c[ie] / px - 1), "stop_pct": 100 * 0.7 * a / px}
                r["rel_nifty"] = r["r_open"] - r["nifty_open"]
                out.append(r)
    return out


def _rank(x):
    return np.argsort(np.argsort(x)).astype(float)


def ic(x, y):
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 30:
        return np.nan
    return float(np.corrcoef(_rank(x[m]), _rank(y[m]))[0, 1])


def quintiles(x, y):
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    if len(x) < 50:
        return np.nan, np.nan
    lo, hi = np.quantile(x, [0.2, 0.8])
    return float(y[x <= lo].mean()), float(y[x >= hi].mean())


def part1(rs, train):
    print(f"PART 1 — one feature at a time (fwd = % move to 15:05; a trade must clear ~{COST_PCT:.3f}% cost)")
    for chk in sorted({r["check"] for r in rs}):
        sub = [r for r in rs if r["check"] == chk]
        tr = [r for r in sub if r["date"] in train]
        te = [r for r in sub if r["date"] not in train]
        print(f" checkpoint {chk}: TRAIN n={len(tr)} TEST n={len(te)}")
        for f in FEATURES:
            xs = lambda S: np.array([r[f] for r in S], float)
            ys = lambda S: np.array([r["fwd"] for r in S], float)
            ic_tr, ic_te = ic(xs(tr), ys(tr)), ic(xs(te), ys(te))
            q1, q5 = quintiles(xs(te), ys(te))
            sign = 1 if (ic_tr or 0) >= 0 else -1                     # direction chosen on TRAIN only
            edge = sign * (q5 - q1) / 2 - COST_PCT if np.isfinite(q1) else np.nan
            flag = "PAYS" if np.isfinite(edge) and edge > 0 and np.sign(ic_te) == sign else ""
            print(f"   {f:10s} IC train {ic_tr:+.3f} test {ic_te:+.3f} | TEST bottom 5th {q1:+.3f}% top 5th {q5:+.3f}%"
                  f" | net a trade {edge:+.3f}% {flag}   ({WHY[f]})")


def part2(rs, train):
    print("PART 2 — all features, linear model fitted on TRAIN, traded on TEST when |prediction| > cost")
    by_chk = defaultdict(list)
    for r in rs:
        by_chk[r["check"]].append(r)
    for chk, sub in sorted(by_chk.items()):
        X = np.array([[r[f] for f in FEATURES] for r in sub], float)
        y = np.array([r["fwd"] for r in sub], float)
        ok = np.isfinite(X).all(1) & np.isfinite(y)
        tr = ok & np.array([r["date"] in train for r in sub])
        te = ok & ~np.array([r["date"] in train for r in sub])
        if tr.sum() < 200 or te.sum() < 100:
            print(f"  {chk}: not enough data"); continue
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        Z = (X - mu) / sd
        A = np.c_[np.ones(len(Z)), Z]
        lam = 10.0 * np.eye(A.shape[1]); lam[0, 0] = 0               # ridge, intercept free
        w = np.linalg.solve(A[tr].T @ A[tr] + lam, A[tr].T @ y[tr])
        pred = A @ w
        take = te & (np.abs(pred) > COST_PCT)
        net = np.sign(pred[take]) * y[take] - COST_PCT
        stop = np.array([r["stop_pct"] for r in sub])[take]
        trades = [{"date": sub[i]["date"], "net_r": float(n / s)} for i, n, s in zip(np.where(take)[0], net, stop)]
        ci = evaluate.bootstrap_ci(trades) or [np.nan, np.nan]
        ic_te = ic(pred[te], y[te])
        top = sorted(zip(FEATURES, w[1:]), key=lambda t: -abs(t[1]))[:3]
        print(f"  {chk}: TEST IC of the prediction {ic_te:+.3f} | trades {take.sum()} of {te.sum()} | "
              f"net {net.mean() if len(net) else np.nan:+.3f}% a trade = {np.mean([t['net_r'] for t in trades]) if trades else np.nan:+.3f}R "
              f"ci(R)=[{ci[0]:+.3f},{ci[1]:+.3f}] | biggest weights: " + ", ".join(f"{f} {v:+.3f}" for f, v in top))


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    nifty = _days(archive.load_bars(INDEX_SYMBOLS["NIFTY"]))
    data = {}
    for u in UNIVERSE:
        df = archive.load_bars(u[0] + ".NS")
        if df is not None:
            days = _days(df)
            data[u[0]] = (days, _daily_atr(days))
    sessions = sorted(nifty)
    train = {d.isoformat() for d in sessions[:int(len(sessions) * evaluate.TRAIN_FRACTION)]}
    rs = rows(data, nifty)
    print(f"RESEARCH · {sessions[0]}..{sessions[-1]} · {len(sessions)} sessions · {len(data)} stocks · {len(rs)} observations"
          f" · TRAIN to {max(train)}")
    part1(rs, train)
    part2(rs, train)


if __name__ == "__main__":
    main()
