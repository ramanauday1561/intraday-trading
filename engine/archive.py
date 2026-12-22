"""Growing on-disk archive of 5-minute bars and headlines (committed to the repo by a daily job).

Yahoo only serves ~60 sessions of 5-minute data; saving each day's bars means history keeps growing.
Headlines are stored with their own publication time so replays stay point-in-time."""
import gzip
import json
import os
from datetime import datetime, timezone

import pandas as pd

from .config import IST, INDEX_SYMBOLS, UNIVERSE

ROOT = os.environ.get("ARCHIVE_DIR", "archive")
COLS = ["open", "high", "low", "close", "volume"]


def _safe(sym):
    return sym.replace("^", "IDX_").replace("&", "and").replace(".", "_")


def _bars_path(sym, res="5m"):
    return os.path.join(ROOT, res, _safe(sym) + ".csv.gz")


def _news_path(sym):
    return os.path.join(ROOT, "news", _safe(sym) + ".jsonl.gz")


def load_bars(sym, res="5m"):
    """res "5m" (the archive) or "1m" (1-minute Kite history, engine.download_kite --interval minute)."""
    p = _bars_path(sym, res)
    if not os.path.exists(p):
        return None
    df = pd.read_csv(p, index_col=0)
    df.index = pd.to_datetime(df.index, utc=True).tz_convert(IST)
    return df[COLS]


def merge_bars(old, new):
    if old is None:
        return new
    if new is None:
        return old
    df = pd.concat([old, new])
    return df[~df.index.duplicated(keep="last")].sort_index()


def save_bars(sym, df, res="5m"):
    os.makedirs(os.path.dirname(_bars_path(sym, res)), exist_ok=True)
    out = df.copy()
    out.index = out.index.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    out.round(4).to_csv(_bars_path(sym, res), compression="gzip")


def load_news(sym):
    p = _news_path(sym)
    if not os.path.exists(p):
        return []
    items = []
    with gzip.open(p, "rt") as f:
        for line in f:
            d = json.loads(line)
            d["ts"] = datetime.fromisoformat(d["ts"])
            items.append(d)
    return items


def save_news(sym, items):
    os.makedirs(os.path.dirname(_news_path(sym)), exist_ok=True)
    merged = {i["title"]: i for i in load_news(sym) + items}
    rows = sorted(merged.values(), key=lambda i: i["ts"])
    with gzip.open(_news_path(sym), "wt") as f:
        for i in rows:
            f.write(json.dumps({**i, "ts": i["ts"].astimezone(timezone.utc).isoformat()}) + "\n")
    return len(rows)


def all_symbols():
    idx = sorted(set(INDEX_SYMBOLS.values()) | {u[3] for u in UNIVERSE})
    return [u[0] + ".NS" for u in UNIVERSE] + idx


def update():
    """Fetch the latest Yahoo window + headlines and merge into the archive."""
    from . import news as newsmod
    from .market import fetch_many
    syms = all_symbols()
    got = fetch_many(syms, "60d", "5m")
    added = 0
    for s in syms:
        new = got.get(s)
        if new is None:
            continue
        old = load_bars(s)
        merged = merge_bars(old, new)
        if s in ("^NSEI", "RELIANCE.NS"):  # diagnostics: how far back does each source reach?
            span = lambda d: "none" if d is None else f"{d.index[0].date()}..{d.index[-1].date()} ({len(set(d.index.date))} sessions)"
            print(f"diag {s}: fetched {span(new)} | archive before {span(old)} | merged {span(merged)}")
        added += len(merged) - (0 if old is None else len(old))
        save_bars(s, merged)
    general = []
    for src, url in newsmod.GENERAL_FEEDS:
        general += newsmod.fetch_feed(url, src)
    import re
    n_news = 0
    for sym, name, *_ in UNIVERSE:
        items = newsmod.fetch_symbol_news(name, sym)
        key = re.compile(r"\b(%s|%s)\b" % (re.escape(name.split()[0]), re.escape(sym)), re.I)
        items += [i for i in general if key.search(i["title"])]
        n_news = save_news(sym, items)
    print(f"archive: +{added} bars across {len(syms)} symbols; RELIANCE-style news rows now {n_news}")


JOURNAL_DIR = os.environ.get("JOURNAL_DIR", os.path.join("data", "journal"))


VPS_LOG = "https://intraday.189-72-149-115.sslip.io/data/today_log.json"  # the owner's VPS (public data folder)


def save_journal(log, root=None):
    """Keep the day's live journal (what the app actually showed) as data/journal/<date>.json and refresh
    data/journal/index.json. Only live days are kept; re-saving a date overwrites it (a partial save made
    during a session is completed by the next run)."""
    root = root or JOURNAL_DIR
    if not log or log.get("mode") != "live" or not log.get("date"):
        return None
    os.makedirs(root, exist_ok=True)
    path = os.path.join(root, f"{log['date']}.json")
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = None
    size = lambda L: (len(L.get("checks") or {}), len(L.get("entries") or []))
    if old and old.get("date") == log["date"] and size(log) < size(old):
        # never replace a saved day with a poorer copy (21 Dec 2026: a late Pages run's 1-check journal overwrote
        # the VPS journal's 19 checks and 3 trades while the VPS could not be reached)
        print(f"kept the saved journal for {log['date']}: it has more checks/entries {size(old)} than this copy {size(log)}")
        return log["date"]
    with open(path, "w") as f:
        json.dump(log, f, indent=1)
    days = []
    for name in sorted(os.listdir(root)):
        if not name[:4].isdigit() or not name.endswith(".json"):
            continue
        with open(os.path.join(root, name)) as f:
            d = json.load(f)
        days.append({"date": d["date"], "signals": len(d.get("entries", [])), "net_r_gross": (d.get("summary") or {}).get("net_r_gross", 0.0)})
    with open(os.path.join(root, "index.json"), "w") as f:
        json.dump({"days": days}, f, indent=1)
    return log["date"]


OI_FILE = os.path.join(ROOT, "oi_eod.json")


def load_oi(before=None, path=None):
    """Latest end-of-day futures-OI snapshot dated before `before` (default today, IST): {name: oi}."""
    path = path or OI_FILE
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        snaps = json.load(f)
    before = before or datetime.now(IST).date().isoformat()
    dates = sorted(d for d in snaps if d < before)
    return snaps[dates[-1]] if dates else {}


def save_oi(day, oi, path=None, keep=30):
    path = path or OI_FILE
    snaps = {}
    if os.path.exists(path):
        with open(path) as f:
            snaps = json.load(f)
    snaps[day] = oi
    snaps = {d: snaps[d] for d in sorted(snaps)[-keep:]}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(snaps, f, indent=1)


def last_full_session(min_bars=60):
    """Latest date with a complete 5-minute Nifty session in the archive (GitHub can run the 16:15 job hours
    late, after midnight, so 'today' is not a safe choice)."""
    df = load_bars("^NSEI")
    if df is None:
        return None
    counts = df.groupby(df.index.date).size()
    full = counts[counts >= min_bars]
    return str(full.index[-1]) if len(full) else None


if __name__ == "__main__":
    import sys
    if "--last-session" in sys.argv:
        print(last_full_session() or "")
    elif "--save-oi" in sys.argv:
        from . import kite
        kc = kite.load_client()
        day = last_full_session()
        if not kc or not day:
            print("futures OI snapshot skipped (no Kite session today)")
        else:
            oi = kite.futures_oi(kc, {u[0] for u in UNIVERSE})
            save_oi(day, oi)
            print(f"saved futures OI for {len(oi)} stocks ({day})")
    elif "--save-journal" in sys.argv:
        from . import journal
        # The VPS runs the live engine (with Kite) and serves its journal; GitHub Pages is the fallback copy.
        vps = journal.fetch_previous(os.environ.get("INTRADAY_VPS_LOG", VPS_LOG))
        pages = journal.fetch_previous()
        rank = lambda L: (L.get("date") or "", len(L.get("checks") or {}), len(L.get("entries") or [])) if L else ("", 0, 0)
        log = vps if rank(vps) >= rank(pages) else pages
        print("journal source:", "VPS" if log is vps and vps else "GitHub Pages")
        print("saved live journal for", save_journal(log))
    else:
        update()
