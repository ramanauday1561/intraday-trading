"""One day's real orders beside their signals: what was placed or refused, slippage, lag, charges and the account's record.

    python3 /opt/intraday-orders/server/day_report.py [YYYY-MM-DD]      (on the VPS as root; default: today)

Read-only and standard library only: it reads the order server's own files and its log, asks Kite nothing and changes
nothing. The journal's R counts every signal at full size at the signal's price; this shows what the account really did.
Slippage is in R, plus = worse than the signal's price (entry) or than the stop level (a stop-out). Trades are listed from
trades.jsonl, which has a row for each closed real trade; day totals before it existed come from money.json.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
BAR_MIN = 5
KEYS = ("INTRADAY_CAPITAL", "INTRADAY_CAPITAL_FROM", "INTRADAY_RISK_PCT", "INTRADAY_MAX_LOSS_DAY", "INTRADAY_MAX_DRAWDOWN_PCT")   # nothing secret


def settings(lines):
    out = {}
    for line in lines:
        k, _, v = line.strip().partition("=")
        if k in KEYS:
            out[k] = v.strip().strip("\"'")
    return out


def rows(lines):
    """Closed real trades from trades.jsonl; a broken line or a practice trade is left out."""
    out = []
    for line in lines:
        try:
            t = json.loads(line)
            if not t.get("practice") and t["filled"] and t["sd"] > 0:
                t["day"], t["k"] = t["made"][:10], 1 if t["side"] == "LONG" else -1
                t["risk"] = t["sd"] * t["filled"]
                t["entry_slip"] = t["k"] * (t["avg_in"] - t["ref"]) / t["sd"]
                t["stop_slip"] = -1 - t["k"] * (t["avg_out"] - t["avg_in"]) / t["sd"] if t["why"] == "stopped out" else None
                h, m = map(int, t["signal"].split(":"))
                made = datetime.fromisoformat(t["made"])
                t["lag"] = (made - made.replace(hour=h, minute=m, second=0, microsecond=0)).total_seconds() - BAR_MIN * 60
                out.append(t)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def account(nets, capital, since):
    """(capital now, worst fall from a peak in rupees, the same in %) from {day: net rupees}."""
    cap = peak = capital
    fall = pct = 0.0
    for d in sorted(d for d in nets if d >= since):
        cap += nets[d]
        peak = max(peak, cap)
        fall, pct = max(fall, peak - cap), max(pct, 100 * (peak - cap) / peak if peak > 0 else 0)
    return cap, fall, pct


def report(day, trades, money, log, state, env):
    out = [f"DAY REPORT {day}"]
    signals = [x for x in log if x.startswith("signal ")]
    out += [f"  {x}" for x in signals] or ["  no signals reached the order server (or its log no longer goes back this far)"]
    mine = [t for t in trades if t["day"] == day]
    for t in mine:
        out.append(f"{t['signal']} {t['symbol']} {t['side']} {t['filled']} sh | signal {t['ref']} in {t['avg_in']} out {t['avg_out']} ({t['why']})")
        stop = "" if t["stop_slip"] is None else f", stop slip {t['stop_slip']:+.3f}R"
        out.append(f"    lag {t['lag']:.0f}s, entry slip {t['entry_slip']:+.3f}R{stop} | gross Rs{t['pnl']:.2f} - charges Rs{t['charges']:.2f}"
                   f" = net Rs{t['net']:.2f} ({t['net'] / t['risk']:+.2f}R)")
    if state.get("day") == day:
        for t in state.get("trades", []):
            if t.get("practice"):
                continue
            if t["status"] in ("entering", "open", "exiting"):
                out.append(f"STILL {t['status'].upper()}: {t['symbol']} (check Kite)")
            text = " / ".join(t.get("log", []))
            if t.get("avg_in") and "stop-loss at the exchange" not in text and "found the stop order" not in text:
                out.append(f"NO STOP AT THE EXCHANGE: {t['symbol']} | {text}")
        if state.get("locked"):
            out.append(f"LOCKED: {state['locked']}")
    nets = {d: v["net"] for d, v in money.items() if isinstance(v, dict) and v.get("v") == 2}
    if mine:
        nets[day] = sum(t["net"] for t in mine)               # money.json gets today's row only later
    out.append(f"day net Rs{nets.get(day, 0):.2f} on {len(mine)} closed trade(s), charges Rs{sum(t['charges'] for t in mine):.2f}")

    start, since = float(env.get("INTRADAY_CAPITAL") or 20000), env.get("INTRADAY_CAPITAL_FROM") or ""
    nets = {d: v for d, v in nets.items() if d <= day}
    cap, fall, pct = account(nets, start, since)
    out.append(f"RECORD since {since or 'the start'}: capital Rs{start:.0f} -> Rs{cap:.0f}, worst fall Rs{fall:.0f} ({pct:.1f}%)")
    past = [t for t in trades if since <= t["day"] <= day]
    if past:
        won, lost = sum(t["net"] for t in past if t["net"] > 0), -sum(t["net"] for t in past if t["net"] < 0)
        n = len(past)
        out.append(f"  {n} trades with fills, won {100 * sum(t['net'] > 0 for t in past) / n:.0f}%, profit factor "
                   f"{f'{won / lost:.2f}' if lost else 'n/a'}, avg net {sum(t['net'] / t['risk'] for t in past) / n:+.3f}R, avg entry slip "
                   f"{sum(t['entry_slip'] for t in past) / n:+.3f}R, avg lag {sum(t['lag'] for t in past) / n:.0f}s, "
                   f"charges Rs{sum(t['charges'] for t in past):.0f}")
    risk, loss = env.get("INTRADAY_RISK_PCT"), env.get("INTRADAY_MAX_LOSS_DAY")
    if risk and loss and cap > 0:
        out.append(f"LIMITS risk {float(risk):g}% a trade (Rs{cap * float(risk) / 100:.0f}), daily loss stop Rs{float(loss):.0f} = "
                   f"{100 * float(loss) / cap:.0f}% of capital, drawdown stop "
                   f"{env.get('INTRADAY_MAX_DRAWDOWN_PCT') or '0'}% (0 = off)")
    return "\n".join(out)


def _read(path, parse, empty):
    try:
        with open(path) as f:
            return parse(f)
    except (OSError, ValueError):
        return empty


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.now(IST).date().isoformat()
    try:
        end = (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    except ValueError:
        raise SystemExit("usage: day_report.py [YYYY-MM-DD]")
    data = os.environ.get("INTRADAY_DATA", "/var/lib/intraday-orders")
    if not os.path.exists(os.path.join(data, "state.json")):
        raise SystemExit(f"cannot read {data}/state.json: run this on the VPS as root")
    try:
        log = subprocess.run(["journalctl", "-u", "intraday-orders", "--since", day, "--until", end, "--no-pager", "-o", "cat"],
                             capture_output=True, text=True, timeout=60).stdout.splitlines()
    except (OSError, subprocess.TimeoutExpired):
        log = []
    print(report(day, _read(os.path.join(data, "trades.jsonl"), rows, []), _read(os.path.join(data, "money.json"), json.load, {}), log,
                 _read(os.path.join(data, "state.json"), json.load, {}), _read("/etc/intraday-orders.env", settings, {})))


if __name__ == "__main__":
    main()
