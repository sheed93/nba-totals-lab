#!/usr/bin/env python3
"""Lightweight ESPN settlement monitor for already-recorded NEPTUNE forecasts.

Runs independently of the heavier projection/market pipeline. It never creates
new predictions: it only reconciles immutable pregame ledger entries against
completed ESPN scoreboard events.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from quant_pipeline import scoreboard, extract_events, capture_ledger

ET = ZoneInfo("America/New_York")


def monitor(now=None):
    now = now or datetime.now(timezone.utc)
    today_et = now.astimezone(ET).date()
    dates = [today_et - timedelta(days=1), today_et]
    events_by_id = {}
    errors = []

    for day in dates:
        label = day.strftime("%Y%m%d")
        board = scoreboard(label)
        for event in board.get("events", []) or []:
            event_id = str(event.get("id") or "")
            if event_id:
                events_by_id[event_id] = event

    if not events_by_id:
        raise RuntimeError("ESPN returned no scoreboard events for ET today/yesterday.")

    games = extract_events({"events": list(events_by_id.values())})
    completed = [g for g in games if g.get("completed")]
    report = capture_ledger(games, now, record_observations=False)

    print(
        "Settlement monitor:",
        f"{len(games)} scoreboard games,",
        f"{len(completed)} completed,",
        f"{report.get('settled_matches', 0)} total settled forecasts,",
        f"{report.get('prediction_count', 0)} predictions in ledger."
    )
    return report


if __name__ == "__main__":
    monitor()
