# Order server (the app's stock signals, real money)

Added 16 Nov 2026 at the owner's request. It runs on the same Mumbai VPS as the commodities-trading order server
(Zerodha takes API orders only from a whitelisted static IP), with the same Kite API key and the same morning login.

## What runs on the VPS

- **Signals** (`signal_run.sh`, the `intraday-signals` timer): the engine runs 20 seconds after each 15-minute
  checkpoint bar closes (10:05:20 ... 14:35:20) with Kite prices, and once in between to refresh outcomes. It writes
  `signals.json` and `today_log.json`, served to the app at `https://<server>/data/`.
- **Orders** (`orders_server.py`, the `intraday-orders` service): each new journal entry becomes a trade, once:
  1. quantity = capital x risk % x the signal's size multiplier / the stop distance, cut to the margin left of the
     capital (skipped if less than half fits);
  2. a LIMIT order just through the best price (BUY for LONG, SELL for SHORT, MIS), re-priced 3 times, then cancelled;
  3. on the fill, a stop-loss order at the exchange;
  4. closed at the 2R target, the stop moved to the entry price after +1R, everything closed at **15:05**
     (stocks stop trading normally at 15:15 because of the closing auction).
- A signal is taken only within 5 minutes of its bar closing and while the price is within half a stop distance of
  the signal's price.

## Limits (in `/etc/intraday-orders.env`, not on the phone)

`INTRADAY_CAPITAL` (20000), `INTRADAY_RISK_PCT` (5), `INTRADAY_MAX_LOSS_DAY` (5000: everything is closed and nothing
new is taken that day), `INTRADAY_MAX_OPEN` (0 = as many as the capital fits), `INTRADAY_MAX_DRAWDOWN_PCT` (0 = off; e.g. 20: no new trades
once the capital is 20% below its highest day start, until you change this; open trades are still managed), `INTRADAY_MODE` (`real`, `practice` =
no orders, fills at Kite's live prices, or `off`). After a change: `systemctl restart intraday-orders`.

## Setup and updates (VPS Web console, as root)

```
curl -fsSL https://raw.githubusercontent.com/ramanauday1561/intraday-trading/main/server/setup.sh -o intraday-setup.sh
bash intraday-setup.sh
```

It prints the server address and, the first time, the passcode: enter both in the app under Settings → Order server.
Run it again to update. The commodities setup rewrites the web config; a watcher (`intraday-caddy.path`) puts this
server's address back within seconds.

## Every day

Log in to Kite once before 10:00 (the NIFTY app's Kite page, or Settings → Log in to Kite here: it is the same login).
The Money tab shows this app's own money only (its trades' real fills after Kite's charges, on top of its capital; the
Kite balance, shared with the NIFTY app, is one small line), with **Close now** and **Stop everything**.

## Good to know

- Kite has one pool of money. This server counts only its own trades against its capital and its loss limit.
- The stop is a stop-limit order: in a fast move the loss can be more than planned. If it triggers and does not fill,
  the server re-prices it after 10 seconds.
- If the server goes down the stop is still at the exchange; the target and the 15:05 exit are not. Check Kite.
- Trades, fills and P&L stay on the server's disk (`/var/lib/intraday-orders`) and the phone; nothing goes to the repo.
- The signals have not passed their backtests. This trades them anyway, at the owner's request.
- Logs: `journalctl -u intraday-orders -f` and `journalctl -u intraday-signals -n 30`.

## Long backtests with Kite history (run on the VPS, after market hours)

Yahoo gives only 60 days of 5-minute data; Kite gives years. After the morning Kite login and after 15:30, as root:

```
bash /opt/intraday-orders/server/long_backtest.sh
```

It downloads ~4 years of 5-minute candles into `/var/lib/intraday-history`, then runs both pre-registered experiments
(offline, at the lowest CPU priority so the order server stays responsive). It runs in the background for a few
hours. Progress: `tail -f /root/backtest.log`. Results: `grep -E "EXPERIMENT|TRAIN|TEST|Error|No Kite" /root/backtest.log`.

## Where does it lose? (after the long backtest)

```
bash /opt/intraday-orders/server/analyze.sh
```

Breaks the 4-year backtest's trades down by direction, setup, regime, conviction, signal time, signal strength, exit
reason, cost, stop width, weekday, year, trade number of the day and stock: mean net R after charges with a 95% CI and
the TRAIN/TEST halves. Waits for a running experiment, then takes a few hours the first time (seconds afterwards, from
the cache). Result: `/root/analysis.txt`, also at `<server address>/data/analysis.txt`.

## Experiments on the 4-year history

```
bash /opt/intraday-orders/server/experiment.sh ENTRY_FILTERS none late,chase,cost
```

Waits for a running experiment or analysis, then compares the values (hours). Result:
`grep -E "EXPERIMENT|TRAIN|TEST|Error" /root/experiment_ENTRY_FILTERS.log`.

## New signal ideas (after the long backtest and analysis)

```
bash /opt/intraday-orders/server/signals_lab.sh
```

Tests the pre-registered ideas in `engine/signals_lab.py` on the 4-year history (a few minutes) and prints one line
per idea with PASS/fail. Also published at `<server address>/data/signals_lab.txt`.

## Capital carries forward (since 25 Nov 2026)

Each day's trading capital is `INTRADAY_CAPITAL` plus the net result (after Zerodha's charges) of every earlier day
since `INTRADAY_CAPITAL_FROM` (a date, `YYYY-MM-DD`; empty = all recorded days). It is fixed for the whole day: today's
trades change tomorrow's capital. Money added to the Kite account does not change it. Sizing (risk % of it), the
margin cap and the Money tab all use it; `INTRADAY_MAX_LOSS_DAY` stays a fixed rupee amount. To restart from
`INTRADAY_CAPITAL`, set `INTRADAY_CAPITAL_FROM` to the first day of the new run and `systemctl restart intraday-orders`.

## Wider stock list experiment

```
bash /opt/intraday-orders/server/download_universe.sh nifty50
bash /opt/intraday-orders/server/experiment.sh UNIVERSE_SET core nifty50
```

The first adds 4 years of Kite bars for the other NIFTY 50 stocks (needs today's Kite login, 5-10 minutes); the second
compares the 28-stock list with the 51-stock one (hours). Live keeps `core` unless the test passes.

## 1-minute fill test

```
bash /opt/intraday-orders/server/download_1m.sh
bash /opt/intraday-orders/server/experiment.sh FILL_MODE 5m 1m 1m_pullback
```

The first downloads 4 years of Kite 1-minute bars (needs today's Kite login; background, 20-40 minutes); start the
second only after `tail -1 /root/download_1m.log` says `finished`. Backtest only: live trading is unchanged.

