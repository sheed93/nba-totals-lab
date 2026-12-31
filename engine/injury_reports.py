#!/usr/bin/env python3
"""Record announced player absences as they are published (research input, unused by the model).

data/injury_reports.jsonl gets one row per team each time its report changes, so
the report known at any moment is the team's last row captured before it.
"""
from __future__ import annotations

import json
import re

from calibration_engine import read_jsonl
from quant_pipeline import ALIASES, DATA, ESPN, get_json

REPORTS = DATA / "injury_reports.jsonl"
WORD = re.compile(r"\b(probable|questionable|doubtful|game-time)\b", re.I)
MIN_TEAMS = 10  # Fewer teams means a broken answer, not a healthy league.
TEAM_CODES = {alias: code for code, aliases in ALIASES.items() for alias in aliases}


def athlete_id(athlete):
    """ESPN omits the id on this endpoint; the player links carry it."""
    if athlete.get("id"):
        return str(athlete["id"])
    for link in athlete.get("links") or []:
        match = re.search(r"/id/(\d+)", str(link.get("href") or ""))
        if match:
            return match.group(1)
    return None


def uncertainty(item):
    """ESPN's status lumps every doubt together; its comment often says how strong it is."""
    found = WORD.search(str(item.get("shortComment") or "")) if item.get("status") == "Day-To-Day" else None
    return {"word": found.group(1).lower()} if found else {}


def parse_reports(payload):
    """Return {team: [{id, name, status, reported_at, return_date}]} for all 30 teams."""
    teams, seen = {code: [] for code in ALIASES}, set()
    for block in payload.get("injuries") or []:
        code = TEAM_CODES.get(str(block.get("displayName") or "").strip().lower())
        if not code:
            continue
        seen.add(code)
        for item in block.get("injuries") or []:
            athlete = item.get("athlete") or {}
            if not athlete.get("displayName") or not item.get("status"):
                continue
            teams[code].append({"id": athlete_id(athlete), "name": athlete["displayName"], "status": item["status"],
                                "reported_at": item.get("date"),
                                "return_date": (item.get("details") or {}).get("returnDate"),
                                **uncertainty(item)})
        teams[code].sort(key=lambda player: player["name"])
    if len(seen) < MIN_TEAMS:
        raise RuntimeError(f"ESPN injury report covers only {len(seen)} teams; nothing recorded.")
    return teams


def record_reports(now):
    """Append the teams whose report changed since their last recorded row."""
    teams = parse_reports(get_json(ESPN + "/injuries"))
    latest = {row.get("team"): row.get("players") for row in read_jsonl(REPORTS)}
    changed = [{"captured_at": now.isoformat(), "team": code, "players": players}
               for code, players in teams.items() if latest.get(code) != players]
    with REPORTS.open("a", encoding="utf-8") as handle:
        for row in changed:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    return {"status": "connected", "players": sum(map(len, teams.values())), "teams_changed": len(changed)}
