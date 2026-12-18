"""Static configuration: universe, thresholds and the regime weight matrix."""
from datetime import timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

MARKET_OPEN = (9, 15)
# Entry window = the window the backtests test: signals may use completed 5-minute bars labelled
# 10:00 through 14:30 (the 15-minute checkpoints of engine.backtest). Live, that is 10:05 to 14:40.
ENTRY_FIRST_BAR = (10, 0)
ENTRY_LAST_BAR = (14, 30)
BAR_MINUTES = 5
MARKET_CLOSE = (15, 30)

# Pillar order: fundamental, price_action, institutional, macro
REGIME_WEIGHTS = {
    "TRENDING":     {"fundamental": 0.10, "price_action": 0.40, "institutional": 0.40, "macro": 0.10},
    "RANGE_BOUND":  {"fundamental": 0.25, "price_action": 0.15, "institutional": 0.50, "macro": 0.10},
    "EVENT_DRIVEN": {"fundamental": 0.50, "price_action": 0.10, "institutional": 0.30, "macro": 0.10},
    "MACRO_SHOCK":  {"fundamental": 0.05, "price_action": 0.15, "institutional": 0.20, "macro": 0.60},
    # Not in the source blueprint: neutral blend used when no regime's criteria are met.
    "TRANSITIONAL": {"fundamental": 0.20, "price_action": 0.30, "institutional": 0.40, "macro": 0.10},
}

# Event taxonomy: (tier, event, probability of sustainable momentum, regex)
TAXONOMY = [
    (1, "EARNINGS", 0.85, r"\b(q[1-4]\s*(fy\s*\d+)?|quarterly|net profit|profit (jumps|surges|rises|falls|slumps|drops)|results?|earnings|pat\b|ebitda)"),
    (1, "USFDA", 0.85, r"\b(usfda|u\.s\. fda|us fda|anda|form 483|warning letter|establishment inspection|eir\b)"),
    (1, "REGULATORY", 0.78, r"\b(sebi|rbi)\b.*\b(ban|bar|penalt|fine|order|probe|audit|restrict|risk weight|curb|action|investigat)|\bforensic audit|trading ban"),
    (2, "ORDER_WIN", 0.60, r"\b(bags?|wins?|secures?|receives?|awarded|lands?)\b.*\b(order|contract|project)"),
    (2, "PROMOTER_PLEDGE", 0.60, r"\bpledge[ds]?\b.*\b(invok|sold|sell)|\binvocation\b"),
    (3, "MOU", 0.25, r"\b(mou|memorandum of understanding|ties up|partnership|collaborat|pact)"),
]

POS_EARN = r"\b(beat|beats|surge|jump|soar|record|rise|rises|up \d+|growth)\b"
NEG_EARN = r"\b(miss|misses|slump|plunge|fall|falls|drop|drops|decline|loss|down \d+)\b"

SCORE_THRESHOLD = 0.20          # |composite| needed for a directional call
OVERRIDE_MIN_CONVICTION = 40
# Exit policy adopted 2026-11-01 (docs/IMPROVEMENT_LOG.md): stop 2x the base ATR stop, 2R target,
# stop moved to entry after +1R. Entry filters still use the base stop.
EXIT_STOP_MULT = 2.0
EXIT_TARGET_R = 2.0
# Breakeven trigger in R. Env override only for backtest experiments (2026-11-25, docs/IMPROVEMENT_LOG.md).
EXIT_BREAKEVEN_R = float(__import__("os").environ.get("EXIT_BREAKEVEN_R", "1.0"))
VPIN_TOXIC = 0.55
MIN_TURNOVER_CR = 75.0          # avg daily turnover proxy (INR crore) - SEBI F&O criterion
CIRCUIT_WARN_PCT = 2.0
DEFAULT_BAND_PCT = 10.0         # F&O stocks: dynamic bands; 10% default
LPP_PCT = 0.40
LPP_MIN_PREMIUM = 50.0
RISK_FREE = 0.065
LEVERAGE = 5.0                  # intraday (MIS) leverage cap on position notional
COST_PCT = 0.06                 # legacy flat estimate; costs now use engine/charges.py (Zerodha's intraday schedule)
COST_CAPITAL, COST_RISK_PCT = 20000.0, 5.0   # account the charges are modelled at (the VPS order server's defaults)

# Approximate market caps (INR crore) for order-value materiality. Static: refresh periodically.
# (symbol, name, sector, sector_index, mcap_cr)
UNIVERSE_CORE = [
    ("RELIANCE", "Reliance Industries", "Energy", "^CNXENERGY", 1900000),
    ("TCS", "Tata Consultancy Services", "IT", "^CNXIT", 1350000),
    ("HDFCBANK", "HDFC Bank", "Banking", "^NSEBANK", 1450000),
    ("ICICIBANK", "ICICI Bank", "Banking", "^NSEBANK", 1000000),
    ("INFY", "Infosys", "IT", "^CNXIT", 650000),
    ("SBIN", "State Bank of India", "Banking", "^NSEBANK", 750000),
    ("AXISBANK", "Axis Bank", "Banking", "^NSEBANK", 380000),
    ("KOTAKBANK", "Kotak Mahindra Bank", "Banking", "^NSEBANK", 400000),
    ("BAJFINANCE", "Bajaj Finance", "Financials", "^NSEBANK", 560000),
    ("BHARTIARTL", "Bharti Airtel", "Telecom", "^NSEI", 1100000),
    ("ITC", "ITC", "FMCG", "^CNXFMCG", 520000),
    ("HINDUNILVR", "Hindustan Unilever", "FMCG", "^CNXFMCG", 560000),
    ("LT", "Larsen & Toubro", "Infrastructure", "^NSEI", 520000),
    ("MARUTI", "Maruti Suzuki", "Auto", "^CNXAUTO", 400000),
    ("M&M", "Mahindra & Mahindra", "Auto", "^CNXAUTO", 400000),
    ("SUNPHARMA", "Sun Pharma", "Pharma", "^CNXPHARMA", 420000),
    ("DRREDDY", "Dr. Reddy's", "Pharma", "^CNXPHARMA", 100000),
    ("CIPLA", "Cipla", "Pharma", "^CNXPHARMA", 125000),
    ("TATASTEEL", "Tata Steel", "Metals", "^CNXMETAL", 200000),
    ("JSWSTEEL", "JSW Steel", "Metals", "^CNXMETAL", 250000),
    ("HINDALCO", "Hindalco", "Metals", "^CNXMETAL", 160000),
    ("ONGC", "ONGC", "Energy", "^CNXENERGY", 300000),
    ("NTPC", "NTPC", "Power", "^NSEI", 330000),
    ("POWERGRID", "Power Grid", "Power", "^NSEI", 280000),
    ("HAL", "Hindustan Aeronautics", "Defence", "^NSEI", 300000),
    ("BEL", "Bharat Electronics", "Defence", "^NSEI", 270000),
    ("WIPRO", "Wipro", "IT", "^CNXIT", 280000),
    ("HCLTECH", "HCL Technologies", "IT", "^CNXIT", 450000),
]
# The rest of the NIFTY 50 (as last known: Kite skips any symbol it no longer lists). All F&O stocks: no fixed
# circuit band, full intraday leverage, tight spreads. Tata Motors is left out (its 2025 demerger breaks the history).
NIFTY50_EXTRA = [
    ("ADANIENT", "Adani Enterprises", "Infrastructure", "^NSEI", 280000),
    ("ADANIPORTS", "Adani Ports", "Infrastructure", "^NSEI", 300000),
    ("APOLLOHOSP", "Apollo Hospitals", "Pharma", "^CNXPHARMA", 100000),
    ("ASIANPAINT", "Asian Paints", "FMCG", "^CNXFMCG", 230000),
    ("BAJAJ-AUTO", "Bajaj Auto", "Auto", "^CNXAUTO", 240000),
    ("BAJAJFINSV", "Bajaj Finserv", "Financials", "^NSEBANK", 320000),
    ("BRITANNIA", "Britannia", "FMCG", "^CNXFMCG", 130000),
    ("COALINDIA", "Coal India", "Energy", "^CNXENERGY", 240000),
    ("EICHERMOT", "Eicher Motors", "Auto", "^CNXAUTO", 150000),
    ("ETERNAL", "Eternal (Zomato)", "Consumer", "^NSEI", 280000),
    ("GRASIM", "Grasim", "Materials", "^NSEI", 180000),
    ("HDFCLIFE", "HDFC Life", "Financials", "^NSEBANK", 160000),
    ("HEROMOTOCO", "Hero MotoCorp", "Auto", "^CNXAUTO", 100000),
    ("INDUSINDBK", "IndusInd Bank", "Banking", "^NSEBANK", 70000),
    ("JIOFIN", "Jio Financial", "Financials", "^NSEBANK", 200000),
    ("NESTLEIND", "Nestle India", "FMCG", "^CNXFMCG", 230000),
    ("SBILIFE", "SBI Life", "Financials", "^NSEBANK", 180000),
    ("SHRIRAMFIN", "Shriram Finance", "Financials", "^NSEBANK", 120000),
    ("TATACONSUM", "Tata Consumer", "FMCG", "^CNXFMCG", 110000),
    ("TECHM", "Tech Mahindra", "IT", "^CNXIT", 150000),
    ("TITAN", "Titan", "Consumer", "^NSEI", 320000),
    ("TRENT", "Trent", "Consumer", "^NSEI", 180000),
    ("ULTRACEMCO", "UltraTech Cement", "Materials", "^NSEI", 340000),
]
# Which stocks the engine scans (2026-11-26, docs/IMPROVEMENT_LOG.md). "core" = the 28 tested so far (live default);
# "nifty50" = core + the rest of the NIFTY 50. Env override for the pre-registered experiment.
UNIVERSE_SET = __import__("os").environ.get("UNIVERSE_SET", "core").strip().lower()
UNIVERSE = UNIVERSE_CORE + (NIFTY50_EXTRA if UNIVERSE_SET == "nifty50" else [])

INDEX_SYMBOLS = {"NIFTY": "^NSEI", "BANKNIFTY": "^NSEBANK", "VIX": "^INDIAVIX"}

# Day rules (pre-registered 2026-11-09, see engine/dayrules.py)
DAY_LOSS_LIMIT_R = -2.0      # no new trades once today's closed trades total this or worse
CHECKPOINT_MINUTES = 15      # live signals are evaluated on the same 15-minute grid as the replays
DEFAULT_RISK_PCT = 1.0       # default paper/sizing risk per trade

# Target experiment (pre-registered 2026-11-17, docs/IMPROVEMENT_LOG.md): "2R" = current target; "none" = no target,
# only the stop, breakeven after +1R and the 15:05 exit. Env override only for backtest experiments.
EXIT_TARGET_MODE = __import__("os").environ.get("EXIT_TARGET_MODE", "2R")

# ATR range gate (experiment pre-registered 2026-11-11, docs/IMPROVEMENT_LOG.md). "current" = as tested so far:
# target = rr x base stop, with rr = 3 for strong signals in a TRENDING regime. "rr2" = judge every signal on the
# 2R target the trades actually use. "off" = no range gate. Env override only for backtest experiments.
import os as _os
ATR_RANGE_MODE = _os.environ.get("ATR_RANGE_MODE", "current")

# Entry filters (added 2026-11-18 from the 18 Nov review, docs/IMPROVEMENT_LOG.md). Comma list; "none" disables all.
#   late  = no new entries on bars after LATE_LAST_BAR (late trades rarely have time to reach 2R before 15:05)
#   chase = skip a short once price is CHASE_MAX_ATR daily ATRs below the day's high (a long: above the day's low)
#   cost  = skip when the round-trip charges at the order server's sizing exceed COST_MAX_R of the risk
# Env override only for backtest experiments.
#   nifty = trade only with NIFTY: long only if NIFTY is above its open at the signal bar, short only if below
#           (added 2026-11-20; off by default since 2026-11-21: failed its pre-registered 4-year check)
ENTRY_FILTERS = {f for f in _os.environ.get("ENTRY_FILTERS", "late,chase,cost").split(",") if f and f != "none"}
LATE_LAST_BAR = (13, 30)
CHASE_MAX_ATR = 0.75
# COST_MAX_R env override: experiment pre-registered 2026-12-14 (0.10 live vs 0.08 vs 0.06), backtest only until adopted.
COST_MAX_R = float(_os.environ.get("COST_MAX_R", "0.10"))

# Same-direction cap (pre-registered 2026-12-08, live 2026-12-09..2026-12-16, removed 2026-12-16 at the owner's
# request; docs/IMPROVEMENT_LOG.md): no new trade while this many trades in the same direction are already open.
# 0 = no cap (live). Env override for experiments.
DAY_MAX_OPEN_SAME = int(_os.environ.get("DAY_MAX_OPEN_SAME", "0"))

# Direction lock on/off (on = live since 2026-11-09). "off" only for the 4-year experiment registered 2026-12-17.
DAY_DIRECTION_LOCK = _os.environ.get("DAY_DIRECTION_LOCK", "on").strip().lower()

# HAWKES gate on/off (on = live). "off" only for the 4-year experiment registered 2026-12-18 (docs/IMPROVEMENT_LOG.md).
HAWKES_GATE = _os.environ.get("HAWKES_GATE", "on").strip().lower()

# Breadth experiment (pre-registered 2026-12-10, docs/IMPROVEMENT_LOG.md): "on" = take a long only if at least as many
# of the scanned stocks lean long as short at that checkpoint (a short: the reverse). "off" = as live. Backtest only.
DIRECTION_BREADTH = _os.environ.get("DIRECTION_BREADTH", "off").strip().lower()

# Scoring inputs (2026-11-19, docs/IMPROVEMENT_LOG.md). "tested" = score only on what the 4-year Kite backtest can
# see (bars, NIFTY/sector/VIX): live option chains, futures OI, NIFTY GEX and news are still fetched and shown, but
# do not change direction, regime, stops or blockers, so live trades the engine that was tested. "all" = as before.
SCORING_INPUTS = _os.environ.get("SCORING_INPUTS", "tested")
