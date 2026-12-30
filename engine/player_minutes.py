#!/usr/bin/env python3
"""Collect minutes and points per player for archived games (research input for absences)."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from quant_pipeline import ESPN, canonical_code, get_json

DATA = Path(__file__).resolve().parents[1] / "data"
ARCHIVE = DATA / "game_history.json"
OUTPUT = DATA / "player_minutes.json"


def parse_players(summary):
    """Return {team: {athlete_id: [minutes, points, name]}} for players who took the floor."""
    teams = {}
    for block in (summary.get("boxscore") or {}).get("players") or []:
        code = canonical_code((block.get("team") or {}).get("abbreviation"))
        for group in block.get("statistics") or []:
            labels = [str(x).upper() for x in group.get("names") or group.get("labels") or []]
            if "MIN" not in labels or "PTS" not in labels:
                continue
            for row in group.get("athletes") or []:
                athlete, stats = row.get("athlete") or {}, row.get("stats") or []
                try:
                    minutes = float(stats[labels.index("MIN")])
                    points = float(stats[labels.index("PTS")])
                except (IndexError, TypeError, ValueError):
                    continue
                if athlete.get("id") and minutes > 0:
                    teams.setdefault(code, {})[str(athlete["id"])] = [minutes, points, athlete.get("displayName")]
    return teams


def fetch(game_id):
    try:
        return game_id, parse_players(get_json(ESPN + "/summary?event=" + game_id))
    except Exception as exc:
        print("Skipped", game_id, str(exc)[:120])
        return game_id, {}


def main():
    archive = json.loads(ARCHIVE.read_text(encoding="utf-8"))["games"]
    known = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    missing = [game_id for game_id in archive if game_id not in known]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for game_id, teams in pool.map(fetch, missing):
            if len(teams) == 2:
                known[game_id] = teams
    if len(known) < 0.9 * len(archive):
        raise RuntimeError(f"Only {len(known)} of {len(archive)} games have player data.")
    OUTPUT.write_text(json.dumps(known, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Player minutes: {len(known)} games, {len(missing)} requested.")


if __name__ == "__main__":
    main()
