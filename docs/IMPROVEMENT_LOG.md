# Improvement log (decisions written down BEFORE results are seen)

## 2026-11-01 — Exit policy review

**Evidence that prompted it** (backtests to 2026-10-30, baseline trades):
- ~59% of trades exit at 15:15 with mean gross +0.21R (5m) / +0.26R (hourly);
  ~33% hit the stop at -1R (-1.1R net); only 8-11% reach the 2R target.
- Costs are ~0.10-0.13R per trade, larger than the gross edge.
- Conviction score shows no monotonic relation to results in either dataset, so conviction
  filters are NOT pursued (they would only fit noise).
- Time-of-day and long/short splits disagree between datasets, so they are NOT pursued.

**Hypothesis:** stops at 0.35 x daily ATR sit inside normal intraday noise; a wider stop
(fewer noise stop-outs, lower cost in R) and/or holding to the close should improve net R.

**Variants (18, fixed in advance):** stop width x1.0 / x1.5 / x2.0 of the current stop;
target 2R / 1.5R / none (hold to 15:15); move stop to breakeven after +1R yes / no.

**Decision rule:** in each dataset the policy with the best TRAIN (first 60% of sessions) mean
net R is selected. Adopt a new exit policy in the live engine only if the selected policy
beats the current policy (`stop1.0x_tgt2.0_be0`) on TEST mean net R in BOTH the 2-year hourly
and the 5-minute runs **and** both datasets select the same stop width. Otherwise keep the
current policy. An adoption is a rule change, so the H1 forward test restarts.

### Result (run 41294574030, data to 2026-10-30) — ADOPTED

Mean net R per trade (after 0.06% costs), with-news runs, which is what the live app uses:

| Dataset | Train-selected policy | TEST selected | TEST current | 95% CI (selected) |
|---|---|---|---|---|
| Hourly, 487 sessions (test n=208) | stop 2.0x, no target, breakeven | -0.047 | -0.077 | -0.119 to +0.025 |
| 5-minute, 64 sessions (test n=96) | stop 2.0x, 2R target, no breakeven | -0.066 | -0.167 | -0.167 to +0.040 |

Both conditions hold (beats current on TEST in both; both pick stop 2.0x), so the 2.0x stop is adopted.
The without-news runs agree (both also pick 2.0x: TEST -0.075 vs -0.112 hourly, -0.074 vs -0.216 5-minute).

**Target / breakeven tie-break (decided on TRAIN data only):** within the 2.0x family the variants
differ by <=0.005R on test. Combining both datasets' TRAIN results weighted by trades
(hourly n=535, 5-minute n=266): 2R + breakeven -0.0676, 2R no breakeven -0.0683,
no target + breakeven -0.0696, no target no breakeven -0.0696. Adopted: **stop 2.0x, 2R target,
breakeven after +1R** (`stop2.0x_tgt2.0_be1`).

**What this is and is not:** it cuts the loss per trade by roughly 0.03-0.10R out of sample, mainly
through fewer noise stop-outs and lower costs in R terms. It is **not** an edge: every policy is
still negative after costs and every CI includes zero. Position size halves at the same risk %
because the stop is twice as wide. Entry filters (ATR range etc.) still use the base stop, exactly
as tested. Per preregistration.md the H1 forward test restarts: sessions after 2026-11-01 count.

## 2026-11-09 — Day rules (pre-registered before the 2026-11-10 session)

**Trigger:** 9 Nov live day: 8 trades on a flat Nifty (+0.06%), 5 short and 3 long, about -2R before costs
(-₹8,335 at 5% risk). Three of the trades existed only in the live list (10-minute checks), not in the
15-minute replay.

**Changes (all in one rule set, `engine/dayrules.py`, used identically by the live app and the replays):**
1. **Direction lock:** after the day's first trade, trades in the opposite direction are skipped. Within one
   checkpoint the strongest |composite| signal counts as first.
2. **Daily loss limit:** no new trades once trades closed earlier that day total -2R or worse.
3. **15-minute checkpoint grid live:** live signals are evaluated on the latest 10:00, 10:15, … 14:30 bar,
   exactly like the replays. Journal outcomes still use every completed bar.
4. **No cap on trades per day** (owner's choice): every signal that passes all filters is taken.
5. Default risk 1% per trade (was 5%). Conviction is no longer shown as a score, because it has not predicted results.

**Evidence and its limits (in-sample, found on the same data, so likely optimistic):** in both backtests
trades against the day's first signal averaged -0.13R. Direction lock alone on the stored trades:
5-minute (69 sessions) -0.098R → -0.082R per trade; hourly (2 years) -0.053R → -0.016R. **Still negative
after costs.** No edge is claimed.

**Decision rule (judged only on sessions after 2026-11-09):** after 20 forward sessions, keep the day rules
if the forward mean net R per trade is better than the same sessions replayed without them
(`apply_filters(day_rules=False)`). The H1 forward test restarts: sessions after 2026-11-09 count.

## 2026-11-11 — ATR range gate experiment (pre-registered before running it)

**Trigger:** 11 Nov live: the ATR_RANGE blocker vetoed 7-8 of 28 stocks at every checkpoint, often the strongest
candidates, while in the 5-minute backtest it was ~5% of all blocks. The gate compares `rr x base stop` with 90% of
the daily ATR, where the base stop widens with VIX (k = 1.0 / 1.25 / 1.5) and rr = 3 for strong TRENDING signals.
So at VIX ≥ 20 every trade is blocked, and strong trending signals are always blocked, although every trade has
used a 2R target (on a 2x stop) since 2026-11-01.

**Variants (`ATR_RANGE_MODE`):** `current` (as tested so far), `rr2` (judge every signal on rr = 2), `off` (no gate).

**Decision rule (fixed now, before the results):** selection = the live rules (first signal per stock per day +
day rules). Sessions split 60/40 chronologically. A variant replaces `current` only if its TEST mean net R per trade
beats `current`'s TEST mean in **both** the 5-minute archive replay **and** the 2-year hourly backtest, and its TRAIN
mean is not worse than `current`'s TRAIN mean in either. If both variants qualify, the one with the higher average
TEST mean across the two datasets wins. Otherwise keep `current`. An adoption restarts the forward test.

## 2026-11-17 — Realism fixes, then two pre-registered experiments

**Realism fixes (not tuning; they make the tests match what the VPS order server does):**
- Costs: Zerodha's published intraday schedule (`engine/charges.py`: brokerage min(Rs 20, 0.03%) an order, STT 0.025%
  sell side, exchange 0.00297%, SEBI, GST 18%, stamp 0.003% buy side) + 0.01% slippage a side, at the server's
  Rs 20,000 / 5% sizing. ≈ 0.126% of position value a round trip (≈ 0.06R), about double the old flat 0.06%.
- Exit time 15:05 instead of 15:15 (the server closes at 15:05; stocks enter the closing auction at 15:15).

**Experiment A — ATR range gate** (rule registered 2026-11-11 above), re-run on the new baseline.

**Experiment B — profit target (`EXIT_TARGET_MODE`):** `2R` (current) vs `none` (no target: stop, breakeven after +1R,
flat at 15:05). Trigger: almost every live trade since 9 Nov closed at the time exit without reaching 2R.
**Decision rule (fixed before running):** same as A — `none` replaces `2R` only if its TEST mean net R beats `2R`'s in
**both** the 5-minute (Yahoo 60 days + archive) and the 2-year hourly backtests, with TRAIN not worse in either.
Otherwise keep `2R`. Selection = the live rules (first signal per stock per day + day rules). An adoption restarts
the forward test.

**Results (2026-11-17, real charges, 15:05 exit, live selection rules):**

| Experiment | Data | Variant | TRAIN mean R [95% CI] | TEST mean R [95% CI] |
|---|---|---|---|---|
| A | 1h, 2y | current | −0.101 [−0.178, −0.023] | −0.119 [−0.204, −0.030] |
| A | 1h, 2y | rr2 | identical to current | identical to current |
| A | 1h, 2y | off | — | −0.118 |
| A | 5m, 75 days | current | −0.154 | +0.001 |
| A | 5m | rr2 | −0.159 | +0.000 |
| A | 5m | off | −0.154 | −0.010 |
| B | 1h, 2y | 2R | −0.101 [−0.179, −0.021] | −0.077 [−0.166, +0.017] |
| B | 1h, 2y | none | −0.099 [−0.179, −0.017] | −0.076 [−0.168, +0.020] |
| B | 5m, 75 days | 2R | −0.154 [−0.229, −0.085] | +0.001 [−0.140, +0.158] |
| B | 5m | none | −0.163 [−0.238, −0.093] | +0.001 [−0.140, +0.158] |

**Decisions:** A — keep `current` (no variant beats it on TEST in both datasets). B — keep `2R` (`none` ties on the
5-minute TEST and is worse on 5-minute TRAIN). No engine change; the forward test continues.

**Finding that matters more than either experiment:** with real charges, the 2-year hourly backtest loses about
0.08–0.12R a trade and the 5-minute TRAIN period loses 0.15R, with confidence intervals below zero. Live paper so far
(2–16 Nov, 20 trades) is +0.165R a trade but its CI still includes zero. Next evidence: a multi-year 5-minute test from
Kite history on the VPS (`server/README.md`, "Long backtests with Kite history").

**4-year 5-minute results (Kite history on the VPS, 2022-10-11..2026-11-17, 1,011 sessions, 606 TRAIN):**

| Experiment | Variant | TRAIN mean R [95% CI] | TEST mean R [95% CI] |
|---|---|---|---|
| B | 2R | −0.067 [−0.100, −0.034] (n=1391) | −0.106 [−0.149, −0.065] (n=1137) |
| B | none | −0.065 [−0.099, −0.032] | −0.099 [−0.145, −0.057] |
| A | current | −0.067 [−0.100, −0.034] | −0.106 [−0.149, −0.065] |
| A | rr2 | −0.069 [−0.101, −0.040] (n=1451) | −0.107 [−0.149, −0.069] |
| A | off | −0.069 [−0.101, −0.035] (n=1478) | −0.104 [−0.143, −0.065] (n=1226) |

**Decisions unchanged:** A — `off` edges `current` on TEST by 0.002R but is worse on TRAIN, so it fails the rule; keep
`current`. B — `none` is better by ≤0.007R on 4 years but tied on the 60-day data named in the rule; keep `2R`.
Neither knob matters: every variant loses about 0.07–0.11R a trade after charges over 4 years, with the CI below zero
in both halves. The next step is to find *where* it loses (`engine.analyze`, `server/analyze.sh`), not to tune exits.

## 2026-11-18 — Entry filters (owner's decision, adopted before testing)

**Trigger:** 18 Nov live: four momentum shorts, −1.33R gross (≈ −1.6R net). Entries came after most of the morning
fall (NTPC, BEL near their day lows), one at 14:00 with an hour left (AXISBANK), and costs of ~0.085R a trade.

**Change (`ENTRY_FILTERS`, default `late,chase,cost`), adopted on the owner's instruction before the 4-year test:**
- `late`: no new entries on bars after 13:30.
- `chase`: no short once price is more than 0.75 daily ATR below the day's high (long: above the day's low). 0.75 is
  about the 80th percentile of that distance at checkpoints in the 5-minute archive.
- `cost`: no entry when the round trip's charges at the server's sizing exceed 0.10R.

**Replay of 18 Nov (archive):** off 5 trades −0.44R net each (−2.19R); on 4 trades −0.58R each (−2.33R). The late
filter removed the day's only winner (AXISBANK +0.23R); chase did not catch NTPC/BEL. One day is anecdotal.

**Test (rule fixed now):** `ENTRY_FILTERS` none vs `late,chase,cost` on the 4-year Kite 5-minute history and the
2-year hourly data (the hourly grid ends at 13:15, so there it tests chase and cost only). The filters stay only if
their TEST mean net R is not worse than `none` on the 4-year data with TRAIN not worse either; otherwise they revert
to `none`.

## 2026-11-18 — Where it loses: 4-year breakdown (`engine.analyze`, current settings, before entry filters)

2,528 trades, 1,011 sessions. **Gross +0.013R a trade before charges, charges 0.097R, net −0.084R [−0.110, −0.058].**
The loss is the charges: the signals have no measurable edge before costs.

- **Exits:** 90% of trades (2,284) close at 15:05; 2R target hit 28 times (1.1%), stop 196 (7.8%). In practice each
  trade is "hold from signal to 15:05", and its direction is right about as often as wrong (EOD trades: gross +0.076R).
- **No group has a real edge.** Every positive group is small and its two halves disagree. Losses (CI < 0) in both
  directions, both setups, all regimes, every year 2023–2026, nearly every signal time.
- **Signal strength doesn't rank trades:** conviction 100 −0.063R, |composite| 0.6–0.8 −0.047R vs 0–0.3 −0.095R:
  no clear gradient.
- **Cost:** net loss grows with cost (0.04–0.06R: −0.016; 0.12–0.2R: −0.133) while gross is flat (≈ +0.01), and
  wider stops cost less (stop ≥ 2% of price: −0.023R). So the `cost` filter removes the most expensive trades for a
  logical reason; it cannot make the strategy profitable because gross ≈ 0.
- **Time:** 14:00 is the worst slot (30% win, −0.110R) but 13:30 and 14:30 are better than 10:00–11:30. A blanket
  13:30 cut-off is not supported by this table; the `late` filter's 4-year test decides.
- **Stocks:** ICICIBANK, HDFCBANK, HINDUNILVR lose in both halves; with ~30 stocks some extremes are expected by
  chance, so no stock list is adopted from this.

**Conclusion:** filters can only shrink the loss toward zero by trading less. A profitable version needs a signal with
an edge before costs that is larger than ~0.1R a trade; the current pillars and blockers don't have one.

## 2026-11-18 — New signal ideas (pre-registered before any 4-year result)

The 4-year breakdown shows no edge before costs, so these are new rules, not filters. Code: `engine/signals_lab.py`
(same Zerodha charges and 20,000 / 5% sizing as live; exit 15:05; one trade per stock per day; 60/40 date split).

- **A — ORB with NIFTY:** 30-min opening range (09:15–09:40 bars); first 5-min close beyond it between 09:45 and
  13:00, only if NIFTY is on the same side of its open; stop = range width (range 0.4–2.5% of price); target 2R.
- **B — Relative strength on trend days:** at the 10:15 bar close, if NIFTY is ≥ 0.25% up (down) from its open, long
  (short) the 3 strongest (weakest) stocks since their open; stop 0.5 × daily ATR; exit 15:05.
- **C — Failed-gap fade:** |gap| ≥ 1.5%; if at the 09:45 bar close price is back through the open, trade toward the
  previous close; stop at the session extreme so far (≥ 0.4%); target = previous close.
- **D — Current engine, NIFTY-aligned:** the current engine's 4-year trades, kept only when they agree with NIFTY's
  direction since its open at the signal bar.

**Pass mark (fixed now):** mean net R > 0 in TRAIN and in TEST, TEST 95% CI lower bound > 0, ≥ 150 trades on the
4-year data. Only an idea that passes is built into the live engine; nothing is tuned after seeing results.

Smoke run on the repo's 77-day archive (not decisive, too few trades): A −0.07R (n=1192), B +0.15R (n=87),
C +0.23R (n=51), all fail the CI test.

**4-year results (Kite history, 2022-10-10..2026-11-17, 1,012 sessions, TRAIN to 2025-03-25): all four fail.**

| Idea | Trades | Gross R | Cost R | TRAIN net | TEST net [95% CI] | Verdict |
|---|---|---|---|---|---|---|
| A ORB + NIFTY | 15,088 | +0.024 | 0.115 | −0.095 | −0.085 [−0.121, −0.046] | fail |
| B Relative strength | 1,323 | +0.058 | 0.100 | −0.043 | −0.039 [−0.127, +0.043] | fail |
| C Failed-gap fade | 819 | +0.114 | 0.098 | −0.044 | +0.070 [−0.027, +0.173] | fail (TRAIN < 0) |
| D Current, NIFTY-aligned | 1,686 | +0.018 | 0.095 | −0.065 | −0.093 [−0.146, −0.042] | fail |

Only C has a gross edge larger than its charges over the whole period, but it loses in TRAIN and swings year to
year (2022 +0.42, 2023 −0.07, 2024 −0.11, 2025 +0.06, 2026 +0.06). Nothing is adopted; C is not re-tuned (that would
fit the noise). Structural point: charges ≈ 0.126% of position value, i.e. ≈ 0.1R at a 1.2% stop, so an intraday
idea needs > 0.1R gross a trade just to break even.

**Entry filters, 4-year result (Kite 5-minute, 2022-10-11..2026-11-17, 1,011 sessions):**

| Variant | TRAIN n, mean [95% CI] | TEST n, mean [95% CI] |
|---|---|---|
| none | 1391, −0.067 [−0.100, −0.034] | 1137, −0.106 [−0.149, −0.065] |
| late,chase,cost | 627, −0.048 [−0.094, −0.002] | 494, −0.078 [−0.130, −0.025] |

**Decision: keep `late,chase,cost`** — not worse than `none` on TEST (better by 0.028R) and TRAIN (better by 0.019R),
as the rule requires. With 55% fewer trades the total loss drops by about two thirds (TEST −38R vs −120R). It still
loses money (CI below zero in both halves): the filters trim the loss, they do not create an edge.

## 2026-11-19 — New signal ideas, round 2 (pre-registered before any 4-year result)

Owner chose another round of intraday ideas. Same lab, charges, sizing, 15:05 exit, split and pass mark as round 1.
Picked for fewer trades with wider stops (lower cost in R) and effects documented in intraday research:

- **E — Stock-specific overreaction fade:** at 11:00, 11:30 … 14:00, NIFTY within 0.3% of its open and the stock
  ≥ 1.0 daily ATR from its own open: trade back toward the session VWAP (target); stop 0.5 daily ATR.
- **F — NR7 breakout:** yesterday's range is the narrowest of the last 7 sessions; first 5-min close beyond
  yesterday's high/low between 09:30 and 13:00; stop = yesterday's range (≥ 0.5% of price); exit 15:05.
- **G — Gap and go with the market:** stock gap ≥ 1% with NIFTY gapping the same way; at the 09:25 bar close price
  still beyond the open in the gap's direction: trade with the gap; stop at the opposite extreme so far (≥ 0.5%).
- **H — Opening drive on unusual volume:** first-15-minute volume ≥ 2× its 20-session average and a ≥ 0.5% move
  from the open by the 09:25 close: follow it; stop at the opposite end of the first 15 minutes (≥ 0.4%).

Smoke run on the repo's 77-day archive (not decisive): E −0.25R (n=73), F −0.10R (n=269), G −0.05R (n=106),
H −0.05R (n=127); all fail.

**Round 2, 4-year results (2022-10-10..2026-11-17, 1,012 sessions): all four fail.**

| Idea | Trades | Gross R | Cost R | TRAIN net | TEST net [95% CI] |
|---|---|---|---|---|---|
| E Overreaction fade | 1,506 | −0.035 | 0.115 | −0.158 | −0.139 [−0.199, −0.081] |
| F NR7 breakout | 3,656 | −0.002 | 0.100 | −0.086 | −0.126 [−0.169, −0.081] |
| G Gap and go | 1,033 | +0.064 | 0.112 | −0.086 | −0.009 [−0.183, +0.198] |
| H Opening drive, high volume | 1,775 | +0.029 | 0.084 | −0.055 | −0.055 [−0.122, +0.012] |

**Summary after two rounds (8 ideas + the current engine, 4 years, real charges):** no rule has a gross edge that
reliably exceeds the ~0.1R charges. The largest gross edges (C +0.114, G +0.064) are unstable year to year. Nothing
adopted; no idea is re-tuned on these results.

## 2026-11-19 — Review: no live trades, but the replay finds four

**Live:** 19 checks, Kite connected, 28/28 prices, 0 signals. A bullish day (NIFTY 25,187 → 25,471 at 15:00,
+1.1%); 50 of the 57 closest candidates were longs. Most frequent blockers among them: STRUCTURE 45, ATR_RANGE 38,
CHASE 37, HAWKES 34, LATE_ENTRY 12 (after 13:30). Closest call: HINDUNILVR long at 11:30, blocked only by CHASE.

**Replay of the same day (repo archive = Yahoo bars, current rules):** 4 trades — NTPC +0.39R, TCS −0.28R,
INFY +0.25R, ONGC +0.15R: +0.062R net a trade (+0.25R). Filters off: 5 trades (adds HCLTECH 14:15, −0.32R),
−0.025R a trade. Same with archived news. So the late rule helped today; chase and cost changed nothing.

**Finding:** live and the replay disagree on the same rules. The replay lacks live inputs (Kite bars instead of
Yahoo's, option chains, futures OI), which feed the institutional pillar and STRUCTURE/HAWKES (volume). Added
`backtest --offline` and `server/replay_day.sh DATE` to replay a day on the VPS with Kite's own bars, to tell whether
the gap is the bars or the option/OI inputs. No trading rule changed: one day is not evidence, and no change from
today's review passes the 4-year bar.

**Kite-bar replay of 19 Nov (VPS, `server/replay_day.sh`):** 2 signals, 1 trade — NTPC long 10:30, +0.38R gross,
+0.31R net. Blockers: STRUCTURE 294, HAWKES 231, CHASE 135, LATE_ENTRY 87, ATR_RANGE 60.
So with Kite's bars TCS, INFY and ONGC are no longer signals: the Yahoo/Kite bar difference (mostly volume, which
drives STRUCTURE and HAWKES) explains 3 of the 4 replay trades. The remaining gap (live 0 vs replay 1, NTPC) comes
from inputs only live has: option chains and futures OI in the institutional pillar. The 4-year Kite backtests
therefore match live's bars but not those inputs; Yahoo-based runs (GitHub 60-day, 2-year hourly) are less
representative of live than the 4-year Kite runs.

## 2026-11-19 — Live scores only on tested inputs (owner approved)

`SCORING_INPUTS` (default `tested`): option chains, futures OI, NIFTY GEX and news no longer change direction, regime,
stops or blockers, live. They are still fetched and shown (option contract idea, lot size, headlines). Live now runs
the engine the 4-year Kite backtests measured (offline: bars, NIFTY, sector, VIX only), so those results apply to it.
Consequence: news-driven contradiction overrides (e.g. the distribution-trap fade) and the gamma-flip stop widening
are off live. On 19 Nov the Kite-bar replay of this engine took 1 trade (NTPC +0.31R net) where live took none.
`SCORING_INPUTS=all` restores the old behaviour. A test checks that adding those inputs leaves the score unchanged.

## 2026-11-20 — Review: two shorts on a strong up day; NIFTY-direction filter added

**Live:** 2 trades, both MOMENTUM shorts while NIFTY rallied +1.7% (25,368 → 25,799 at 15:00): ONGC 10:30
(conviction 100) −0.50R, SUNPHARMA 10:45 −0.10R gross, both closed at 15:05. 50 of the 57 closest candidates were
longs (banks: ICICI, AXIS, KOTAK, HDFC, SBIN), blocked mostly by HAWKES, CHASE and ATR_RANGE.

**Replay matches live now:** the offline replay of today with the live rules gives the same two trades at the same
prices (ONGC −0.44R, SUNPHARMA −0.09R; −0.67R net), confirming the 19 Nov tested-inputs change.

**Change:** new entry filter `nifty` (default on): long only if NIFTY is above its open at the signal bar, short only
if below (blocker `AGAINST_NIFTY`). Evidence: 4-year idea D (same rule on the unfiltered engine) was better than
without in both halves (TRAIN −0.065 vs −0.067, TEST −0.093 vs −0.106), though still negative.
**Replay of 20 Nov:** 1 trade (SUNPHARMA long 11:15, −0.08R; −0.15R net) instead of −0.67R.

**4-year check (rule fixed now):** `ENTRY_FILTERS` `late,chase,cost` vs `late,chase,cost,nifty` on the Kite history.
`nifty` stays only if TEST and TRAIN mean net R are both not worse than without it; otherwise it is removed.

**NIFTY filter, 4-year check (Kite 5-minute, 2022-10-11..2026-11-19, 1,013 sessions, 607 TRAIN):**

| ENTRY_FILTERS | TRAIN n, mean [95% CI] | TEST n, mean [95% CI] |
|---|---|---|
| late,chase,cost | 629, −0.049 [−0.093, −0.004] | 497, −0.079 [−0.131, −0.027] |
| late,chase,cost,nifty | 468, −0.022 [−0.073, +0.026] | 365, −0.080 [−0.142, −0.023] |

**Decision: remove `nifty` (default back to `late,chase,cost`).** Better on TRAIN by 0.027R but worse on TEST by
0.001R, and the rule required not worse in both. The TEST difference is noise-sized, but the rule was fixed before
the result and is applied as written. The filter stays in the code (`ENTRY_FILTERS=...,nifty` turns it on).

## 2026-11-23 — Review: two longs on a −2.2% day

**Live:** 2 trades, both MOMENTUM longs while NIFTY fell 2.2% (25,929 → 25,364 at 15:00): SUNPHARMA 11:15
(conviction 70) −0.82R, HCLTECH 13:30 (conviction 94) −0.18R gross; both closed at 15:05. 54 of the 57 closest
candidates were shorts (banks, TATASTEEL, NTPC), blocked mostly by STRUCTURE, CHASE, HAWKES and ATR_RANGE.

**Replay (archive bars):** live rules 3 trades (adds POWERGRID long −0.87R), −0.71R net a trade (−2.13R). With the
`nifty` filter: 0 trades. Second day running where every trade went against NIFTY (20 Nov: shorts on +1.7%).

**No change merged.** The `nifty` filter failed its pre-registered 4-year check on 21 Nov (TEST 0.001R a trade worse,
TRAIN 0.027R better, ~25% fewer trades). Two days in its favour do not override a 4-year test chosen in advance;
switching it on is the owner's call (`ENTRY_FILTERS=late,chase,cost,nifty` in `/etc/intraday-orders.env`).

## 2026-11-25 — Review: three longs with NIFTY, small gain; breakeven experiment registered

**24 Nov:** no live journal — the VPS was still serving 23 Nov's at 02:22 IST on the 25th, so the engine did not run
or record on the 24th (most likely no Kite login that morning).

**25 Nov live:** 19/19 checks. 3 MOMENTUM longs on an up day (NIFTY 25,658 → 25,773, high 25,952 at ~11:30):
BEL 10:45 +0.65R, NTPC 10:45 −0.02R, KOTAKBANK 11:30 −0.18R gross; ≈ +0.45R gross, ≈ +0.24R net. Replay matches
live (KOTAKBANK at 11:00 instead of 11:30). The `nifty` filter would not have changed anything today.
**What went wrong:** NTPC was +0.45R at 11:30 and gave it all back when NIFTY faded after 11:30; the stop only moves
to entry at +1R, which it never reached.

**Experiment (rule fixed now):** `EXIT_BREAKEVEN_R` 1.0 (current) vs 0.5 on the 4-year Kite history. 0.5 is adopted
only if its TEST and TRAIN mean net R are both not worse than 1.0. Replay of 25 Nov: 1.0 +0.074R/trade, 0.5 +0.077R
(NTPC exits at breakeven) — one day, not evidence. Live keeps 1.0 until the test.

**Breakeven, 4-year result (Kite 5-minute, 2022-10-11..2026-11-19, 1,013 sessions):**

| EXIT_BREAKEVEN_R | TRAIN (n=629) mean [95% CI] | TEST (n=497) mean [95% CI] |
|---|---|---|
| 1.0 | −0.049 [−0.093, −0.004] | −0.079 [−0.131, −0.027] |
| 0.5 | −0.054 [−0.096, −0.010] | −0.078 [−0.129, −0.027] |

**Decision: keep 1.0.** 0.5 is 0.001R better on TEST but 0.005R worse on TRAIN; the rule required not worse in both.
The exit level barely matters (same trades, differences of a few thousandths of R), consistent with the earlier
target and time-exit tests: exits cannot fix an entry signal with no edge.

## 2026-11-26 — Review: no trades on a choppy day

**Live:** 19/19 checks, 0 signals. NIFTY chopped in a 0.9% range (25,873 open, 25,975 high ~11:00, 25,734 low ~14:00,
25,895 at 15:00). 45 of 57 closest candidates were longs early (HDFCBANK, HINDALCO, POWERGRID, CIPLA) turning to shorts
after 13:30 (ITC, LT, BAJFINANCE, ICICIBANK); blocked mostly by STRUCTURE 45, HAWKES 43, CHASE 33, ATR_RANGE 23.
**Replay (archive Yahoo bars):** 1 trade, POWERGRID long 10:30, −0.08R gross, −0.14R net; live (Kite bars) blocked it
on STRUCTURE. Not trading a directionless day was the right outcome. First day of the carried-forward capital
(INTRADAY_CAPITAL_FROM=2026-11-26): no trades, so 27 Nov also starts at Rs20,000.
**No change:** nothing in today's data points to a rule that the 4-year tests have not already covered.

## 2026-11-26 — Wider stock list: experiment registered (owner chose the recommended rule)

**Question:** would scanning more stocks help? The owner's screener showed small/mid caps up 5–13% that the engine
never scans. Reasoning for a rule rather than 100–200 stocks: at Rs20,000 and 5% risk one trade uses ~Rs16,600 of
margin, so more stocks mostly change *which* trade is taken, not how many; non-F&O stocks have fixed 5–20% circuit
bands (stops can't fill in a freeze), less MIS leverage and wider spreads than the cost model assumes; and each live
run scales with the list (42 s for 28 stocks on the 1-CPU VPS). So: F&O stocks only, the most liquid first.

**Change:** `UNIVERSE_SET` — `core` (the 28 tested so far; live default, unchanged) or `nifty50` (core + the other
23 NIFTY 50 stocks known, 51 in all; Tata Motors left out because of its 2025 demerger).
`server/download_universe.sh nifty50` adds their 4-year Kite history on the VPS.

**Test (rule fixed now):** `UNIVERSE_SET` core vs nifty50 on the 4-year Kite history with the live rules.
`nifty50` is adopted only if its TEST and TRAIN mean net R a trade are both not worse than `core`. If it passes,
a next step of ~80 F&O stocks by turnover is tested the same way; if it fails, a wider list is not pursued.
Caveat: the backtest takes every qualifying signal, while live margin allows about one open trade at a time.

**Wider stock list, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN):**

| UNIVERSE_SET | TRAIN n, mean [95% CI] | TEST n, mean [95% CI] |
|---|---|---|
| core (28) | 632, −0.052 [−0.096, −0.009] | 501, −0.079 [−0.131, −0.027] |
| nifty50 (51) | 1096, −0.062 [−0.100, −0.025] | 896, −0.079 [−0.120, −0.041] |

**Decision: keep `core`; a wider list is not pursued.** The 23 extra stocks add ~75% more trades at the same TEST
loss a trade and a worse TRAIN loss (−0.062 vs −0.052), so the rule fails. More stocks give the engine more of the
same trades, not better ones: the limit is the signal, not the list.

## 2026-11-27 — Review: one short, with the market but on the wrong stock

**Live:** 19/19 checks, 1 trade: ONGC short 10:30 (conviction 37) at 222.93, closed 15:05 at 224.16, −0.36R gross
(≈ −0.44R net). NIFTY fell steadily all day (25,839 open → 25,597 at 15:00, −0.9%); 47 of 57 closest candidates were
shorts (INFY, KOTAKBANK, ICICIBANK, BHARTIARTL, SUNPHARMA, MARUTI), blocked mostly by HAWKES 53, STRUCTURE 43,
ATR_RANGE 34. ONGC drifted up against the market after 10:30 (222.9 → 224.2).
**Replay (archive Yahoo bars):** no ONGC short at 10:30; an ONGC long at 11:00 (+0.26R gross, +0.18R net) instead —
the same small Yahoo/Kite bar differences as before, on a stock that barely moved (range 1%).
**No change:** the direction was right (short on a down day), the stock choice was not; low conviction does not rank
trades in the 4-year breakdown, and no other rule here is untested. Capital: 26 Nov had no trades, so Monday 30 Nov
starts at Rs20,000 minus today's ONGC result.

## 2026-11-30 — Review: two longs with the market faded into the close; exit-time experiment registered

**Live:** 19/19 checks. NIFTY rose steadily (25,766 → 25,951 at 15:00, +0.7%); 56 of 57 closest candidates were longs.
2 trades, both MOMENTUM longs with the market: CIPLA 11:00 at 1455.2 (high 1466.7, +0.59R; 1463.6 at 14:00) closed
15:05 at 1453.8, −0.07R; M&M 13:00 at 3492.9 (high 3509, +0.27R) closed at 3486.9, −0.10R gross. Both gave back their
gains between 14:00 and 15:05. Replay matches (CIPLA at 10:30 instead of 11:00): −0.26R net a trade.

**Experiment (rule fixed now):** `EXIT_TIME` 15:05 (current) vs 14:30 on the 4-year Kite history (backtest only; the
order server keeps 15:05). 14:30 is adopted only if its TEST and TRAIN mean net R are both not worse than 15:05; if
adopted, the order server's exit moves to 14:30 too. Replay of 30 Nov: 15:05 −0.258R net a trade, 14:30 −0.122R —
one day, not evidence. Prior: the 4-year breakdown found EOD exits gross +0.076R, so holding longer has helped on
average.

## 2026-12-01 — Review: a short at the low of a V-shaped day

**Live:** 19/19 checks, 1 trade: CIPLA short 11:00 (conviction 100, no blockers) at 1447.7; closed 15:05 at 1462.0,
−0.74R gross (≈ −0.82R net). NIFTY fell from 26,032 to 25,864 by ~11:30 (−0.6%), then recovered to 25,965 at 15:00;
CIPLA bottomed at 1444 around 12:00 and rallied to 1462. 50 of 57 closest candidates were shorts (BHARTIARTL,
SUNPHARMA, BAJFINANCE), blocked mostly by ATR_RANGE 48 and STRUCTURE 43 — the blocks were right on a day that reversed.
**Replay (archive Yahoo bars):** 4 shorts (ICICIBANK, ONGC, CIPLA, BHARTIARTL), −0.30R net a trade at 15:05; at a
14:30 exit −0.22R (CIPLA worse at 14:30, the other three better). Live took only CIPLA (Kite bars).
**No change:** the short was taken near the day's low after a 0.6% fall; the chase filter (0.75 daily ATR) did not
catch it, but tightening it after one day would be fitting noise. The pending 4-year `EXIT_TIME` test decides the
exit question.

**Exit time, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN):**

| EXIT_TIME | TRAIN (n=632) mean [95% CI] | TEST (n=501) mean [95% CI] |
|---|---|---|
| 15:05 | −0.052 [−0.096, −0.009] | −0.079 [−0.131, −0.027] |
| 14:30 | −0.040 [−0.080, −0.002] | −0.089 [−0.136, −0.041] |

**Decision: keep 15:05.** 14:30 is better on TRAIN but 0.010R worse on TEST, so it fails the rule. The two recent days
where 14:30 looked better (30 Nov, 1 Dec) were not representative of the most recent 40% of the 4 years.
Exits tested so far (target, no target, breakeven 0.5R, exit 14:30) all move results by ≤ 0.01R a trade.

## 2026-12-02 — Review: AXISBANK short on a down day, gave back its gain

**Live:** 19/19 checks, 1 trade: AXISBANK short 10:15 (conviction 65) at 1400.8 — low 1393.7 (+0.23R) — closed 15:05
at 1406.5, −0.20R gross (≈ −0.27R net). NIFTY opened 25,806, fell to 25,633 by 10:00 and 25,537 by ~12:00, closed
25,592 (−0.8%); 53 of 57 closest candidates were shorts, blocked mostly by HAWKES 46, STRUCTURE 45, ATR_RANGE 43.
Replay matches the AXISBANK trade (−0.20R) and adds a SUNPHARMA short at 13:15 (+0.12R; Yahoo/Kite bars).
**Since live matched the tested engine (20 Nov):** 8 sessions, 12 trades, −2.66R gross (−0.22R a trade; ≈ −0.30R
net), consistent with the 4-year expectation of about −0.08R net a trade given how few trades this is.
**No change:** the trade went with the market; no rule from today has not already been tested.

## 2026-12-03 — Review: two longs on a down day, roughly flat

**Live:** 19/19 checks, 2 trades, both MOMENTUM longs while NIFTY was below its open all day (25,780 open → 25,481 low
→ 25,592 at 15:00, −0.7%): KOTAKBANK 11:00 (conviction 41) −0.19R, ONGC 13:30 (conviction 75) +0.15R gross;
−0.04R gross (≈ −0.19R net). 40 of 57 closest candidates were shorts, blocked mostly by STRUCTURE, HAWKES, ATR_RANGE.
**Replay (archive Yahoo bars):** a different single trade (BAJFINANCE short 10:15, −0.22R) — Yahoo/Kite bar
differences again. The `nifty` filter (off since its 4-year check) would have blocked both longs: −0.04R gross saved
today; on 20 and 23 Nov it would have saved more, but its 4-year TEST result was a tie, so it stays off.
**Since 20 Nov:** 9 sessions, 14 trades, −2.70R gross (−0.19R a trade). **No change.**

## 2026-12-03 — Week review and a feature study (owner: "we are losing for a week, what are we missing")

**Live since 20 Nov:** 9 sessions, 14 trades, −2.70R gross (−0.19R a trade). Recurring patterns: trades against the
market's direction (20 Nov shorts on +1.7%, 23 Nov longs on −2.2%, 3 Dec longs on −0.7%), a short at the day's low
(1 Dec), and gains given back into 15:05 (30 Nov, 2 Dec). None is a new finding: each has a 4-year test that
moved results by ≤ 0.03R a trade. The engine's gross edge over 4 years is ~0 (+0.013R); the live week matches that.

**New tool, `engine/research.py`:** instead of testing one rule at a time, it measures for every stock and session at
10:15/11:15/12:15/13:15 ten features known at that moment and the % move to 15:05, picks each feature's direction on
TRAIN, and checks whether its TEST top/bottom fifth clears the ~0.126% cost; then a ridge model on all features.

**Smoke run on the repo's 87 sessions (Yahoo bars, TRAIN to 12 Oct):** strongest and stable in both halves: NIFTY's
move since its open (IC +0.13 TRAIN / +0.21 TEST at 10:15; TEST net ≈ +0.10% a trade) and the stock's own move since
the open / position in its range / distance from VWAP (all positive: momentum, not reversal), at 10:15–11:15 only;
by 12:15 nothing clears costs. The combined model does not pay (−0.03 to −0.09R). Caution: NIFTY's move is the same
for every stock on a day, so its real sample is ~35 TEST days, not 980 observations; and idea B (relative strength
on NIFTY trend days) failed on 4 years. The 4-year run (`server/research.sh`) decides which features to build on.

**Feature study, 4-year result (Kite 5-minute, 2022-10-10..2026-11-26, 1,018 sessions, 28 stocks, 111,663
observations, TRAIN to 2025-03-28):** nothing clears costs.
- Every feature's rank correlation with the move to 15:05 is within ±0.03 in TRAIN (best TEST: NIFTY's move since
  its open, +0.05 to +0.07 from 11:15). Its TEST top-vs-bottom-fifth spread is ~0.10%, so trading it nets ≈ −0.08%
  a trade after the ~0.126% cost — the best of 40 feature/checkpoint pairs, still a loss.
- The combined model loses at every checkpoint (−0.024R to −0.062R a trade, CIs at or below zero).
- The 87-day smoke run's apparent edges (NIFTY momentum, stock momentum at 10:15–11:15) did not hold over 4 years.
**Conclusion:** with what is known during the day, the move of these 28 stocks to 15:05 is not predictable by more
than ~0.1% — less than one round trip of charges. No new intraday strategy is built from this; nothing changed live.

## 2026-12-04 — Review: one POWERGRID short, small gain (no changes, owner's instruction)

**Live:** 19/19 checks, 1 trade: POWERGRID short 10:15 (conviction 50) at 263.7, closed 15:05 at 262.6, +0.24R gross
(≈ +0.17R net). NIFTY dipped to 25,457 by ~10:00 (−0.9% from its 25,678 open), rallied to 25,743 by 11:00 and closed
25,721 (+0.2%). Replay matches exactly (+0.18R net). Candidates split 34 long / 23 short, blocked mostly by STRUCTURE,
HAWKES, CHASE, ATR_RANGE. **Since 20 Nov:** 10 sessions, 15 trades, −2.46R gross.
**No change**, as the owner decided on 3 Dec (keep the current engine running unchanged).

## 2026-12-04 — 1-minute fills: experiment registered (owner chose "1-minute history" over tick recording)

**Why:** every backtest so far fills and walks trades on 5-minute bars; Kite gives 4 years of 1-minute bars free.
Two questions: (1) are the 5-minute backtests realistic about stops/targets inside a bar? (2) can a better entry
price help — the one lever that works directly against the ~0.13% cost?

**Change (backtest only, live unchanged):** `FILL_MODE` — `5m` (as always), `1m` (same entry moment, walked on
1-minute bars), `1m_pullback` (LIMIT entry 0.2 stop-distances better than the signal price, valid 30 minutes from
the next bar; no fill = no trade; walked on 1-minute bars). `engine.download_kite --interval minute` saves to
`1m/`; `server/download_1m.sh` runs it on the VPS.

**Test (rule fixed now), 4-year Kite history, live rules:** `FILL_MODE` 5m vs 1m vs 1m_pullback.
- `1m` vs `5m` is a realism check, not a decision: if they differ by more than 0.02R a trade, the 1-minute result
  becomes the reference for future tests.
- `1m_pullback` is adopted only if its TEST and TRAIN mean net R a trade are both not worse than `1m`, and it keeps
  at least half of `1m`'s trades. If adopted, the order server's entry changes to that limit order (a separate,
  tested change).
Smoke run (stand-in 1-minute bars, 4 Dec): all three modes run; numbers not meaningful.

**1-minute fills, 4-year result (Kite, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN):**

| FILL_MODE | TRAIN n, mean [95% CI] | TEST n, mean [95% CI] |
|---|---|---|
| 5m | 632, −0.052 [−0.096, −0.009] | 501, −0.079 [−0.131, −0.027] |
| 1m | 632, −0.052 [−0.096, −0.009] | 501, −0.079 [−0.131, −0.027] |
| 1m_pullback | 237, −0.073 [−0.148, +0.001] | 181, −0.130 [−0.205, −0.059] |

**Realism check passed:** walking trades on 1-minute bars gives the same result as on 5-minute bars (same trades,
same mean to the third decimal): exits happen at fixed levels (stop, target, 15:05 open), so bar size barely
matters. The 5-minute backtests are not the problem.
**Pullback limit entry fails:** it fills only 37% of trades, and the ones it fills lose more (TRAIN −0.073 vs
−0.052, TEST −0.130 vs −0.079): the limit fills mostly when price is moving against the signal (adverse
selection). Not adopted; live entry unchanged.

## 2026-12-06 — New session timings from 7 Dec 2026; later-exit experiment registered

**Change (SEBI, per Zerodha's notice):** F&O-enabled stocks trade normally until 15:30 (was 15:15); closing auction
15:30–15:40; Zerodha squares off intraday positions at 15:20 (was 15:05 for F&O stocks).
**Impact on the app:** none required. The order server exits everything at 15:05, the last entry is 14:45 and the
engine's last checkpoint is 14:30 — all still inside the session and before Zerodha's 15:20 square-off.
**Opportunity (test first):** the 15:05 exit was chosen only because the auction began at 15:15. Most of the 4-year
history (before 3 Aug 2026) had normal trading until 15:30, so a later exit can be tested.
**Test (rule fixed now):** `EXIT_TIME` 15:05 vs 15:15 on the 4-year Kite history (15:15 leaves 5 minutes before
Zerodha's 15:20 square-off). 15:15 is adopted only if its TEST and TRAIN mean net R are both not worse than 15:05;
then the order server's EXIT_T moves to 15:15 (code change, tested and merged separately).

**15:15 exit, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN):**

| EXIT_TIME | TRAIN (n=632) mean [95% CI] | TEST (n=501) mean [95% CI] |
|---|---|---|
| 15:05 | −0.052 [−0.096, −0.009] | −0.079 [−0.131, −0.027] |
| 15:15 | −0.051 [−0.100, −0.007] | −0.069 [−0.123, −0.016] |

**Passes the rule** (TRAIN +0.001R, TEST +0.010R). **Adopted 7 Dec on the owner's go-ahead:** the exit walker, the
order server's EXIT_T and the app labels move to 15:15 (live from the next VPS update).
## 2026-12-07 — Review: first day of the new timings, no trades

**Live:** 19/19 checks, 0 signals. NIFTY drifted up (25,727 open → 25,816 at 15:00 → 25,846 at 15:25, +0.5%); 42 of
57 closest candidates were longs, blocked mostly by STRUCTURE 43, HAWKES 41, CHASE 39. Trading ran normally to 15:30
(first day of the new F&O timings); the order server still exits at 15:05 (the 15:15 change awaits the owner's go-ahead).
**Replay (archive Yahoo bars):** 2 shorts (KOTAKBANK +0.26R, HAL −0.36R): −0.125R net a trade at 15:05, −0.165R at
15:15 — live (Kite bars) took neither. One day; the 4-year test decides the exit.
**Since 20 Nov:** 11 sessions, 15 trades, −2.46R gross. **No change.**

## 2026-12-08 — Review: three longs into a fading rally (−0.93R); same-direction cap registered

**Live:** 19/19 checks, 3 trades, all MOMENTUM longs, all closed at 15:15 (first day with the 15:15 exit live):
SUNPHARMA 10:15 (conviction 74, half size) −0.37R, KOTAKBANK 10:15 (53) −0.54R, ONGC 10:30 (55) −0.02R → −0.93R gross.
NIFTY opened 25,883, rallied to ~26,110 by 11:45 (+0.9%), then faded to 25,930 at 15:15 (+0.2%). The longs were
taken after NIFTY was already +0.6% from its open. SUNPHARMA (+0.53R) and ONGC (+0.66R) went into profit and gave it
back; KOTAKBANK never went green. No stop or target was hit. At 15:05 the three would have made −0.81R (15:15 cost
0.12R today; the 4-year test favours 15:15 by +0.01R a trade, so one day changes nothing).
**Replay (archive Yahoo bars):** 4 longs at 10:15–10:30 (BHARTIARTL −0.45R, HDFCBANK −0.26R, SUNPHARMA −0.41R,
ONGC +0.06R), −0.35R net a trade. Live (Kite bars) took KOTAKBANK instead of BHARTIARTL/HDFCBANK.
**Since 20 Nov:** 12 sessions, 18 trades, −3.39R gross.

**What today shows:** three longs at once are one bet on NIFTY, not three. Nothing so far has tested a cap on
same-direction trades open together (the day rules have deliberately had no cap).

**Change (backtest option, live unchanged):** `DAY_MAX_OPEN_SAME` in the shared day rules (`engine/dayrules.py`,
used by live and the backtests): no new trade while that many trades in the same direction are still open; within a
checkpoint the strongest |composite| goes first, as always. Default 0 = no cap, so the live engine is unchanged.
**Today's replay with the cap:** 0 → 4 trades, −0.35R net a trade (−3.9% of capital at 5% risk); 1 → BHARTIARTL only,
−0.53R (−1.2%); 2 → BHARTIARTL + HDFCBANK, −0.44R (−2.8%). The cap cut the day's loss only because fewer trades ran;
the strongest-ranked long was the worst one, so the average trade got worse. One day; the 4-year test decides.

**Test (rule fixed now), 4-year Kite history, live rules:** `DAY_MAX_OPEN_SAME` 0 vs 1 vs 2. A cap is adopted only
if its TEST and TRAIN mean net R a trade are both not worse than 0 (no cap): it must pick better trades, not just
fewer. Fewer losing trades alone is not an edge. If adopted, live gets that value (separate, tested change).
**Smoke run (repo's Yahoo archive, 89 sessions 30 Jul–8 Dec, no news; not the decision):**

| DAY_MAX_OPEN_SAME | TRAIN (53 sessions) n, mean [95% CI] | TEST (36 sessions) n, mean [95% CI] |
|---|---|---|
| 0 (no cap) | 39, −0.342 [−0.525, −0.155] | 69, −0.183 [−0.295, −0.073] |
| 1 | 25, −0.432 [−0.650, −0.195] | 33, −0.115 [−0.273, +0.050] |
| 2 | 38, −0.338 [−0.527, −0.149] | 54, −0.171 [−0.297, −0.046] |

Mixed and small: cap 1 is worse in TRAIN and better in TEST; cap 2 is within noise of no cap. Every variant loses.
The 4-year run on the VPS (`server/experiment.sh DAY_MAX_OPEN_SAME 0 1 2`) decides; live stays at 0 until then.

## 2026-12-09 — Review: four shorts, small gross gain (+0.18R), roughly flat after charges; no change

**Live:** 19/19 checks, 4 trades, all MOMENTUM shorts, all closed at 15:15: NTPC 10:45 (conviction 100) +0.56R,
RELIANCE 12:45 (86) −0.33R, M&M 13:15 (66) −0.23R, SBIN 13:15 (44) +0.18R → +0.18R gross; charges ≈ 0.08R a trade,
so ≈ −0.1R net. NIFTY opened 25,924, peaked ~26,030 at 09:45, slid to ~25,865 by 14:15 and was 25,913 at 15:15 (≈ 0%).
The early short (NTPC) worked; RELIANCE reached +0.54R near 13:30 and gave it back in the 14:15–15:15 bounce; M&M never
got past +0.05R. At 15:05 the four would have made +0.15R (15:15 better by 0.03R today).
**Replay (archive Yahoo bars):** 5 shorts (NTPC +0.59R, RELIANCE at 11:15 −0.15R, ITC −0.12R, M&M −0.22R, SBIN
+0.18R), −0.03R net a trade. Live (Kite bars) took RELIANCE at 12:45 and not ITC.
**Since 20 Nov:** 13 sessions, 22 trades, −3.21R gross.

**What today points to, and why nothing changes:**
- Later entries lost — but the 4-year breakdown (18 Nov) found 13:30 and 14:30 entries better than 10:00–11:30; an
  earlier cut-off is not supported, so it is not re-tested on one day's evidence.
- RELIANCE gave back a +0.54R gain (as SUNPHARMA/ONGC on 8 Dec) — but every exit change tested over 4 years (2R
  target, no target, breakeven 0.5R, 14:30 exit, 15:15 exit) moved results by ≤ 0.01R a trade.

**Pending `DAY_MAX_OPEN_SAME` experiment, today's replay:** 0 (as live) 5 trades, −0.03R net a trade; 1 → NTPC only,
+0.51R; 2 → NTPC + RELIANCE, +0.14R. Two days together: no cap −0.17R a trade (9 trades), cap 1 −0.01R (2), cap 2
−0.15R (4) — 8 Dec went against the cap, 9 Dec for it. Two days are not evidence; the 4-year VPS run decides under
the rule fixed on 8 Dec. Live stays at 0 until then.

**Same-direction cap, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN):**

| DAY_MAX_OPEN_SAME | TRAIN mean [95% CI] | TEST mean [95% CI] |
|---|---|---|
| 0 (no cap, live until now) | n=632, −0.051 [−0.100, −0.007] | n=501, −0.069 [−0.123, −0.016] |
| 1 | n=415, −0.051 [−0.108, +0.003] | n=307, −0.057 [−0.115, −0.001] |
| 2 | n=567, −0.051 [−0.102, −0.004] | n=433, −0.068 [−0.118, −0.018] |

**Passes the rule** (fixed 8 Dec: TEST and TRAIN mean net R a trade both not worse than no cap). Cap 1: TRAIN equal
to the third decimal, TEST +0.012R. Cap 2 also passes but only by +0.001R on TEST; between two passing values (not
specified in advance) the larger TEST gain is taken — disclosed as a small extra choice made on TEST.
**What it does and doesn't do:** the average trade is no worse, and there are 34–39% fewer trades, so fewer charges
and smaller bad days (one bet on the market instead of several). It is not an edge: every variant still loses after
charges and the CIs overlap almost completely.
**Adopted (live from the next VPS update, after the owner's go-ahead):** `DAY_MAX_OPEN_SAME` default 1 in
`engine/config.py` (live journal and every backtest/replay use it through `engine/dayrules.py`); the order server
acts only on journal entries, so it follows. App: blocked signals show "one open" / "a trade this way is already open".
Replays with the new default: 8 Dec BHARTIARTL only (−0.53R net), 9 Dec NTPC only (+0.51R net).

## 2026-12-09 — Fed decision tonight: post-Fed sessions checked on the 4-year history (no live change)

**Event:** the US Fed (FOMC) announces its decision on 9 Dec at 14:00 US Eastern = 00:30 IST 10 Dec, so 10 Dec is the
first NSE session to react (markets reportedly expect a quarter-point hike). The engine has no event-day handling:
scoring uses bars, NIFTY/sector and India VIX only, entries start at 10:05 (after the first 45 minutes), risk per trade
is fixed in rupees by the stop distance, and the daily loss limit caps the day.
**Change (analysis only, live unchanged):** `engine/events.py` lists every FOMC decision date since Nov 2022
(federalreserve.gov calendar); `engine.analyze` adds "after Fed decision" (the first NSE session after each decision
vs all others, TRAIN/TEST halves) and NIFTY's own behaviour on those sessions (median opening gap, day range,
open-to-close move, 09:15–10:00 range). `server/analyze.sh fresh` reruns the backtest with today's settings.
**Smoke run (repo archive, 90 sessions):** 3 post-Fed sessions, 1 trade (+0.29R) — too few to mean anything.
**Rule for 10 Dec (fixed now, before the 4-year result):** on the cached 4-year trades (≈ 33 post-Fed sessions),
sit out the post-Fed session (Stop everything in the app between 09:15 and 10:00; it only lasts that day) only if
post-Fed trades' mean net R is worse than other trades' in BOTH the TRAIN and TEST halves. Otherwise trade normally.
With only ~80 post-Fed trades this is weak evidence either way (both halves agreeing by chance is ~25% likely), so
it decides one day only; a permanent Fed-day rule needs its own engine option and a pre-registered 4-year test.

**Result (cached 4-year trades, 2022-10-11..2026-11-17, 1,011 sessions, 2,528 trades; settings of 18 Nov):**

| Sessions | Trades | Mean net R [95% CI] | TRAIN | TEST |
|---|---|---|---|---|
| other | 2,459 | −0.084 [−0.111, −0.058] | −0.066 | −0.106 |
| post-Fed (33 sessions) | 69 | −0.099 [−0.202, +0.001] | −0.103 | −0.094 |

NIFTY on post-Fed sessions (medians, % of price): opening gap 0.32 vs 0.23 on other days, day range 0.79 vs 0.83,
open-to-close 0.40 vs 0.38, 09:15–10:00 range 0.44 vs 0.44.
**Decision for 10 Dec: trade normally.** Post-Fed trades were worse in TRAIN (−0.103 vs −0.066) but not in TEST
(−0.094 vs −0.106), so the rule fixed in advance says don't sit out; the difference is well inside the noise (69
trades, CI ±0.1R). NIFTY opens with a slightly larger gap after a Fed decision, but the day is not wider and the first
45 minutes are the same; the engine's first entry is at 10:05, after the gap. No Fed-day rule is added.

## 2026-12-10 — Review: one long against a falling market (−0.56R); breadth experiment registered

**Live (first day with the one-open-per-direction cap; day after the Fed's quarter-point hike):** 19/19 checks,
1 trade: SBIN long 11:30 (conviction 53) at 1140.6, closed 15:15 at 1131.1, −0.56R gross (best +0.08R, worst −0.77R;
−0.59R at 15:05). NIFTY opened flat after the Fed (25,900 vs 25,913 the evening before; India VIX 14.45 → 14.54) and
slid all day to ~25,760 (−0.5%). 55 of the 57 closest candidates leaned short, blocked mostly by HAWKES 52,
STRUCTURE 46, CHASE 27. The cap did not act (one signal all day).
**Replay (archive Yahoo bars):** 1 trade, HINDUNILVR short 10:15 −0.17R (−0.25R net). Live (Kite bars) took SBIN
long instead. **Since 20 Nov:** 14 sessions, 23 trades, −3.77R gross.

**What went wrong:** third time (20 Nov, 23 Nov, 10 Dec) the day's trades went against where the whole market was
leaning. The NIFTY-direction filter (`nifty`) already failed its 4-year test on 21 Nov (TEST −0.001R, TRAIN +0.027R),
so it is not re-tested. A related but different measure has never been tested: the engine's own breadth — how many
of the scanned stocks lean long vs short at that checkpoint. At 11:30 today 9 leaned short and 3 long (−0.50).
Disclosure: breadth is correlated with NIFTY's direction, so this is a close cousin of a failed idea; the rule below
is fixed in advance and applied as written.

**Change (backtest option, live unchanged):** `DIRECTION_BREADTH` (default `off`). `on` = take a long only if at
least as many scanned stocks lean long as short at that checkpoint (a short: the reverse; a tie is allowed). Each
backtest trade now carries `breadth` = (long − short) / (long + short) at its checkpoint.
**Today's replay:** off and on identical (the replay's HINDUNILVR short agreed with breadth −0.73); the live SBIN long
at 11:30 (breadth −0.50) would have been blocked.
**Test (rule fixed now), 4-year Kite history, live rules (incl. the cap):** `DIRECTION_BREADTH` off vs on. `on` is
adopted only if its TEST and TRAIN mean net R a trade are both not worse than `off`; then live gets it (separate,
tested change, with the owner's go-ahead).
**Smoke run (repo's Yahoo archive, 91 sessions 30 Jul–10 Dec, no news; not the decision):** off TRAIN n=26 −0.417R,
TEST n=34 −0.102R; on TRAIN n=21 −0.317R, TEST n=26 −0.123R. Better in TRAIN, worse in TEST — the same split the
`nifty` filter showed. The 4-year run on the VPS (`server/experiment.sh DIRECTION_BREADTH off on`) decides.

**Breadth, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN; live rules incl. cap 1):**

| DIRECTION_BREADTH | TRAIN n, mean [95% CI] | TEST n, mean [95% CI] |
|---|---|---|
| off (live) | 415, −0.051 [−0.108, +0.003] | 307, −0.057 [−0.115, −0.001] |
| on | 353, −0.043 [−0.100, +0.011] | 264, −0.064 [−0.123, −0.006] |

**Decision: keep `off`.** Better in TRAIN by 0.008R but worse in TEST by 0.007R; the rule required not worse in both.
Same split as the `nifty` filter (21 Nov): siding with the market's direction helped in the older 60% of the history
and hurt in the most recent 40%. The `off` row equals the cap-1 result of 9 Dec, confirming the run used live settings.
Market-direction filters (NIFTY, breadth) are now both tested and rejected; not re-tested in another form.

## 2026-12-11 — Review: one long with a rally, flat (−0.03R); no change

**Live:** 19/19 checks, 1 trade: RELIANCE long 11:00 (conviction 53) at 1284.2, closed 15:15 at 1283.6, −0.03R gross
(≈ −0.11R net; best +0.33R, worst −0.54R). NIFTY gapped down (25,760 the evening before → 25,590 open, −0.7%), then
rallied most of the day to ~25,930 at 15:15 (+1.3% from the open). 37 of the 57 closest candidates leaned long; blocked
mostly by HAWKES 45, STRUCTURE 37, CHASE 29. The cap did not act (one signal).
**Replay (archive Yahoo bars):** 1 trade, BAJFINANCE short 10:15, stopped at −1.0R (−1.07R net) as the market
reversed up; live (Kite bars) did not take it. **Since 20 Nov:** 15 sessions, 24 trades, −3.80R gross.

**No change.** Today's shape (gap down, then a reversal up) is already covered: the opening gap was one of the 4-year
feature-study inputs (no predictive value), and the failed-gap fade (C) and gap-and-go (G) ideas found no edge after
charges. Market-direction filters (NIFTY, breadth) and exit changes were tested and rejected. Nothing new to test.

## 2026-12-14 — Review: one flat long (−0.04R); cost-threshold experiment registered

**Live:** 19/19 checks, 1 trade: M&M long 12:30 (conviction 73) at 3517.0, closed 15:15 at 3514.6, −0.04R gross
(≈ −0.1R net; best +0.13R, worst −0.24R; the 12:45 signal was M&M again, already in the journal). NIFTY opened higher
(25,989 vs 25,929 on Friday), fell to ~25,813 by 12:15 and closed ~25,865 at 15:15 (−0.5% from the open); 41 of the
57 closest candidates leaned short (HAWKES 46, STRUCTURE 43, CHASE 23). India VIX 14.84 → 14.95.
**Replay (archive Yahoo bars):** 1 trade, JSWSTEEL long 10:15, −0.73R (−0.81R net); live (Kite bars) did not take it.
**Since 20 Nov:** 16 sessions, 25 trades, −3.84R gross (≈ −6R after charges at ~0.08–0.1R a trade).

**What the record says:** before charges the engine is about flat (4-year: +0.013R a trade); charges (~0.1R) are the
loss. The `cost` filter (no entry when the round trip's charges exceed `COST_MAX_R` = 0.10R at the order server's
sizing) was set on 18 Nov and never tuned. Charges are mostly a % of turnover, so a lower limit keeps only trades with
wider stops (in % of price). The 4-year breakdown of 18 Nov showed net loss shrinking with cost (0.04–0.06R: −0.016R a
trade; 0.12–0.2R: −0.133R) while gross stayed flat.
**Change (backtest option, live unchanged):** `COST_MAX_R` reads an env override (default 0.10 as live).
**Today's replay:** 0.10 → JSWSTEEL long (cost 0.087R) −0.81R net; 0.08 and 0.06 → JSWSTEEL skipped, so the
direction lock no longer blocks an HCLTECH short at 12:00 (cost 0.059R), +0.14R net. One day.
**Test (rule fixed now), 4-year Kite history, live rules:** `COST_MAX_R` 0.10 vs 0.08 vs 0.06. A lower limit is
adopted only if its TEST and TRAIN mean net R a trade are both not worse than 0.10; if both pass, the one with the
better TEST mean is taken. Then live gets it (separate, tested change, with the owner's go-ahead).
**Smoke run (repo's Yahoo archive, 93 sessions 30 Jul–14 Dec; not the decision):** 0.10 TRAIN n=27 −0.391R, TEST
n=35 −0.162R; 0.08 TRAIN n=6 −0.160R, TEST n=30 −0.160R; 0.06 TRAIN n=0, TEST n=10 −0.121R. A lower limit removes
most trades in calm stretches (Aug–Oct here), so a mean over a handful of trades would decide the test by luck.
**Rule addition (made after this smoke run, before the 4-year result):** a lower limit must also keep at least half
of 0.10's trades in BOTH TRAIN and TEST (as the 1-minute pullback rule of 4 Dec did).

**Cost limit, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN; live rules):**

| COST_MAX_R | TRAIN n, mean [95% CI] | TEST n, mean [95% CI] |
|---|---|---|
| 0.10 (live) | 415, −0.051 [−0.108, +0.003] | 307, −0.057 [−0.115, −0.001] |
| 0.08 | 173, −0.023 [−0.092, +0.044] | 135, −0.038 [−0.114, +0.036] |
| 0.06 | 39, −0.009 [−0.144, +0.126] | 53, −0.093 [−0.198, +0.018] |

**Decision under the rule as written: keep 0.10.** 0.08 is better per trade in both halves (TRAIN +0.028R, TEST
+0.019R) but keeps only 42% (TRAIN) and 44% (TEST) of 0.10's trades, below the at-least-half guard added on 14 Dec;
0.06 fails both the guard and TEST. Disclosure: without that guard 0.08 would pass. What 0.08 would mean: on the TEST
period, total ≈ −5.1R (135 × −0.038) vs −17.5R (307 × −0.057) — much less lost, mostly by trading less; still no edge
(every CI includes or sits below zero). Changing the limit anyway is the owner's call, recorded as a departure from
the pre-registered rule.

## 2026-12-15 — Review: one long, +0.46R gross; first day the cap acted; no change

**Live:** 19/19 checks, 1 trade: HAL long 11:30 (MOMENTUM, conviction 62) at 5445.0, closed 15:15 at 5488.0,
+0.46R gross (charges ≈ 0.074R, so ≈ +0.39R net; worst −0.09R, best +0.53R). NIFTY opened ~26,006 (prev close
25,886), fell to ~25,875 by 10:45, rallied to ~25,996 at 13:15 and closed ~25,931 at 15:15. India VIX 14.95 → 14.3.
33 of the 57 closest candidates leaned long; blocked mostly by HAWKES 48, STRUCTURE 42, CHASE 25, LATE_ENTRY 12.
**The same-direction cap acted for the first time live:** LT long at 12:30 was blocked only by DAY_SAME_OPEN (HAL
open). On the archive bars LT moved +0.8% from the next open to 15:15 (worst −0.26%, best +1.04%); with a stop like
HAL's (1.7% of price) that is about +0.5R gross forgone. At 13:15 and 13:30 LT was also blocked by CHASE and COST.
**Replay (archive Yahoo bars):** 0 trades; live (Kite bars) took HAL. Replay and live have now differed on 11, 14 and
15 Dec because the repo archive holds Yahoo bars while live and the 4-year tests use Kite bars.
**Since 20 Nov:** 17 sessions, 26 trades, −3.38R gross.

**No change.** A winning day gives no reason to change rules. The cap's forgone LT gain is one day against a 4-year
test that already counted such misses (cap 1: TEST −0.057R vs −0.069R a trade with fewer trades). Nothing new to test.

## 2026-12-16 — Review: one short on a falling day, −0.34R; the cap blocked two winners; no change

**Live:** 19/19 checks, 1 trade: BHARTIARTL short 10:30 (MOMENTUM, conviction 92) at 2005.8, closed 15:15 at 2016.4,
−0.34R gross (charges ≈ 0.082R, so ≈ −0.42R net; best +0.04R, worst −0.53R). NIFTY fell most of the day: prev close
25,940, open ~25,791, ~25,653 at 15:15 (−1.1%). India VIX 14.2 → 14.5. 51 of the 57 closest candidates leaned short;
blocked mostly by STRUCTURE 44, HAWKES 35, CHASE 31, LATE_ENTRY 12.
**The cap blocked two shorts while BHARTIARTL was open:** TCS at 11:15 and RELIANCE at 11:30 (DAY_SAME_OPEN their only
blocker). On the archive bars, from the next open to 15:15: TCS +0.59% (replay +0.30R gross), RELIANCE +1.19% (with a
stop like TCS's, 2.0% of price, about +0.6R). Together about +0.9R gross forgone; the day would have been ≈ +0.5R
gross instead of −0.34R.
**Replay (archive Yahoo bars):** 1 trade, TCS short 11:15, +0.30R (+0.24R net); live (Kite bars) signalled
BHARTIARTL first, which then held the one short slot. **Since 20 Nov:** 18 sessions, 27 trades, −3.72R gross.

**No change.** Two days in a row the cap blocked later winners (LT on 15 Dec, TCS and RELIANCE today). That is the
cost the 4-year test already counted: cap 1 removed 34–39% of trades and still came out no worse per trade (TEST
−0.057R vs −0.069R). Two days are too few to reverse a test over ~1,000 sessions, and judging a filter by the days it
hurt is the selective reading the pre-registered rules exist to prevent. Variants that would have helped today
(swap to a stronger later signal, allow a second trade while the first is open) are fitted to these two days; not
registered.

## 2026-12-16 — Same-direction cap removed at the owner's request (back to no cap)

**Change (live):** `DAY_MAX_OPEN_SAME` default 1 → 0. Every signal that passes the filters is taken again, as before
9 Dec; the direction lock and the −2R daily loss limit stay. The option stays available for experiments.
**Owner's decision, a departure from the pre-registered result**, recorded as such: the cap passed its 4-year test
(cap 1 TRAIN −0.051R n=415 vs no cap −0.051R n=632; TEST −0.057R n=307 vs −0.069R n=501), and its live record is 6
sessions (9–16 Dec). The owner chose to remove it after it blocked later winners on 15 Dec (LT) and 16 Dec (TCS,
RELIANCE). What to expect: about 1.5–1.6× as many trades and charges; the 4-year TEST mean was 0.012R a trade worse
without the cap; neither setting has an edge after charges.
**Backtest on today's data, no cap (archive Yahoo bars):** 16 Dec — TCS short 11:15 +0.30R and RELIANCE short 11:30
+0.78R gross (avg +0.47R net); with the cap only TCS was taken. 15 Dec — no trade either way on these bars.
Live check: a TCS short at 11:15 is now allowed while a BHARTIARTL short is open.

## 2026-12-17 — Review: one long, +0.29R; direction-lock experiment registered

**Live (first day with no same-direction cap):** 19/19 checks, 1 trade: CIPLA long 10:15 (MOMENTUM, conviction 63) at
1520.4, closed 15:15 at 1526.3, +0.29R gross (charges ≈ 0.088R, so ≈ +0.20R net; worst −0.18R, best +0.54R). The
pharma index rose all day (+1.6%). NIFTY: prev close 25,651, open ~25,596, low ~25,511 at 09:45, ~25,642 at 15:15.
India VIX 14.55 → 14.2. Closest candidates: 30 short, 27 long (STRUCTURE 47, HAWKES 39, CHASE 21, LATE_ENTRY 12).
**Missed:** ITC long — live saw it at 12:00 after a jump (CHASE); on the archive bars it signalled at 11:45 and hit its
2R target. TCS short 12:30 — blocked only by the direction lock (day's first trade was long); from the next open to
15:15 it fell 1.59% (worst −0.32%), about +0.8R with a 2% stop.
**Replay (archive Yahoo bars):** CIPLA long +0.33R and ITC long +2.0R (target), avg +1.07R net.
**Since 20 Nov:** 19 sessions, 28 trades, −3.43R gross.

**Why test the direction lock:** it went live on 9 Nov on in-sample evidence only (trades against the day's first
signal averaged −0.13R on the same 69 sessions it was found on; see 9 Nov). It has never been tested on the 4-year
Kite history; every 4-year run since then used it as part of the live rules.
**Change (backtest option, live unchanged):** `DAY_DIRECTION_LOCK` = `on` (default, live) / `off`. With `off`, the
daily loss limit still applies. Test added.
**Today's replay:** `on` → CIPLA, ITC (2 trades, +1.07R net avg); `off` → also INFY short 13:30, +0.12R (3 trades,
+0.73R net avg). The TCS short is not in the replay (Yahoo bars).
**Test (rule fixed now), 4-year Kite history, live rules (no cap):** `DAY_DIRECTION_LOCK` on vs off. `off` is adopted
only if its TEST and TRAIN mean net R a trade are both not worse than `on`. No minimum-trades guard is needed (`off`
can only add trades). Then live changes only with the owner's go-ahead.
**Smoke run (repo's Yahoo archive, 96 sessions 30 Jul–17 Dec, 57 TRAIN; not the decision):** on TRAIN n=48 −0.340R,
TEST n=76 −0.138R; off TRAIN n=64 −0.238R, TEST n=95 −0.133R. `off` is better in both, but by a hair in TEST and on
few trades.

**Direction lock, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN; live rules, no cap):**

| DAY_DIRECTION_LOCK | TRAIN n, mean [95% CI] | TEST n, mean [95% CI] |
|---|---|---|
| on (live) | 632, −0.051 [−0.100, −0.007] | 501, −0.069 [−0.123, −0.016] |
| off | 777, −0.059 [−0.098, −0.020] | 646, −0.076 [−0.118, −0.034] |

**Decision: keep `on`.** `off` is worse in both halves (TRAIN −0.008R, TEST −0.007R a trade) and adds ~23–29% more
trades, so more charges. The `on` row equals the no-cap row of the 8 Dec cap test, confirming the run used live
settings. The 9 Nov in-sample finding (trades against the day's first signal do worse) holds on the 4-year history,
though the gap is small. Not re-tested in another form.

## 2026-12-18 — Review: one flat long (+0.01R); HAWKES-gate experiment registered

**Live:** 19/19 checks, 1 trade: DRREDDY long 12:00 (MOMENTUM, conviction 78) at 1381.9, closed 15:15 at 1382.1,
+0.01R gross (charges ≈ 0.08R, so ≈ −0.07R net; worst −0.36R, best +0.41R). A steady up day: NIFTY prev close
25,663, ~25,588 at 09:15, ~25,797 at 15:15 (+0.5%); India VIX 14.17 → 13.4 (falling all day). 51 of the 57 closest
candidates leaned long, blocked mostly by HAWKES 50, CHASE 38, STRUCTURE 37, LATE_ENTRY 12, COST 11.
**Single-blocker near misses:** SUNPHARMA long 10:30 (CHASE only), +2.09% from the next open to 15:15 (about +1R);
RELIANCE long 10:45 (HAWKES only), −0.24% (the gate was right).
**Replay (archive Yahoo bars):** 1 trade, ICICIBANK long 10:45, −0.22R (−0.30R net); live took DRREDDY instead.
**Since 20 Nov:** 20 sessions, 29 trades, −3.42R gross.

**Why test the HAWKES gate:** it is the most frequent blocker on almost every day (here 50 of 57 near misses) and it
has never been tested on its own: it came with the original engine (a MOMENTUM/BREAKAWAY signal needs a Hawkes
branching ratio ≥ 0.15 or a surge in its direction). Today is not evidence for removing it (its one sole-blocker case
lost); the reason is that the engine's most active gate is untested.
**Change (backtest option, live unchanged):** `HAWKES_GATE` = `on` (default, live) / `off`. Tests added.
**Today's replay:** `on` → 1 trade (ICICIBANK, −0.30R net); `off` → 13 trades, 10 winners, avg +0.16R net (+2.1R in
total at equal risk). One trending day.
**Smoke run (repo's Yahoo archive, 97 sessions 30 Jul–18 Dec, 58 TRAIN; not the decision):** on TRAIN n=48 −0.340R,
TEST n=77 −0.140R; off TRAIN n=245 −0.037R, TEST n=292 −0.072R. Per trade `off` is better in both; but it takes ~5×
the trades, so in total TEST is worse (≈ −21.0R vs −10.8R) while TRAIN is better (≈ −9.1R vs −16.3R).
**Test (rule fixed now, after the smoke run and before the 4-year result), 4-year Kite history, live rules:**
`HAWKES_GATE` on vs off. `off` is adopted only if, in BOTH TRAIN and TEST, (a) its mean net R a trade is not worse
than `on` and (b) its total net R (n × mean) is not worse than `on`. (b) is needed because the means are negative:
more trades at a slightly better mean can still lose more in total. Disclosure: (b) was added after seeing the smoke
run, where it is what fails.
**Before any live use:** `off` means about 5 trades a day, often at the same time. At 5% risk a trade that can put
25%+ of capital at risk at once, and the order server's margin per position would also have to fit. Sizing would
need its own decision; a pass alone does not switch it on.

**HAWKES gate, 4-year result (Kite 5-minute, 2022-10-11..2026-11-26, 1,017 sessions, 610 TRAIN; live rules):**

| HAWKES_GATE | TRAIN n, mean [95% CI], total | TEST n, mean [95% CI], total |
|---|---|---|
| on (live) | 632, −0.051 [−0.100, −0.007], ≈ −32.2R | 501, −0.069 [−0.123, −0.016], ≈ −34.6R |
| off | 2,671, −0.078 [−0.107, −0.047], ≈ −208.3R | 1,855, −0.074 [−0.112, −0.037], ≈ −137.3R |

**Decision: keep `on`.** `off` fails both parts of the rule in both halves: the mean is worse (TRAIN −0.027R, TEST
−0.005R a trade) and, at ~4× the trades, the total is far worse. The `on` row equals the earlier live-settings runs
(632 / 501), confirming the run used live settings. The gate removes trades that are worse on average than the ones it
keeps; the smoke run's better per-trade mean for `off` did not hold on the Kite history. Not re-tested in another form.

## 2026-12-21 — Review: three shorts on a falling day, +0.92R gross; no change

**Live:** 19/19 checks, 3 trades, all shorts with the market, all closed 15:15:
SBIN 12:15 (conviction 87) +0.70R (best +0.88R, worst −0.08R); KOTAKBANK 12:30 (78) −0.03R (best +0.27R, worst
−0.20R); RELIANCE 13:30 (82) +0.25R (best +0.29R, worst −0.04R). +0.92R gross; charges ≈ 0.08R a trade, ≈ +0.68R net.
NIFTY: prev close 25,808, open ~25,730, ~25,542 at 15:15 (−1.0%). India VIX 13.38 → 13.6. 51 of the 57 closest
candidates leaned short (STRUCTURE 48, HAWKES 39, CHASE 21, LATE_ENTRY 12). SBIN and RELIANCE were blocked by
STRUCTURE alone several times before they qualified.
**No cap helped a little today:** with the old cap 1, KOTAKBANK and RELIANCE would have been blocked while SBIN was
open (+0.70R gross instead of +0.92R).
**Replay (archive Yahoo bars):** 2 trades, both longs — BHARTIARTL 11:00 −0.32R, HCLTECH 12:30 +0.12R; the first
long then blocked the shorts by the direction lock. The Yahoo replay has now differed from live on most days since
11 Dec, so for a day's comparison the Kite-bar replay on the VPS (`server/replay_day.sh DATE`, since 19 Nov) is the
one to use. **Since 20 Nov:** 21 sessions, 32 trades, −2.50R gross.

**No change.** A day that worked as designed gives no reason to change rules. The remaining untested gate, STRUCTURE,
is not registered: the HAWKES result (21 Dec) showed the engine's gates remove trades that are worse on average, and
testing gate after gate raises the chance that one passes by luck.

**Kite-bar replay of 21 Dec (VPS, `server/replay_day.sh`):** the same 3 trades as live, at the same times and prices:
SBIN short 12:15 1093.4 → 1081.0 (+0.61R), KOTAKBANK short 12:30 519.65 → 519.9 (−0.03R), RELIANCE short 13:30
1235.0 → 1230.2 (+0.18R); avg +0.25R gross, +0.18R net. Live and the backtest agree on Kite bars, so the earlier
mismatches came from the Yahoo bars. The R values differ from live (+0.70 / −0.03 / +0.25) only because the replay's
stop distances differ (SBIN ≈ 20.2 vs 17.67 live; RELIANCE ≈ 27.1 vs 19.02), so the same price move is a smaller R.

## 2026-12-22 — Review: DRREDDY long −0.58R (real trade closed flat by a stop-order network error); two fixes

**Live:** 19/19 checks, 1 signal: DRREDDY long 11:00 (MOMENTUM, conviction 60) at 1331.7; the journal (holding to
15:15) shows −0.58R gross (≈ −0.65R net). A falling day: NIFTY prev close 25,554, low ~25,280 at 12:45, ~25,434 at
15:15 (−0.5%); 53 of the 57 closest candidates leaned short. The long was against the market; the direction lock then
blocked an HDFCBANK short at 11:45, which would have lost (−0.53% to 15:15), so the lock was right.
**The real trade:** bought 38 at 1,331.50 (11:06:05); sending the stop-loss failed with `network: URLError` (it never
reached Kite: no DRREDDY stop in the day's Kite order book); by design the server closed at once, sold at 1,331.90
(11:06:24), −₹39.07 after ₹54.27 charges. Held, it would have lost about 0.6R.
**Replay (archive Yahoo bars):** HINDUNILVR short 10:15 +0.26R, NTPC short 11:15 +0.07R; live (Kite bars) signalled
DRREDDY instead. The Kite-bar replay (`server/replay_day.sh`) is the comparison to use.

**Fix 1 — order server (`server/orders_server.py`):** a stop order that fails with a network error is tried again up to
`SL_RETRIES` = 3 times, `SL_RETRY_WAIT` = 2 s apart (at most ~8 s without an exchange stop). Before each retry it looks
in Kite's order book for a pending stop of its own for that trade (a send whose reply was lost) and uses it, so a stop
is never placed twice. If the price reaches the stop level meanwhile, the trade is closed at once. A non-network
refusal, or the last retry failing, closes the trade as before; closing while a retry is pending cancels any such
stop found at Kite. 5 new order-server tests.
**Fix 2 — journal archive (`engine/archive.py`):** the 21 Dec journal (19 checks, 3 trades, +0.92R) was overwritten
that night by a 1-check, 0-trade copy: a Pages build after the close (23:43 IST, triggered by a merge) wrote a
near-empty journal, and the nightly archive used it because the VPS copy could not be reached at that moment.
7 Dec (19 checks, 0 trades) was lost the same way. `save_journal` now never replaces a saved day with a copy that has
fewer checks or entries; both days are restored from git history. 1 new test. All other saved days match their
fullest version in history.

**Why the record is negative (owner's question), from the restored journals, 4 Nov–22 Dec, 60 trades:**

| Period | Trades | Gross R a trade | Net R a trade (95% CI) | Net total |
|---|---|---|---|---|
| All (4 Nov on) | 60 | −0.109 | −0.183 [−0.283, −0.087] | −10.95R |
| Real money (26 Nov on) | 26 | −0.073 | −0.153 [−0.286, −0.011] | −3.98R |
| Since the 15:15 exit (7 Dec on) | 18 | −0.034 | −0.115 [−0.283, +0.065] | −2.07R |

No unwanted change: the live settings are exactly those decided (scoring on tested inputs; late, chase and cost
filters, cost limit 0.10R; direction lock and −2R day limit on; HAWKES gate on; no same-direction cap; stop 2×, target
2R, breakeven at 1R, exit 15:15; 28-stock core list). Every other idea since 9 Nov was tested and stayed off. The 4-year
test of these rules expects about −0.06R a trade after charges (no edge; charges ≈ 0.08R a trade exceed a gross
≈ +0.01R). Live has been worse (−0.18R), below the 4-year expectation's range on 60 trades, though the last 18
(since 7 Dec) are closer (−0.12R).

## 2026-12-23 — Review: three longs on a choppy day, +0.51R gross; no change

**Live:** 19/19 checks, 3 trades, all longs, all closed 15:15: HINDUNILVR 10:45 (conviction 69) +0.58R (best +0.59R,
worst −0.35R); SBIN 12:45 (60) −0.11R (best +0.31R, worst −0.20R); BHARTIARTL 12:45 (46) +0.04R (best +0.18R, worst
−0.26R). +0.51R gross; charges ≈ 0.08R a trade, ≈ +0.27R net. NIFTY flat and choppy: prev close 25,446, ~25,366 at
11:45, ~25,495 at 14:15, ~25,445 at 15:15; India VIX 13.33 → 13.1. Closest candidates 34 short / 23 long (STRUCTURE
46, HAWKES 46, CHASE 25, LATE_ENTRY 12). The two 12:45 longs came as NIFTY turned up from its low; neither ran.
**Replay (archive Yahoo bars):** SBIN short 10:15 −0.12R, NTPC short 11:15 +0.49R; not comparable with live (Kite).
**Live record (journal, after estimated charges):** all since 4 Nov 63 trades, −0.170R a trade (−10.69R); real
money since 26 Nov 29 trades, −0.128R (−3.71R); since the 15:15 exit (7 Dec) 21 trades, −0.086R (−1.80R), gross
−0.005R: about break-even before charges, as the 4-year test expects.

**No change.** Nothing in today's trades points to an untested idea. The record since 7 Dec is in line with the
4-year expectation (≈ −0.06R a trade after charges): the engine is about flat before charges and the charges are the
loss.

## 2026-12-24 — Review: four shorts on a falling day, +0.49R gross; no change

**Live:** 19/19 checks, 4 trades, all shorts with the market, all closed 15:15: CIPLA 10:15 (conviction 100) +0.33R
(best +0.38R, worst −0.34R); AXISBANK 10:30 (49) +0.01R (best +0.22R, worst −0.31R); INFY 11:30 (90) +0.14R (best
+0.34R, worst −0.05R); TCS 11:45 (100) +0.01R (best +0.35R, worst −0.09R). +0.49R gross; charges ≈ 0.06–0.09R a
trade, ≈ +0.20R net. NIFTY: prev close 25,460, open ~25,490, slid to ~25,269 at 15:15 (−0.75%); India VIX 13.06 →
12.7. All 57 closest candidates leaned short (HAWKES 49, STRUCTURE 45, CHASE 40, LATE_ENTRY 12, COST 5).
**What went wrong:** the market drifted rather than trended, so three of the four peaked at +0.22R to +0.35R and closed
near flat; charges took about 60% of the gross gain.
**Replay (archive Yahoo bars):** CIPLA short 10:15 +0.36R, HAL short 10:15 +0.59R, TCS short 11:45 −0.01R, LT short
13:30 +0.02R (avg +0.16R net); CIPLA and TCS match live.
**Live record (journal, after estimated charges):** all since 4 Nov 67 trades, −0.156R a trade (−10.48R); real money
since 26 Nov 33 trades, −0.106R (−3.51R); since the 15:15 exit (7 Dec) 25 trades, +0.015R gross and −0.064R net
(−1.60R), now in line with the 4-year expectation (≈ −0.06R after charges).

**No change.** Giving back open gains on drifting days is the exit question already tested (breakeven, earlier exits,
targets: none moved results by more than ~0.01R a trade over 4 years). Nothing new to test.

## 2026-12-28 — Review: two longs, +0.03R gross; no change

**Live (journal):** 19/19 checks, 2 trades, both longs, both closed 15:15: RELIANCE 10:15 (conviction 80) −0.37R (best +0.11R,
worst −0.61R); KOTAKBANK 13:15 (44) +0.40R (best +0.56R, worst −0.07R). +0.03R gross; charges ≈ 0.09R a trade,
≈ −0.14R net. NIFTY: prev close 25,264, first bar down to ~25,185, ~25,357 at 11:15, ~25,289 at 12:15, ~25,353 at
15:15; India VIX 12.7 → 13.0. Closest candidates 31 short / 26 long (STRUCTURE 41, HAWKES 32, CHASE 13, LATE_ENTRY
12, COST 6). The direction lock was the only blocker on two shorts: ITC 11:45 (−0.53% by 15:15, a loss avoided) and
M&M 12:15 (0.34% by 15:15, before charges; positive = the short would have gained).
**Replay (archive Yahoo bars):** BAJFINANCE long +0.24R, RELIANCE long −0.37R, HDFCBANK long −0.01R, HINDUNILVR long
+0.27R (avg −0.05R net); RELIANCE matches live.
**Live record (journal, after estimated charges):** all since 4 Nov 69 trades, −0.154R a trade (−10.62R); real money
since 26 Nov 35 trades, −0.104R (−3.65R); since the 15:15 exit (7 Dec) 27 trades, +0.015R gross, −0.064R net (−1.74R).

**Journal vs real orders.** The journal counts every signal at full size. The order server shrinks a trade to the
margin left and skips it below half size (MIN_FIT 0.5). Modelled on the 35 journal trades since 26 Nov (₹20,000
carried forward, 5% risk × size_mult, 5× leverage, estimated charges): 23 full size, 3 smaller, 9 skipped. Net ≈
−₹2,616 with the margin limit vs ≈ −₹3,028 at full size. An estimate: the Money tab and Kite hold the real figures.
Today KOTAKBANK fits at about 108 of 117 shares. The R records above are the signals' record, not the account's.

**No change.** Two ordinary trades; nothing points to an untested idea.

## 2026-12-29 — Review: no trades on a falling day; no change

**Live:** 19/19 checks, live data, 0 signals, so 0 trades. The 6th zero-trade session of 37 journals since 4 Nov. NIFTY: prev
close 25,352, ~25,417 at 09:45, then a slow slide to ~25,186 at 15:15 (−0.65%); India VIX 12.99 → 13.2. Closest
candidates 55 short / 2 long: the engine read the direction correctly and the gates stopped every one (STRUCTURE 44,
HAWKES 38, CHASE 22, LATE_ENTRY 12, COST 5).
**Near misses (one blocker only; hindsight, archive Yahoo bars, approximate 2×ATR stop, before charges, held to 15:15
unless the stop or target was reached):** BEL short 10:15 (CHASE) +0.70R (peaked above +1R, so breakeven could have
closed it flat); POWERGRID long 10:15 (STRUCTURE) stopped, −1R; JSWSTEEL short 10:45 (HAWKES) −0.42R; JSWSTEEL short
11:00 (HAWKES) stopped, −1R; RELIANCE short 11:15 (HAWKES) +0.11R; HINDALCO short 11:30 (HAWKES) reached the 2R target;
KOTAKBANK short 12:15 (HAWKES) +0.22R; RELIANCE short 12:45 (STRUCTURE) stopped, −1R. Three of eight stopped; the
gain is mostly one stock.
**Replay (archive Yahoo bars):** one trade, POWERGRID long 12:00 −0.45R (−0.54R net); live took none.
**Live record unchanged (journal, after estimated charges):** all since 4 Nov 69 trades, −0.154R a trade (−10.62R);
real money since 26 Nov 35 trades, −0.104R (−3.65R); since the 15:15 exit (7 Dec) 27 trades, −0.064R (−1.74R).

**No change.** One missed HINDALCO winner is not a case against HAWKES: switched off over 4 years it took ~4× the
trades at a worse average and total in both TRAIN and TEST (see 18 Dec). CHASE stays likewise.

**Kite-bar replay of 29 Dec (VPS), and a replay bug fixed:** it showed ONGC short 11:00, 215.65 → 214.75 (+0.34R), which
live did not take. Live was right. `replay_day.sh` added only the last 5 days of Kite bars, so sessions between runs
were missing from the VPS history; the price jumps across those gaps inflated ONGC's daily ATR (≈ 3.80 against 3.01
with complete data), widened its stop, and hid the COST block (true charges ≈ 0.105R, limit 0.10R). Reproduced on
the archive: with 27 Nov–15 Dec and 22–23 Dec removed, the replay gives the same ONGC trade and no COST blocks; with
complete history it does not. Fix: fetch 100 days (still one Kite request a symbol). Affected: only this replay tool.
Live reads its own fresh Kite daily bars, and the 4-year experiments ran on history ending 26 Nov, before the gaps.
Earlier VPS replays (e.g. 21 Dec, which matched live) may have had the same gaps.

## 2026-12-30 — Review: one long, stopped −1R; no engine change; passcode lock fixed

**Live:** 19/19 checks, 1 trade: AXISBANK long 10:15 (conviction 100), 1,411.20 → stop 1,392.01 at 12:20, −1.00R (never in
profit; −1.09R after charges). The first full stop-out since before 20 Nov. It was bought in the bar that made the day's
high (1,412.70). NIFTY: prev close 25,223, up to ~25,470 at 09:45, then down to ~25,070 at 13:45 and ~25,100 at 15:15
(≈ −0.5% on the day, −1.5% from the morning high); India VIX 13.12 → 13.4. Closest candidates 48 short / 9 long (HAWKES
51, STRUCTURE 41, CHASE 39, LATE_ENTRY 12, COST 3); no short was stopped by the direction lock alone.
**The stop worked:** held to 15:15 the trade would have been about −1.0R as well (≈ 1,391), and it was worse in between
(low 1,386.30).
**Replay (archive Yahoo bars):** the same single trade, AXISBANK long 10:15, −1.00R (−1.09R net).
**Live record (journal, after estimated charges):** all since 4 Nov 70 trades, −0.167R a trade (−11.71R); real money since
26 Nov 36 trades, −0.132R (−4.74R); since the 15:15 exit (7 Dec) 28 trades, −0.021R gross, −0.101R net (−2.83R).

**No engine change.** One stop-out at the planned size is the plan working, not a rule failing. "Do not buy when the
market turns" was tested as the NIFTY-direction and breadth filters and rejected over 4 years.
**Order server (sign-in only, no order logic):** a request with no passcode counted as a wrong one, so ten page loads by a
browser or a bot could lock the app (and its Stop everything button) out for an hour. It is still refused but no longer
counted; ten wrong passcodes still lock it.
**29 Dec replay, confirmed:** after the 100-day fix the VPS replay shows no trades and 15 COST blocks, matching live.

## 2026-12-31 — Review: four shorts into a rising market, −2.01R gross; day report added; no engine change

**Live (journal):** 19/19 checks, 4 shorts, all closed 15:15: BAJFINANCE 10:45 (conviction 89) −0.65R (best +0.20R);
BHARTIARTL 11:30 (74) −0.74R (best +0.02R); ONGC 11:45 (100) −0.69R (best +0.11R); INFY 11:45 (56) +0.07R (best +0.28R).
−2.01R gross, −2.33R after charges: the second-worst day after 9 Nov. NIFTY: prev close 25,149, ~25,056 at 09:15, flat
near 25,080–25,125 until 12:45, then up to ~25,252 at 15:15 (+0.4%); India VIX 13.34 → 13.4. The shorts came in the flat
stretch below the previous close; the afternoon rise took all of them. The −2R day limit counts closed trades only, and
none closed before 15:15, so it could not act.
**Margin model:** BAJFINANCE full size, BHARTIARTL cut (18 of 28 shares), ONGC and INFY skipped: ≈ −₹1,008.
**Replay (archive Yahoo bars):** 5 shorts, −0.22R a trade gross, −1.47R net; BHARTIARTL and INFY also in live.
**Live record (journal, after estimated charges; 95% CI resampling sessions):** all since 4 Nov 74 trades, −0.190R a trade
[−0.297, −0.090] (−14.04R); real money since 26 Nov 40 trades, −0.177R [−0.334, −0.042] (−7.07R); since 7 Dec 32 trades,
−0.161R [−0.342, −0.003] (−5.16R). All three intervals are below zero, before charges too (−0.115R, −0.097R, −0.081R).
Conviction does not separate good from bad: 80+ −0.178R (23 trades), under 80 −0.195R (51).

**Exposure, before/after (not adopted; the owner decides).** 105 archive sessions (Yahoo bars, live rules, after charges),
and the live journal since 26 Nov with the order server's margin rules, ₹20,000 carried forward:

| | trades | net R | avg R | PF | max DD | journal since 26 Nov, 5% risk | 2% risk | 1% risk |
|---|---|---|---|---|---|---|---|---|
| no cap (live) | 146 | −29.03 | −0.199 | 0.36 | 29.1R | ₹15,433 | ₹17,508 | ₹18,757 |
| cap 1 a direction | 73 | −17.68 | −0.242 | 0.33 | 17.7R | ₹16,565 | ₹18,584 | ₹19,297 |

Both only lose less by trading less; neither makes the average trade better here (cap 1's 4-year result was equal on
TRAIN, +0.012R on TEST). The archive replay is in-sample for rules chosen on these months.
**Assumptions:** signals use only bars up to the checkpoint; entry at that bar's close, so real lag is not in it; charges by
Zerodha's schedule plus 0.01% slippage a side; stop before target within a bar.

**Added: `server/day_report.py`** (read-only, on the VPS): each signal taken or refused and why, real fills against the
signal's price, stop slippage, lag, charges, net, missing exchange stops, and the account's real drawdown and profit
factor. Reviews so far could only model these. No engine or order-server code changed; today's replay is identical.

## 2027-01-01 — Review: four shorts, −0.94R gross; drawdown stop added to the order server (off until switched on)

**Live (journal):** 19/19 checks, 4 shorts, all closed 15:15: POWERGRID 10:15 (conviction 82) −0.58R (best +0.25R, worst
−0.74R); RELIANCE 10:45 (57) −0.21R (best +0.38R); HCLTECH 11:00 (62) −0.09R (best +0.25R); TCS 13:30 (87) −0.06R (best
+0.29R). −0.94R gross, −1.24R after charges. NIFTY: prev close 25,259, ~25,198 at 09:15, up to ~25,330 at 13:15, a dip to
~25,233 at 13:45, ~25,310 at 15:15 (+0.2%); India VIX 13.42 → 13.3. TCS was sold into that dip.
**Margin model:** POWERGRID full (half size: toxic-flow rule), RELIANCE 42 of 47 shares, HCLTECH and TCS skipped: ≈ −₹468.
**Replay (archive Yahoo bars):** 3 longs, −0.65R a trade gross, −2.16R net; none matches live.
**Live record (journal, after estimated charges):** all since 4 Nov 78 trades, −0.196R a trade (−15.28R); real money since
26 Nov 44 trades, −0.189R (−8.31R); since 7 Dec 36 trades, −0.178R (−6.40R). Modelled account ≈ ₹14,965 of ₹20,000.
**Not a live bug:** over the same dates the backtest loses too (since 26 Nov −0.132R on 59 trades; live −0.189R on 44), and
every month of the archive backtest since August is negative.

**Added: `INTRADAY_MAX_DRAWDOWN_PCT` (order server; 0 = off, the default).** Failure it addresses: only daily limits
existed, so nothing stopped a slow loss. When on, no new trade starts once the capital is that % below its highest day
start; it stays so until the owner changes it; open trades are still managed; the app shows it as Locked. Simulated at 5%
risk with the margin rules (₹20,000 start; journal since 26 Nov / 106 archive sessions):

| stop | journal: end, max DD, halted | archive: end, max DD, halted |
|---|---|---|
| off | ₹14,965, 25.2%, never | ₹7,840, 60.8%, never |
| 15% | ₹16,441, 17.8%, 31 Dec | ₹16,964, 15.2%, 16 Sep |
| 20% | ₹15,433, 22.8%, 1 Jan | ₹15,973, 20.1%, 22 Sep |
| 25% | ₹14,965, 25.2%, not yet | ₹14,619, 26.9%, 1 Oct |

It saves money by not trading, it does not improve a trade; a system with an edge would sometimes be stopped too early.
20% is a round convention, not fitted. It acts on finished days, so a fall can overshoot it by one day's loss.
**Fixed with it:** a `money.json` that could not be read counted as "no results" and was then written over with one day,
losing the record. It is now left alone (with a log line), and blocks new trades while the drawdown stop is on. With the
stop off, sizing still falls back to INTRADAY_CAPITAL in that case, as before.

## 2027-01-01 — Holding for days to months (pre-registered before any result; owner: "suggest any other strategy")

Nine weeks live, the engine's 4-year tests, 8 other intraday rules and a feature study all say the same: same-day moves of these
stocks are not predictable by more than one round trip of charges (~0.126%). Not tested so far: holding for days to
months, where the usual move is many times the charges. Data: daily Kite candles. Small account: ₹15,000, whole shares.

**Rules (fixed now; signal at a day's close, trade at the next day's open; long only, no leverage):**
- **S1 NIFTY trend:** month-end: hold NIFTYBEES if its close is above its 200-day average, else cash.
- **S2 ETF rotation:** month-end: of NIFTYBEES, JUNIORBEES and GOLDBEES hold the one with the best 126-day return, if it
  is above zero, else cash.
- **S3 ETF blend:** NIFTYBEES, JUNIORBEES and GOLDBEES a third each, rebalanced each January.
- **S4 Stock momentum:** month-end: the 3 of the 28 core stocks with the best return from 252 to 21 days ago, equal
  weight, only while NIFTY is above its 200-day average, else cash.
- **S5 Weekly reversal:** every 5th session: the 3 of the 28 with the worst 5-day return, equal weight, only while NIFTY
  is above its 200-day average; held 5 sessions.
- **S6 Pullback:** up to 3 positions: a stock above its 200-day average with 2-day RSI below 10 (lowest first); sold when
  it closes above its 5-day average or after 10 sessions.

**Costs:** Zerodha delivery: no brokerage; STT 0.1% a side on stocks (ETFs 0.001% on the sale); stamp 0.015% on buys;
exchange 0.00297% and SEBI 0.0001% a side, 18% GST on those; ₹15.34 DP charge a stock sold; slippage 0.05% a side. Cash
earns nothing. Dividends on stocks, and income tax, are left out.
**Split:** 60/40 by date. **Pass mark:** in BOTH parts net return a year > 0 and Sharpe at least that of its benchmark, and
over the whole period a smaller worst fall than the benchmark. Benchmarks: S1–S3 buy and hold NIFTYBEES; S4–S6 buy and
hold all 28 stocks equally (not NIFTY: the list was chosen from today's large companies, so it flatters any stock rule).
Nothing is re-tuned after the results. A pass is a candidate for the owner's decision, not a change to live trading.

**Amendment (after checking the data, still before any result):**
- Kite's daily *opening* prices of the three ETFs are unusable: on dozens of days they are 12–20% away from the previous
  close while the close is normal. ETF trades (and their benchmark) therefore fill at the next day's **close**. Stock
  opens are clean and stay as registered.
- Left open above, fixed now: a holding that stays selected is left alone (no top-up, except S3's January rebalance); new
  names share the free cash equally; a share dearer than its slot is skipped and the money stays in cash. The ₹15.34 DP
  charge is taken on ETF sales too. The 28-stock benchmark is held in fractions of a share (28 whole-share positions don't fit
  in ₹15,000). Sharpe is from daily returns, 252 days a year, nothing subtracted for a risk-free rate.
- Data: ETFs from 2015, stocks from 2016-01-25 (HAL from 2018-03-28). Each rule starts once its longest look-back is full; its
  benchmark starts the same day. Four special holiday sessions that Kite lacks for most symbols are dropped.

**Result (`engine/swing_lab.py`, run once; ₹15,000; benchmark in brackets):**

| Rule | First 60%: a year, Sharpe | Last 40%: a year, Sharpe | All: a year, worst fall | Verdict |
|---|---|---|---|---|
| S1 NIFTY trend | +9.0%, 0.82 (+11.7%, 0.77) | +7.3%, 0.83 (+12.3%, 1.05) | +8.3%, −19.2% (+11.9%, −36.3%) | fail |
| S2 ETF rotation | +13.3%, 0.89 (+11.7%, 0.77) | +20.3%, 1.04 (+12.3%, 1.05) | +16.0%, −30.3% (+11.9%, −36.3%) | fail, by 0.01 Sharpe |
| **S3 ETF blend** | +11.0%, 1.02 (+11.7%, 0.77) | +17.1%, 1.39 (+12.3%, 1.05) | **+13.4%, −23.7%** (+11.9%, −36.3%) | **PASS** |
| S4 Stock momentum | +11.1%, 0.61 (+16.3%, 0.92) | +25.4%, 1.23 (+12.7%, 0.96) | +16.7%, −24.6% (+14.8%, −37.3%) | fail |
| S5 Weekly reversal | −28.7%, −1.81 (+16.3%, 0.92) | −24.5%, −2.77 (+12.7%, 0.96) | −27.0%, −95.6% (+14.8%, −37.3%) | fail |
| S6 Pullback | −15.5%, −0.88 (+16.3%, 0.92) | −21.3%, −2.14 (+12.7%, 0.96) | −17.9%, −86.0% (+14.8%, −37.3%) | fail |

ETF rules 2015-10-21..2027-01-01, stock rules 2017-02-02..2027-01-01.

**Checks on S3 (diagnostics, not used to change the rule):** a separate no-cost calculation ends at ₹60,697 against the
simulator's ₹59,550. Higher Sharpe than NIFTY from all 10 start dates tried (one every 250 sessions). Any one-year hold:
lost money 4% of the time, worst −13.2% (NIFTY 13%, −29.5%). Calendar years −3.6% (part of 2015) to +28.4%; 2026 −2.1%.
- It is not a prediction rule: it is three funds held together. Much of its lead is gold (+71.8% in 2025). Without gold
  the blend makes +12.5% a year with a worst fall of −34.9%, about the same as NIFTY.
- The lead is not statistically certain: the 95% interval of the Sharpe difference is [−0.08, +0.68], and of the yearly
  return [+6%, +22%]. In the last 40% its worst fall (−16.1%) was slightly deeper than NIFTY's (−15.2%).
- S5 and S6 also lose with ₹10 lakh (−5.7% and −3.3% a year), so charges on a small account are not the only reason. S2
  passes at ₹10 lakh, but ₹15,000 is the registered size, so it stays a fail.

**Decision:** S3 is the only candidate, for the owner to decide. Live trading is unchanged.

## 2027-01-02 — Failure modes, and one new intraday rule (pre-registered before any result; owner's request)

**Failure modes** (78 live trades since 4 Nov; the replay's 149 trades over 106 sessions in brackets):
- **No edge before costs:** gross −0.121R a trade (−0.129R); charges add −0.075R (−0.080R). About 60% of the loss is the signal, 40% charges.
- **Poor payoff:** average win 0.27R against an average loss of 0.34R needs 56% winners; it gets 31% after charges (34%). The 2R
  target was never reached live (1%); half of the trades never get 0.25R ahead.
- **False starts:** under water 30 minutes after entry: 45% (57%) of trades, −0.224R gross (−0.222R).
- **NIFTY decides:** NIFTY with the trade after entry −0.044R (+0.060R), against it −0.185R (−0.243R). NIFTY's direction at the signal hardly helps.
- **Not the cause:** entry slippage in the journal is 0.000R (real fills are not in it); trend days are no better than choppy days; entries after
  a big move are no worse than early ones.
- **Longs are worse than shorts:** −0.152R against −0.100R (−0.200R against −0.068R). Daily candles to 30 Sep 2022 show why: the average stock
  here made +0.15% overnight and −0.07% from open to close. The engine only holds in the losing part of the day.

**Hypothesis:** buyers crowd into the opening auction (orders placed overnight, attention after news), so opening prices are too
high and fade during the day; holders are paid overnight instead. Published for US stocks (Berkman et al. 2012; Lou, Polk and
Skouras 2019), where the same stocks keep the pattern for months. So: short, at the open, the stocks with the strongest recent
pattern, hold to the close. It trades with the day's drift, needs no breakout, and has one exit, so few ways to be over-fitted.

**Rule "open-premium short":** each morning rank the 28 stocks by their mean open-to-close return over the last L sessions
(up to yesterday); short up to 3 with the lowest mean, if it is below zero and today's gap passes G. Enter at the open, stop 1 × ATR(14, daily)
above it, otherwise cover at the close. Equal positions: a third of ₹20,000 × 5 each; capital not compounded.
- **Grid, chosen on TRAIN only by net Sharpe:** L in {21, 63, 126, 252} × G in {any, gap > 0, gap ≥ 0.5%} = 12 versions.
- **Costs:** `engine/charges.py` without its slippage, plus 0.05% at the open (crowded), 0.05% on a stop, 0.01% at the close.
- **Data:** daily Kite candles. TRAIN to 2022-09-30, TEST from 2022-10-01 to 2027-01-01, opened once, for the chosen version only.
- **Also reported:** a walk-forward that re-picks the version each January from earlier data only.
- **Pass mark (as for ideas A–H):** mean net return a trade > 0 in TRAIN and TEST, the TEST 95% CI (by day) above zero, ≥ 150 TEST trades. And, since
  the auction price may not be obtainable, still > 0 net when filled at the 09:20 price on the repo's 5-minute archive.
- No live code unless it passes.

**Result: fails. Not built, nothing changed live.** Chosen on TRAIN: L = 252, gap ≥ 0.5% (₹20,000, fixed size):

| | Trades | Gross a trade | Net a trade [95% CI] | Win | PF | Net ₹ | Worst fall ₹ | Sharpe |
|---|---|---|---|---|---|---|---|---|
| TRAIN 2017-02..2022-09 | 3,181 | +0.261% | +0.090% [+0.009, +0.170] | 56% | 1.13 | +95,351 | −21,352 | 0.94 |
| **TEST 2022-10..2027-01** | 2,074 | +0.134% | **−0.037% [−0.114, +0.044]** | 50% | 0.94 | −24,026 | −34,795 | −0.45 |
| Walk-forward 2019..2027-01 | 3,803 | +0.203% | +0.032% [−0.037, +0.100] | 54% | 1.05 | +41,005 | −38,392 | 0.34 |
| Last 106 sessions | 198 | −0.141% | −0.314% [−0.568, −0.064] | 41% | 0.60 | −19,941 | −21,597 | −3.63 |
| Current engine, same 106 sessions | 149 | −0.189% | −0.312% [−0.449, −0.175] | 34% | 0.35 | −25,535 | −25,535 | −6.18 |

- **Why:** the opening premium exists in both halves, but halved after 2022 (0.26% → 0.13% a trade) while costs are ~0.17%. By year, gross: 2021 +0.44%,
  2023 +0.10%, 2024 +0.30%, 2025 +0.08%, 2026 +0.03%. Fading looks like the likely story, though 2024 breaks the line.
- **Better fills don't save it:** with zero slippage TEST is +0.023% [−0.054, +0.104]. Walk-forward from 2022-10 is −0.011%.
- **Fills check (5-minute archive):** −0.26% net a trade at the 09:20 price, −0.25% at 09:30. Fails as well.
- **Market exposure:** daily P&L correlates −0.49 with NIFTY's open-to-close move: short-only, so a rising day hurts it.
- **No look-ahead:** the signal uses candles to yesterday and today's opening price; cutting the data at three dates left every earlier trade
  unchanged. The engine's 4-year figure stays −0.069R a trade (501 TEST trades); its other 4-year metrics were not stored.

12 versions were tried on TRAIN, one was opened on TEST. That is the 9th new intraday rule tested and rejected. It is not to be re-tuned.

## 2027-01-02 — "Failed-rally short" (10th intraday rule, pre-registered before its hourly data was downloaded)

Owner's brief: one short-only rule, not a gap fade; fixed ₹1,000 risk (5% of ₹20,000); ~0.17% round trip; a real target or trailing
stop; at most 4 variations; a higher bar because it is the 10th test. The owner keeps the current engine live at 5%.

**Hypothesis (trapped buyers):** in the first hour traders buy a rising stock with borrowed intraday (MIS) money. They must be out the
same day: brokers close them around 15:15–15:20. If the stock then falls below the whole first hour's range, every one of
them is losing, and their stops and forced exits are sell orders still to come. Nothing forces new buyers in. It is a flow later
in the day, not a mispriced opening, so it needs no gap.
- **False starts:** nothing is traded in the first two hours' noise: the first hour only defines the range, and an entry needs a full hourly
  close below it, after buyers have already tried and failed.
- **Risk-reward:** the stop is tight for the move (half a day's range), with a target or trail at 1.5–2R instead of waiting for 15:15.

**Rule (hourly candles 09:15, 10:15, …):** at the close of the 10:15, 11:15 or 12:15 candle, short a stock if
1. its first-hour high was at least 0.25 × ATR (14 days, to yesterday) above its open (there was a rally);
2. the candle closes below the first-hour low and below the session VWAP (it failed);
3. NIFTY is below its own open, and the stock is down more than NIFTY since the open.
Enter at the next candle's open. One trade a day: the first signal; if several, the one weakest against NIFTY. Stop = 0.5 × ATR, at
least 1% of price (so ₹1,000 of risk fits 5× margin on ₹20,000). Everything still open is closed at 15:15.
- **The only 4 variations (exit):** A target 1.5R; B target 2R; C target 2R, stop to entry after 1R; D no target, stop trails 1R behind the
  lowest low of completed candles. Chosen on TRAIN by net expectancy.
- **Costs:** 0.17% of position value a round trip. If one candle touches both stop and target, the stop counts. A gap through the stop fills at the open.
- **Data:** hourly Kite candles of NIFTY and the 10 of the 28 stocks with the highest median daily turnover from 2017-04 to 2022-09 (TRAIN only; the most
  MIS trading and the smallest spreads). TRAIN 2017-04..2022-09, TEST 2022-10..2027-01-01.
- **Pass mark:** TRAIN expectancy > 0; TEST expectancy > 0 with the **99.5%** confidence bound above zero (5% shared over 10 tests); profit
  factor ≥ 1.15; ≥ 150 TEST trades; at least 3 of 2023, 2024, 2025, 2026 positive, and no year more than half of the profit.
- TEST is opened once, for the chosen variation, and reported whatever it shows. No live code before the owner decides.

**TRAIN result, and the lock (written before TEST was opened).** 1,357 sessions, 436 trades, ₹1,000 risk. Net expectancy: A −0.065R, B −0.072R, C −0.080R,
D −0.079R (gross +0.069, +0.062, +0.054, +0.055R; costs about 0.13R). **Every version fails the first pass mark on TRAIN, so the rule is rejected whatever
TEST shows.** A (1.5R target) loses least and is locked for the single TEST run the owner asked to see.
Data notes: RELIANCE's hourly candles before 2020-06 are unadjusted by 0.95% and were rescaled to the daily series. Days without all six 09:15–14:15 candles
(special sessions) are skipped. "15:15" is the close of the 14:15 candle.

**TEST result (2022-10-01..2027-01-01, 1,047 sessions, version A, opened once): FAIL.**

| ₹1,000 risk, 0.17% round trip | New, TEST | Gap fade (9th), TEST | New, last 106 sessions | Gap fade, same 106 | Live engine, same 106 |
|---|---|---|---|---|---|
| Net P&L | −₹41,233 (gross +₹14,806) | −₹24,026 | +₹134 | −₹19,941 | −₹25,535 |
| Trades / win rate | 358 / 42.2% | 2,074 / 50.4% | 41 / 48.8% | 198 / 41.4% | 149 / 33.6% |
| Profit factor | 0.65 | 0.94 | 1.02 | 0.60 | 0.35 |
| Max drawdown | ₹43,701 | ₹34,795 | ₹3,256 | ₹21,597 | ₹25,535 |
| Sharpe | −1.58 | −0.45 | 0.06 | −3.63 | −6.18 |
| Expectancy | −0.116R | −0.016R | +0.003R | −0.131R | −0.209R |
| Avg win / loss | +0.51R / −0.57R | +0.49R / −0.53R | +0.43R / −0.40R | +0.53R / −0.60R | +0.32R / −0.48R |

(The gap fade used a fixed ₹1 lakh of positions a day, R = 1 ATR, and the live engine is charged at its own ~0.12% cost, so compare R and profit factor, not rupees.)
- 99.5% bound −0.218 to −0.015R: a loss even at the strict level. By year: 2023 −0.146R, 2024 −0.132R, 2025 −0.166R, 2026 −0.013R; 0 of 4 positive.
  Re-picking the version each January (always A) lost in every year 2019–2026.
- Why: gross is +0.042R (+0.069R on TRAIN) against costs of ~0.16R. 81% of trades reach neither stop nor target by 15:15. At 0.07% cost (zero slippage) it
  still loses 0.023R. The 41 recent trades at break-even are too few to mean anything.
- Checks: 30 random data cut-offs and altering every later candle changed no earlier signal or trade; refilling the last 41 trades on 5-minute candles gave
  0.152R gross against 0.151R hourly.
- Ruin at 5% on ₹20,000: a full stop costs about ₹1,090 live (₹1,140 new rule). 5 / 6 / 7 / 8 full stops in a row: −27 / −33 / −38 / −44% at fixed size, −24 / −29 / −32 /
  −36% when sizing from what is left. Longest losing run seen: 9 (new, TEST), 8 (live replay).
- Rejected. Nothing built; live is unchanged. 10 intraday rules tested, 0 passed.

## 2027-01-02 — "Volume-shock carry": one multi-day rule (pre-registered before any result; owner's request)

Research only. Live intraday is not touched; the owner keeps its 20% drawdown stop. No live order code without the owner's explicit approval.

**Friction first (₹20,000 position, cash delivery / CNC, long only):** brokerage ₹0; STT 0.1% on each side; stamp 0.015% on the buy; exchange + SEBI + GST 0.0036% a side: 0.222%
= ₹44. DP charge ₹15.34 a sale (0.077%). Slippage 0.05% a side, ₹20. **Total ≈ ₹80 = 0.40%.** Financing ₹0: no margin funding (at roughly 15% a year it would eat ~0.04% a day,
half the net daily drift). Shorts cannot be held overnight in the cash market, and one futures lot is far larger than this account.
- Drift measured on 2016–2022-09 (28 stocks): +0.153% a night, −0.074% a day session. **One night earns 0.15% and costs 0.40%: nightly trading loses by arithmetic.**
  Buying at a close and selling at an open n nights later earns n × 0.153 − (n−1) × 0.074%: n=5 +0.47%, n=10 +0.86%, n=20 +1.65%. So the hold must be 5+ nights.
- With a 5% stop, R = ₹1,000 and costs are **0.08R: the gross expectancy must be above +0.08R to break even.** Intraday the same costs were 0.13–0.16R (new rules).
- Drift alone is not an edge: it is the market's return, had cheaper by holding. The rule must also beat random entries with the same exits.

**Hypothesis:** when a large stock rises hard on abnormal volume and closes near its high, large buyers are usually not finished: they split orders over days, and prices
underreact to news (post-earnings drift; the high-volume premium, Gervais, Kaniel and Mingelgrin 2001). Following it overnight collects the nights, and costs are paid once. Not tested here
before: S4 was 12-month momentum, S5/S6 bought falls, and G ("gap and go") was sold the same day.

**Rule (daily candles; ATR = 14 days, to the day before):**
1. Event, day t: close up at least 1.0 × ATR; volume at least 1.5 × its previous 20-day average; close in the top 30% of the day's range; NIFTY's close above its 200-day average.
2. Filters, day t+1: skip if it opens more than 2% from day t's close, either way (gap filter), or closes below the middle of day t's range (failed). Skip if the next session is a
   Union Budget or general-election counting day. Kite has no results calendar, so results dates cannot be filtered: a stated weakness.
3. Buy at the close of t+1 (after the signal is known, and after the weak day session). One position at a time; if several, the highest volume ratio.
4. Risk 5% of ₹20,000 = ₹1,000. Stop distance = the larger of 2.5 × ATR and 5% of price, so the position never needs more than ₹20,000 cash. Whole shares. The stop rests all day; a gap
   through it fills at the open.
5. **Exit at the open. The only 4 variations:** A after 5 nights; B after 10; C after 20; D after at most 20, with the stop trailing one stop distance below the highest close.

**Data:** the 10 stocks of the last test (highest median turnover 2017-04..2022-09). TRAIN 2017-04..2022-09-30, TEST 2022-10-01..2027-01-01. These daily candles were used for earlier,
different rules, so TEST is unseen by this rule but not by us; the bar is raised for that.
- **Corporate actions:** known split, bonus, rights and demerger dates and every overnight move above 10% are checked. Dividends are not added (slightly against the rule).
- **Survivorship:** the 10 come from a list made in 2026. So the locked version is also run on a cohort with no hindsight: NIFTY 50 members of April 2017 including those that later collapsed or
  left, traded as the 10 with the highest turnover of the previous 12 months, re-picked every April. Members Kite no longer lists are named.

**Pass mark.** TRAIN: net expectancy > 0, profit factor ≥ 1.15, ≥ 60 trades, and better than 95% of 1,000 random-entry runs (same stocks, market filter, exits). Best expectancy among those that pass is locked;
if none passes, the rule is rejected and the least bad is still shown on TEST once. TEST: expectancy > 0 with the **99.5%** lower bound above zero; profit factor ≥ 1.15; ≥ 60 trades; 3 of 4 of 2023–2026 positive, none more than
half the profit; better than 95% of random entries; still positive at double slippage; positive on the no-hindsight cohort.
- **Honest power limit:** one position at 5% risk gives only ~20 trades a year. With ~90 TEST trades the 99.5% bound needs about +0.25R a trade, so a small real edge would fail. If everything holds except that bound,
  and the 95% bound is above zero, the verdict is "promising, not proven": still no live orders.

**TRAIN result, and the lock (written before TEST was opened).** 325 events, 252 after the filters, on 206 days. ₹1,000 risk, costs included:

| | Trades | Net | Win | PF | Expectancy | Random entries, same exits | Beats random | Verdict |
|---|---|---|---|---|---|---|---|---|
| A 5 nights | 112 | +₹6,647 | 49% | 1.34 | +0.053R | −0.003R | 83% | fail |
| **B 10 nights** | 70 | +₹16,431 | 54% | 2.15 | **+0.232R** [95%: +0.027, +0.445] | +0.039R | **98%** | **pass, locked** |
| C 20 nights | 47 | +₹15,902 | 57% | 2.15 | +0.335R | +0.106R | 90% | fail (also under 60 trades) |
| D 20 nights, trailing | 52 | +₹13,438 | 52% | 1.92 | +0.248R | +0.089R | 86% | fail (also under 60 trades) |

- B is the only version opened on TEST. Warning signs already visible: 70 trades, 2020 alone gives +0.71R a trade, 2021 and 2022 are about zero, and four versions were tried.
- **Corporate actions:** the 11 known bonuses, splits, rights issues and the Jio demerger show no false jump in Kite's daily prices (largest: RELIANCE −4.8% at the 2023 demerger open, to be checked
  if a trade spans it). The only overnight move above 10% in 11 years is real (TATASTEEL, 23 March 2020).
- **Cohort with no hindsight:** NIFTY 50 as listed on Wikipedia on 2017-05-10. Fetched besides our own stocks: YESBANK, TMPV (Tata Motors), INDUSINDBK, VEDL, SAMMAANCAP (Indiabulls Housing), ZEEL, BANKBARODA,
  BPCL, IOC, LUPIN, AUROPHARMA, COALINDIA, ADANIPORTS, EICHERMOT, TATAPOWER, HEROMOTOCO. HDFC Ltd is delisted and not in Kite. Not fetched (smaller turnover expected): ACC, AMBUJACEM, ASIANPAINT,
  BAJAJ-AUTO, BOSCHLTD, GAIL, GRASIM, INFRATEL, TATAMTRDVR, TECHM, ULTRACEMCO. HAL and BEL were not members and are left out.

**TEST result (2022-10-01..2027-01-01, 1,054 sessions, version B, opened once): FAIL.**

| ₹20,000, ₹1,000 risk a trade, costs included | Swing B, TRAIN | **Swing B, TEST** | Swing B, no-hindsight cohort, TEST | Live intraday, last 106 sessions |
|---|---|---|---|---|
| Net P&L (gross) | +₹16,431 (+₹21,012) | **−₹2,409 (+₹1,526)** | −₹3,625 (+₹438) | −₹25,535 |
| Trades / win rate | 70 / 54.3% | 55 / 41.8% | 56 / 44.6% | 149 / 33.6% |
| Profit factor | 2.15 | 0.85 | 0.79 | 0.35 |
| Max drawdown (daily marks) | ₹2,700 | ₹6,415 | ₹6,959 | ₹25,535 |
| Sharpe | 1.10 | −0.22 | −0.32 | −6.18 |
| Expectancy | +0.232R | **−0.057R** | −0.064R | −0.209R (4-year TEST −0.069R) |
| Avg win / loss | +0.83R / −0.48R | +0.63R / −0.55R | +0.58R / −0.59R | +0.32R / −0.48R |

- TEST bounds: 95% −0.241 to +0.132R; 99.5% −0.313 to +0.228R. Beats only 37% of random entries (random: −0.018R). 55 trades, under the 60 required.
- By year: 2022 (Q4) +0.159R (5 trades), 2023 +0.149R (15), 2024 −0.274R (16), 2025 −0.010R (13), 2026 −0.273R (6): 1 of 4 full years positive.
- **Why:** the edge itself vanished. Over the nights held the stocks made 1.97% on TRAIN against NIFTY's 0.97%; on TEST 0.21% against NIFTY's 0.28%. Gross is +0.019R against 0.076R of costs.
- Slippage a side 0.05 / 0.10 / 0.15 / 0.20%: −0.057 / −0.075 / −0.094 / −0.112R.
- **Survivorship mattered:** TRAIN falls from +0.232R to +0.125R [−0.070, +0.326] on the no-hindsight cohort, and to −0.093R if all 40 cohort stocks are traded.
- Look-ahead: 25 random data cut-offs changed no finished trade. Corporate actions: no trade spans the RELIANCE, Tata Motors (2025-10-14) or Vedanta (2026-04-30) demergers or the 2020 YES Bank gaps.
- Walk-forward (version re-picked each January on all earlier trades, without the TRAIN pass mark): 2019–2026 74 trades, +0.131R [−0.084, +0.339]; 2023–2026 32 trades, +0.102R [−0.190, +0.391]. It beats random
  entries 82% and 68% of the time, so it is not evidence of an edge. It mostly picked C, which failed TRAIN; switching to C now would be choosing after seeing TEST.
- **Ruin at 5%:** 12 stop-outs in 10 years averaged −1.10R, worst −1.35R (an overnight gap). 5 / 6 / 7 / 8 full stops: −27 / −32 / −38 / −43% fixed, −24 / −28 / −32 / −36% compounding. One year (13 trades,
  resampled from TEST): median end ₹19,261, 5–95% ₹15,858–23,710, 38% chance of profit, 11% chance of a 20% drawdown, under 0.1% of halving. Live intraday at its 4-year average and full size: median end ₹7,264, 82% chance
  of halving; it reaches the 20% stop after a median 34 sessions (17 at its recent pace).
- Rejected. Nothing built, no orders wired, live intraday unchanged.

## 2027-01-02 — Relative strength rotation on the 2017 cohort (pre-registered before any result; owner's design and kill criteria)

Research only: no order code, and live intraday settings are not touched.

**Hypothesis:** stocks that rose most smoothly over the last 3–6 months keep leading for some months (momentum; risk-adjusting avoids names that rose on one jump), and momentum crashes come mostly in falling
markets, so it is held only while NIFTY is above its 200-day average. It needs no timing, and each cost is spread over months.

**Costs (Zerodha delivery, 2027):** brokerage ₹0; STT 0.1% each side; stamp 0.015% on the buy; NSE 0.00307% + SEBI 0.0001%, plus 18% GST, each side; slippage 0.05% a side; DP ₹15.34 a sale. On the ₹6,667 positions this rule
really uses, a round trip is 0.32% + 0.23% DP = **about 0.55% (₹37)**, not 0.40%: the DP charge is fixed, so three small positions cost more than one of ₹20,000.

**Universe:** the NIFTY 50 as listed in May 2017 (51 symbols), frozen: later entrants are never added, fallen members (YES Bank, Indiabulls, Zee, IndusInd, Tata Motors) stay. Not available in Kite: HDFC Ltd (merged 2023) and TATAMTRDVR
(cancelled 2024). Sector ETFs were not used: most have no 2017 history.
- Demergers: a holder receives the new shares, but a price series may show only the drop. Every overnight move beyond 10% is listed; where it is a documented demerger, earlier prices are scaled by that open gap. The result without this
  adjustment is reported too. Dividends are left out on both sides (strategy and NIFTY).

**Rule:**
1. Check day, at the close: rank the cohort by (return over L sessions) / (standard deviation of daily returns over L sessions). Names whose single share costs more than a third of the equity cannot be bought and are skipped when buying.
2. NIFTY's close above its 200-day average: keep holdings still ranked 1–5, sell the others, fill empty slots from the top, up to **3 names**. Otherwise sell everything and hold cash at 0%.
3. Trades fill at the next session's open. Cash is split equally over the empty slots; holdings are not trimmed. Whole shares, ₹20,000 start, profits stay in.
4. **The only 4 variations:** L = 126 or 63 sessions × check at month-end, or twice a month (month-end and the last session up to the 15th).

**Windows:** TRAIN 2017-04-01..2022-09-30, TEST 2022-10-01..2027-01-01, each starting with ₹20,000 in cash; the first check is the last session before. The version with the best net TRAIN Sharpe is locked and run on TEST once. Positions open at
the end are valued at the last close less selling costs and count as trades.

**R:** there is no stop, so 1R = 5% of equity at entry (₹1,000 on ₹20,000), the same unit as every earlier test. +0.10R on a third of the equity is a net 1.5% a trade.

**Kill criteria on TEST (the owner's; all must pass):**
1. Net expectancy above +0.10R a trade, and gross profit at least 2 × total costs.
2. Against buying NIFTY 50 at the first open and holding: higher CAGR or higher Sharpe, and a smaller maximum drawdown.
3. Net result at or above the 95th percentile of 1,000 random portfolios: same check days, market filter, number of names and costs, random names, each holding dropped at the locked version's own rate.
4. Still profitable at 0.10% slippage a side.
5. No year gives more than 60% of the total net profit, and at most one of 2023–2026 loses.
6. No look-ahead: cutting off later data leaves every earlier trade unchanged.

**Not a clean window, stated in advance:** S4 (12-month momentum on today's 28 large caps) made +25% a year on nearly the same recent years, so we already know momentum did well there. A pass here is therefore weaker evidence than it looks. S4 failed
because its older half lagged and its stock list had hindsight; this cohort removes the hindsight.

**TRAIN result (2017-04-03..2022-09-30, ₹20,000), written before TEST was opened:**

| Version | End | CAGR | Max drawdown | Sharpe | Trades | Win | PF | Expectancy | Gross / costs |
|---|---|---|---|---|---|---|---|---|---|
| 6M, monthly | ₹18,142 | −1.8% | 44.5% | 0.016 | 72 | 45.8% | 0.89 | −0.004R | ₹627 / ₹2,484 |
| 3M, monthly | ₹21,589 | +1.4% | 40.6% | 0.171 | 90 | 47.8% | 1.07 | +0.039R | ₹4,952 / ₹3,363 |
| 6M, twice a month | ₹25,072 | +4.2% | 34.3% | 0.306 | 85 | 48.2% | 1.26 | +0.073R | ₹8,320 / ₹3,249 |
| **3M, twice a month** | ₹25,102 | +4.3% | 38.5% | **0.311** | 120 | 45.0% | 1.18 | +0.051R | ₹9,999 / ₹4,897 |
| NIFTY 50, held | ₹37,079 | +12.0% | 38.4% | 0.71 | | | | | |

- **Locked: 3M, twice a month** (best net TRAIN Sharpe, as registered; the lead over 6M is not meaningful).
- Warning before TEST: every version trailed holding NIFTY on TRAIN, by 8% a year or more, and none reached +0.10R a trade.
- Data: 50 stocks (GRASIM was still a member on the source list), none with a missing session. Three Diwali evening sessions (2016, 2017, 2018) exist only in the NIFTY file and were dropped. Demergers scaled as registered: GRASIM
  2017-07-19 (−18%), TMPV 2025-10-14 (−12%), VEDL 2026-04-30 (−29%). The other overnight moves over 10% are market crashes, rallies, company news or dividends, and stay. Prices are split-adjusted, so a few shares look more affordable than they were.

**TEST result (2022-10-03..2027-01-01, 3M twice a month, opened once): FAIL, 4 of 6 criteria passed.**

| ₹20,000, costs included | Rotation, TRAIN | **Rotation, TEST** | NIFTY 50 held, TEST (no costs) |
|---|---|---|---|
| Net P&L (gross) | +₹5,102 (+₹9,999) | **+₹16,148 (+₹19,755)** | +₹9,579 |
| CAGR | 4.3% | **15.1%** | 9.7% |
| Max drawdown | 38.5% | **19.1% (₹5,501)** | 15.8% (₹4,834) |
| Sharpe | 0.31 | **0.90** | 0.80 |
| Trades / win rate | 120 / 45.0% | 89 / 46.1% | 1 |
| Profit factor | 1.18 | 2.03 | |
| Expectancy, avg win / loss | +0.051R, +0.53R / −0.34R | +0.152R, +0.63R / −0.26R | |

| Kill criterion | Result | |
|---|---|---|
| 1. Expectancy above +0.10R, gross at least 2 × costs | +0.152R (95% range +0.016 to +0.299R); 5.5 × | pass |
| 2. Better CAGR or Sharpe than NIFTY, and smaller max drawdown | better CAGR and Sharpe, but 19.1% against 15.8% | **fail** |
| 3. At or above the 95th percentile of 1,000 random portfolios | 88th (random: median +₹7,980, 95th percentile +₹20,183) | **fail** |
| 4. Profitable at 0.10% slippage a side | +₹14,093, 13.5% CAGR (0.20%: 13.1%) | pass |
| 5. No year above 60% of profit, at most one losing year in 2023–2026 | largest 2024, 41%; none lost | pass |
| 6. No look-ahead | 30 of 30 random cut-offs leave finished trades unchanged | pass |

- By year, rotation / NIFTY: 2022 Q4 +2.4 / +5.9%, 2023 +2.8 / +20.0%, 2024 +31.5 / +8.8%, 2025 +13.8 / +10.5%, 2026 +14.7 / −3.2%.
- Turnover: 89 trades (21 a year), about 5.9 × equity a year, held 25 sessions on average, 69% invested. Costs ₹3,607. The best three trades (SBIN, VEDL, IOC) made ₹9,588, 59% of the profit.
- **Trading day matters too much:** moving every check later by 0–9 sessions gives TEST CAGRs from 6.0% to 18.7% (median 15.4%) and drawdowns from 13.7% to 26.4%; 3 of 10 pass criterion 2. On TRAIN the same shifts give −6.9% to +6.1%, and none
  reaches NIFTY's 12.0%.
- **Whole period 2017–2027:** 8.4% a year, 38.5% drawdown, Sharpe 0.52, 90th percentile of random, against NIFTY's 11.0%, 38.4%, 0.73.
- The other versions on TEST, for context and not selectable: 6M monthly 10.8% a year, 3M monthly 3.1%, 6M twice a month 8.8%. The locked one won TRAIN by 0.005 of Sharpe, so its 15.1% owes something to luck.
- Without the market filter: 8.7% a year, 33.9% drawdown. Without the demerger adjustment: 15.2%. A second, independently written version gives the same ₹36,148 and 89 trades.
- Not included: dividends (either side) and income tax, which costs the rotation more, since its gains are short-term.
- Rejected under the owner's criteria. No order code, live intraday untouched. It is the best-behaved result so far, but re-tuning it on these years would only fit the noise; only new data can settle it.
