"""Scheduled market events used by the analysis (not by live scoring).

US Fed (FOMC) rate decisions are announced at 14:00 US Eastern on the second day of each meeting: 00:30 IST (23:30
IST in US summer time), after the NSE close. So the first NSE session after the decision date is the one that reacts.
Dates: federalreserve.gov/monetarypolicy/fomccalendars.htm (checked 2026-12-09).
"""
from datetime import date

FOMC_DECISIONS = (
    "2022-11-02", "2022-12-14",
    "2023-02-01", "2023-03-22", "2023-05-03", "2023-06-14", "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13",
    "2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
    "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
    "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28", "2026-12-09",
)


def post_fomc_sessions(sessions, max_gap_days=5):
    """sessions: ISO dates of NSE sessions -> the set of first sessions after each Fed decision. A decision with no
    session within max_gap_days after it (outside the history, or a gap in the data) is left out."""
    sessions = sorted(sessions)
    out = set()
    for d in FOMC_DECISIONS:
        nxt = next((s for s in sessions if s > d), None)
        if nxt and (date.fromisoformat(nxt) - date.fromisoformat(d)).days <= max_gap_days:
            out.add(nxt)
    return out
