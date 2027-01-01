"""Research only, not used live: six pre-registered rules that hold for days to months, on daily candles.

Rules, costs and the pass mark are in docs/IMPROVEMENT_LOG.md (2027-01-01). A signal uses closes up to day i and trades on
day i+1: stocks at the open, ETFs at the close (their recorded opens are unusable). Run: python -m engine.swing_lab DIR
where DIR holds one SYMBOL.csv (date,open,high,low,close,volume) each, with NIFTY.csv for the index."""
import math
import os
import sys

import numpy as np
import pandas as pd

from .config import UNIVERSE_CORE

STOCKS = [u[0] for u in UNIVERSE_CORE]
ETFS = ["NIFTYBEES", "JUNIORBEES", "GOLDBEES"]
CAPITAL = 15000.0
SLIP, STAMP, DP = 0.0005, 0.00015, 15.34
EXCH = (0.0000297 + 0.000001) * 1.18          # exchange and SEBI fees with GST
STT_STOCK, STT_ETF_SELL = 0.001, 0.00001
SPLIT = 0.6


def rates(sym):
    """(buy, sell) cost as a share of the trade's value, slippage included."""
    etf = sym in ETFS
    return SLIP + STAMP + EXCH + (0 if etf else STT_STOCK), SLIP + EXCH + (STT_ETF_SELL if etf else STT_STOCK)


def simulate(fill, close, decide, start, slots, capital=CAPITAL, fractional=False):
    """decide(i, held) -> None (no change) or (names, rebalance), from closes up to row i; filled on row i+1.
    held maps a symbol to the row it was bought on. Returns (equity by day from `start`, list of closed-trade returns)."""
    F, C, col = fill.to_numpy(), close.to_numpy(), {s: k for k, s in enumerate(close.columns)}
    whole = (lambda q: q) if fractional else (lambda q: float(math.floor(q + 1e-9)))
    cash, qty, since, spent, equity, closed, order = capital, {}, {}, {}, [], [], None

    def sell(s, q, i):
        nonlocal cash
        got = q * F[i, col[s]] * (1 - rates(s)[1]) - DP
        part = spent[s] * q / qty[s]
        cash += got; spent[s] -= part; qty[s] -= q
        if qty[s] <= 1e-9:
            closed.append(got / part - 1)
            del qty[s], since[s], spent[s]

    def buy(s, budget, i):
        nonlocal cash
        price = F[i, col[s]] * (1 + rates(s)[0])
        q = whole(min(budget, cash) / price)
        if q > 0:
            cash -= q * price
            qty[s] = qty.get(s, 0) + q; spent[s] = spent.get(s, 0) + q * price; since.setdefault(s, i)

    for i in range(start, len(C)):
        if order is not None:
            names, rebalance = order
            for s in [s for s in qty if s not in names]:
                sell(s, qty[s], i)
            if rebalance:
                each = (cash + sum(q * F[i, col[s]] for s, q in qty.items())) / slots
                for s in list(qty):
                    over = whole(max(0.0, qty[s] - each / F[i, col[s]]))
                    if over > 0:
                        sell(s, over, i)
                for s in names:
                    buy(s, each - qty.get(s, 0) * F[i, col[s]], i)
            else:
                new = [s for s in names if s not in qty]
                each = cash / max(1, slots - len(qty))
                for s in new:
                    buy(s, each, i)
        equity.append(cash + sum(q * C[i, col[s]] for s, q in qty.items()))
        order = decide(i, dict(since))
    return pd.Series(equity, index=close.index[start:]), closed


def month_ends(index):
    """Rows that are the last session of their month (the unfinished last month does not count)."""
    m = [d[:7] for d in index]
    return {i for i in range(len(m) - 1) if m[i] != m[i + 1]}


def rsi(close, n=2):
    d = close.diff()
    up, down = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 * up / (up + down)


def best(row, n, low=False):
    r = row.dropna().sort_values(ascending=low, kind="stable")
    return list(r.index[:n])


def rules(etf, stocks, nifty):
    """name -> (group, decide, first row, slots)."""
    me, ms = month_ends(etf.index), month_ends(stocks.index)
    ma, mom = etf["NIFTYBEES"].rolling(200).mean(), etf.pct_change(126, fill_method=None)
    ok = (nifty > nifty.rolling(200).mean()).reindex(stocks.index).to_numpy()
    mom12, r5 = stocks.shift(21) / stocks.shift(252) - 1, stocks.pct_change(5, fill_method=None)
    trend, ma5, r2 = stocks > stocks.rolling(200).mean(), stocks.rolling(5).mean(), rsi(stocks)
    a, b = 199, 252

    def s1(i, held):
        return (["NIFTYBEES"] if etf["NIFTYBEES"].iat[i] > ma.iat[i] else [], False) if i in me else None

    def s2(i, held):
        if i not in me:
            return None
        top = best(mom.iloc[i], 1)
        return (top if top and mom.iloc[i][top[0]] > 0 else [], False)

    def s3(i, held):
        return (ETFS, True) if i == a or (i in me and etf.index[i][5:7] == "12") else None

    def s4(i, held):
        return (best(mom12.iloc[i], 3) if ok[i] else [], False) if i in ms else None

    def s5(i, held):
        return (best(r5.iloc[i], 3, low=True) if ok[i] else [], False) if (i - b) % 5 == 0 else None

    def s6(i, held):
        # bought on row k, so row k+9 is its 10th session
        keep = [s for s, k in held.items() if not (stocks[s].iat[i] > ma5[s].iat[i] or i - k + 1 >= 10)]
        c = r2.iloc[i][trend.iloc[i] & (r2.iloc[i] < 10)].drop(list(held), errors="ignore")
        return keep + best(c, 3 - len(keep), low=True), False

    return {"S1 NIFTY trend": ("etf", s1, a, 1), "S2 ETF rotation": ("etf", s2, a, 1), "S3 ETF blend": ("etf", s3, a, 3),
            "S4 Stock momentum": ("stock", s4, b, 3), "S5 Weekly reversal": ("stock", s5, b, 3), "S6 Pullback": ("stock", s6, b, 3)}


def stats(eq):
    r = eq.pct_change().dropna()
    years = len(r) / 252
    return {"cagr": (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1, "sharpe": float(r.mean() / r.std() * 252 ** 0.5) if r.std() > 0 else 0.0,
            "worst": float((eq / eq.cummax() - 1).min()), "years": years}


def verdict(eq, bench):
    """The registered pass mark, on the 60/40 split."""
    k = int(len(eq) * SPLIT)
    parts = [(stats(eq.iloc[:k]), stats(bench.iloc[:k])), (stats(eq.iloc[k:]), stats(bench.iloc[k:]))]
    ok = all(s["cagr"] > 0 and s["sharpe"] >= b["sharpe"] for s, b in parts) and stats(eq)["worst"] > stats(bench)["worst"]
    return ok, parts


def load(folder):
    def read(s):
        return pd.read_csv(os.path.join(folder, s + ".csv"), index_col="date")
    nifty = read("NIFTY")["close"]
    e, s = {x: read(x) for x in ETFS}, {x: read(x) for x in STOCKS}
    both = [d for d in nifty.index if all(d in x.index for x in e.values())]
    days = [d for d in both if d >= s["TCS"].index[0] and d in s["TCS"].index]
    return (pd.DataFrame({k: v["close"].reindex(both) for k, v in e.items()}), pd.DataFrame({k: v["close"].reindex(days) for k, v in s.items()}),
            pd.DataFrame({k: v["open"].reindex(days) for k, v in s.items()}), nifty)


def run(etf, stocks, opens, nifty, capital=CAPITAL, fractional=False):
    """Every rule and its benchmark: name -> (equity, benchmark equity, closed-trade returns)."""
    def hold(names, first):
        return lambda i, held: (names, False) if i == first else None
    out = {}
    for name, (group, decide, first, slots) in rules(etf, stocks, nifty).items():
        fill, close = (etf, etf) if group == "etf" else (opens, stocks)
        eq, closed = simulate(fill, close, decide, first, slots, capital, fractional)
        names = ["NIFTYBEES"] if group == "etf" else [s for s in close if close[s].notna().iat[first + 1]]
        bench, _ = simulate(fill, close, hold(names, first), first, len(names), capital, fractional=True)
        out[name] = eq, bench, closed
    return out


def main(folder):
    data = load(folder)
    for name, (eq, bench, closed) in run(*data).items():
        ok, parts = verdict(eq, bench)
        s, b = stats(eq), stats(bench)
        print(f"\n{name}: {'PASS' if ok else 'fail'}   {eq.index[0]}..{eq.index[-1]}   {len(closed)} closed trades, "
              f"{100 * np.mean([c > 0 for c in closed]) if closed else 0:.0f}% won   Rs {eq.iloc[0]:,.0f} -> {eq.iloc[-1]:,.0f} (benchmark {bench.iloc[-1]:,.0f})")
        for label, x, y in (("first 60%", *parts[0]), ("last 40%", *parts[1]), ("all", s, b)):
            print(f"  {label:9} a year {x['cagr']:+7.1%} vs {y['cagr']:+7.1%}   Sharpe {x['sharpe']:5.2f} vs {y['sharpe']:5.2f}   worst fall {x['worst']:7.1%} vs {y['worst']:7.1%}")


if __name__ == "__main__":
    main(sys.argv[1])
