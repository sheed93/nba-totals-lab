#!/usr/bin/env python3
"""JUPITER daily job: collect the results, settle, then record the forecasts of the coming games.

When the collection is incomplete, collect.py stops the job: no forecast is ever
made from missing games.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import collect  # noqa: E402
from jupiter import ledger, store  # noqa: E402
from jupiter.espn import read_injuries, upcoming_games  # noqa: E402
from jupiter.facts import season_of  # noqa: E402


def injury_report(data):
    """{player_id: {"status", "return_date"}}: ESPN now, else NEPTUNE's archive, else None. Read only."""
    try:
        return read_injuries(json.loads(collect.download(f"{collect.ESPN}/injuries")))
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        print("ESPN injury report unavailable:", str(error)[:200])
    file, teams = data / "injury_reports.jsonl", {}
    if not file.exists():
        return None
    for line in file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            teams[row["team"]] = row["players"]  # The last report of each team wins.
    return {str(p["id"]): {"status": p["status"], "return_date": p.get("return_date")}
            for players in teams.values() for p in players if p.get("id")}


def main(folder=collect.OUT, data=collect.DATA, clock=lambda: datetime.now(timezone.utc).replace(microsecond=0)):
    collect.main(folder, data, clock())
    now = clock()
    season = season_of(now)
    facts = [f for year in (season - 1, season) for f in store.load(folder, "players", year)]
    games = {}
    for shift in range(-1, 3):  # ESPN days follow US Eastern time.
        board = collect.download(f"{collect.ESPN}/scoreboard?dates={now + timedelta(days=shift):%Y%m%d}")
        games.update({game["game_id"]: game for game in upcoming_games(json.loads(board))})
    rows = ledger.forecast(facts, sorted(games.values(), key=lambda g: (g["tipoff"], g["game_id"])),
                           injury_report(data), now)
    written = ledger.record(folder, rows, now)
    result = ledger.evaluation(ledger.load(folder), store.load(folder, "players", season),
                               store.load(folder, "teams", season), now)
    (folder / "evaluation.json").write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Forecasts: {len(rows)} for {len({r['game_id'] for r in rows})} games, {written} new or changed. "
          f"Settled games: {result['comparison']['games']} with both models.")


if __name__ == "__main__":
    main()
