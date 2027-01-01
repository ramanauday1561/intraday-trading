"""The swing lab's simulator: fills on the next day, costs, whole shares, and each rule's signal."""
import numpy as np
import pandas as pd
import pytest

from engine import swing_lab as L


def frame(cols, n=None):
    n = n or len(next(iter(cols.values())))
    return pd.DataFrame(cols, index=[str(d.date()) for d in pd.bdate_range("2020-01-01", periods=n)], dtype=float)


def test_signal_fills_next_day_at_the_open_with_costs_and_whole_shares():
    close, opens = frame({"TCS": [100, 100, 120, 130]}), frame({"TCS": [1, 110, 1, 125]})
    plan = {0: (["TCS"], False), 2: ([], False)}
    eq, closed = L.simulate(opens, close, lambda i, held: plan.get(i), 0, 1, capital=1000)
    buy, sell = L.rates("TCS")
    assert buy == pytest.approx(0.0005 + 0.001 + 0.00015 + 0.0000307 * 1.18) and sell == pytest.approx(buy - 0.00015)
    cash = 1000 - 9 * 110 * (1 + buy)                          # 9 whole shares at the next day's open, not at 100
    assert list(eq) == pytest.approx([1000, cash + 900, cash + 1080, cash + 9 * 125 * (1 - sell) - 15.34])
    assert closed == [pytest.approx((9 * 125 * (1 - sell) - 15.34) / (9 * 110 * (1 + buy)) - 1)]


def test_a_share_dearer_than_its_slot_is_skipped_and_kept_names_are_left_alone():
    close = frame({"TCS": [100.0] * 5, "INFY": [900.0] * 5, "ITC": [10.0] * 5})
    plan = {0: (["TCS", "INFY", "ITC"], False), 2: (["TCS", "ITC"], False)}
    eq, closed = L.simulate(close, close, lambda i, held: plan.get(i), 0, 3, capital=900)
    assert closed == [] and eq.iloc[-1] == eq.iloc[1] and 895 < eq.iloc[-1] < 900


def test_etfs_pay_no_stt_on_the_buy_and_rebalance_returns_to_equal_parts():
    assert L.rates("GOLDBEES")[0] < 0.0007 < L.rates("TCS")[0]
    close = frame({"NIFTYBEES": [10, 10, 20, 20], "JUNIORBEES": [10.0] * 4, "GOLDBEES": [10.0] * 4})
    held = {}

    def decide(i, since):
        held[i] = since
        return (L.ETFS, True) if i in (0, 2) else None
    eq, closed = L.simulate(close, close, decide, 0, 3, capital=30000)
    assert set(held[3]) == set(L.ETFS) and closed == [] and eq.iloc[-1] == pytest.approx(40000, rel=0.002)


def random_market(n=900, seed=1):
    g = np.random.default_rng(seed)
    walk = lambda k: 100 * np.exp(np.cumsum(g.normal(0.0004, 0.015, (n, k)), axis=0))  # noqa: E731
    return frame(dict(zip(L.ETFS, walk(3).T))), frame(dict(zip(L.STOCKS, walk(28).T))), frame({"N": walk(1)[:, 0]})["N"]


def test_no_rule_sees_the_future():
    etf, stocks, nifty = random_market()
    cut = 700
    full, short = L.rules(etf, stocks, nifty), L.rules(etf.iloc[:cut + 30], stocks.iloc[:cut + 30], nifty.iloc[:cut + 30])
    for name in full:
        first = full[name][2]
        assert [full[name][1](i, {}) for i in range(first, cut)] == [short[name][1](i, {}) for i in range(first, cut)], name


def test_rules_pick_what_they_say():
    etf, stocks, nifty = random_market()
    r, i = L.rules(etf, stocks, nifty), max(L.month_ends(stocks.index))
    up = etf["NIFTYBEES"].iloc[i] > etf["NIFTYBEES"].iloc[i - 199:i + 1].mean()
    assert r["S1 NIFTY trend"][1](i, {}) == (["NIFTYBEES"] if up else [], False) and r["S1 NIFTY trend"][1](i - 1, {}) is None
    flat = pd.Series(np.arange(1.0, 901), index=nifty.index)       # NIFTY always above its average
    s4 = L.rules(etf, stocks, flat)["S4 Stock momentum"][1](i, {})[0]
    assert s4 == list((stocks.iloc[i - 21] / stocks.iloc[i - 252] - 1).sort_values(ascending=False).index[:3])
    assert L.rules(etf, stocks, -flat)["S4 Stock momentum"][1](i, {}) == ([], False)
    s5 = L.rules(etf, stocks, flat)["S5 Weekly reversal"][1](252, {})[0]
    assert s5 == list((stocks.iloc[252] / stocks.iloc[247] - 1).sort_values().index[:3])


def test_pullback_sells_above_the_5_day_average_or_on_the_10th_session():
    etf, stocks, nifty = random_market()
    decide = L.rules(etf, stocks, nifty)["S6 Pullback"][1]
    i = next(k for k in range(300, 800) if stocks["TCS"].iloc[k] < stocks["TCS"].iloc[k - 4:k + 1].mean())
    assert "TCS" in decide(i, {"TCS": i - 8})[0] and "TCS" not in decide(i, {"TCS": i - 9})[0]
    j = next(k for k in range(300, 800) if stocks["TCS"].iloc[k] > stocks["TCS"].iloc[k - 4:k + 1].mean())
    assert "TCS" not in decide(j, {"TCS": j - 1})[0]


def test_pass_mark_needs_both_parts_and_a_smaller_fall():
    g = np.random.default_rng(0).normal(0, 0.002, 500)
    good, flat = pd.Series(np.cumprod(1.001 + g)), pd.Series(np.cumprod(1.0002 + 3 * g))
    assert L.verdict(good, flat)[0] and not L.verdict(flat, good)[0]
    fades = pd.Series(np.concatenate([good[:300], good[299] * np.cumprod(0.999 + g[300:])]))
    assert not L.verdict(fades, flat)[0]
