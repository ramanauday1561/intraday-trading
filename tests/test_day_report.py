"""The VPS day report: slippage signs, lag, refused signals, drawdown, and bad or missing files."""
import json
import os
import subprocess
import sys

import pytest

SERVER = os.path.join(os.path.dirname(__file__), "..", "server")
sys.path.insert(0, SERVER)
import day_report as R  # noqa: E402


def trade(**kw):
    return {"made": "2026-12-31T10:50:30+05:30", "symbol": "INFY", "side": "SHORT", "signal": "10:45", "ref": 100.0, "sd": 2.0, "rr": 2.0,
            "filled": 10, "avg_in": 99.9, "avg_out": 101.94, "why": "stopped out", "pnl": -20.4, "charges": 1.6, "net": -22.0,
            "practice": None, **kw}


def test_slippage_and_lag_have_the_right_sign_for_longs_and_shorts():
    s, lo = R.rows([json.dumps(trade()), json.dumps(trade(side="LONG", avg_in=100.1, avg_out=98.0))])
    assert s["entry_slip"] == pytest.approx(0.05) and s["stop_slip"] == pytest.approx(0.02) and s["lag"] == 30    # sold lower: worse
    assert lo["entry_slip"] == pytest.approx(0.05) and lo["stop_slip"] == pytest.approx(0.05)                     # bought higher: worse
    better = R.rows([json.dumps(trade(avg_in=100.2, why="closed at 15:15"))])[0]
    assert better["entry_slip"] == pytest.approx(-0.1) and better["stop_slip"] is None


def test_broken_and_practice_rows_are_left_out():
    bad = ["not json\n", "{}", "[]", json.dumps(trade(practice=True)), json.dumps(trade(sd=0)), json.dumps(trade(filled=0)), json.dumps(trade(avg_out=None))]
    assert R.rows(bad) == []


def test_account_drawdown_is_from_the_peak_and_starts_at_since():
    nets = {"2026-11-25": -9999, "2026-11-26": 1000, "2026-11-27": -3000, "2026-11-30": 500}
    cap, fall, pct = R.account(nets, 20000, "2026-11-26")
    assert (cap, fall) == (18500, 3000) and pct == pytest.approx(100 * 3000 / 21000)
    assert R.account({}, 20000, "") == (20000, 0, 0)


def test_report_shows_refusals_missing_stops_and_the_record_without_secrets():
    env = R.settings(["INTRADAY_PASSCODE=hush", "KITE_API_SECRET=hush", "INTRADAY_CAPITAL=20000", "INTRADAY_CAPITAL_FROM=2026-11-26",
                      "INTRADAY_RISK_PCT=5", "INTRADAY_MAX_LOSS_DAY=5000"])
    log = ["kite session: today's login found", "signal 11:45 ONGC SHORT not taken: not enough of the capital left for at least half the size"]
    state = {"day": "2026-12-31", "locked": None, "trades": [{"symbol": "INFY", "status": "closed", "avg_in": 99.9, "log": ["10:50 filled"]}]}
    money = {"2026-12-30": {"v": 2, "net": -1000}, "2026-12-31": {"v": 2, "net": 0}, "2026-12-29": {"net": 77}, "2027-01-01": {"v": 2, "net": 9}}
    txt = R.report("2026-12-31", R.rows([json.dumps(trade())]), money, log, state, env)
    assert "ONGC SHORT not taken" in txt and "NO STOP AT THE EXCHANGE: INFY" in txt and "day net Rs-22.00 on 1 closed" in txt
    assert "Rs20000 -> Rs18978" in txt and "26% of capital, drawdown stop 0% (0 = off)" in txt and "hush" not in txt and "kite session" not in txt
    empty = R.report("2026-12-29", [], {}, [], {}, {})
    assert "no signals reached" in empty and "day net Rs0.00 on 0 closed" in empty


def test_reads_what_the_order_server_writes(tmp_path):
    from test_orders_server import DAY, FakeKite, S
    e = S.Engine(str(tmp_path / "state.json"), {"capital": 20000.0, "risk_pct": 5.0, "max_loss_day": 5000.0, "max_open": 0, "capital_from": ""},
                 now=lambda: DAY, history_path=str(tmp_path / "money.json"))
    e.kite = FakeKite()
    e.kite.charges, e.kite.margin = (lambda legs: 10.0), (lambda sym, side, qty, px: qty * px / 5)
    e.add({"symbol": "INFY", "direction": "LONG", "ref_price": 1000.0, "stop_distance": 20.0, "rr": 2.0, "breakeven_after_r": 1.0, "signal_time": "10:00"})
    e.kite.fill("1", 1000.1)
    e.tick()
    e.kite.fill("2", 979.9)
    e.tick()
    run = subprocess.run([sys.executable, os.path.join(SERVER, "day_report.py"), DAY.date().isoformat()], capture_output=True, text=True,
                         env={**os.environ, "INTRADAY_DATA": str(tmp_path)})
    assert run.returncode == 0, run.stderr
    assert "10:00 INFY LONG" in run.stdout and "stopped out" in run.stdout and "lag 30s" in run.stdout and "NO STOP" not in run.stdout
    bad = subprocess.run([sys.executable, os.path.join(SERVER, "day_report.py"), "31-12-2026"], capture_output=True, text=True)
    assert bad.returncode != 0 and "usage" in bad.stderr
    none = subprocess.run([sys.executable, os.path.join(SERVER, "day_report.py")], capture_output=True, text=True,
                          env={**os.environ, "INTRADAY_DATA": str(tmp_path / "gone")})
    assert none.returncode != 0 and "cannot read" in none.stderr and not none.stdout      # never a false Rs0 day
