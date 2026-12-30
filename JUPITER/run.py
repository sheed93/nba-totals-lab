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
from jupiter.espn import upcoming_games  # noqa: E402
from jupiter.facts import season_of  # noqa: E402


def injury_status(data):
    """{team: {player_id: status}} from the last report NEPTUNE archived for each team. Read only."""
    file, teams = data / "injury_reports.jsonl", {}
    if file.exists():
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                teams[row["team"]] = {str(p["id"]): p["status"] for p in row["players"] if p.get("id")}
    return teams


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
                           injury_status(data), now)
    written = ledger.record(folder, rows, now)
    result = ledger.evaluation(ledger.load(folder), store.load(folder, "players", season),
                               store.load(folder, "teams", season), now)
    (folder / "evaluation.json").write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Forecasts: {len(rows)} for {len({r['game_id'] for r in rows})} games, {written} new or changed. "
          f"Settled games: {result['games_settled']}.")


if __name__ == "__main__":
    main()
