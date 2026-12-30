#!/usr/bin/env python3
"""Replay a season with the production engine and compare it with season averages.

    python JUPITER/evaluate.py data/jupiter 2027

The folder holds the files written by collect.py (data branch). The season
before is used as history. Each day is forecast at 15:00 UTC with replay=True.
Regular season only.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jupiter import store  # noqa: E402
from jupiter.facts import parse_time, played  # noqa: E402
from jupiter.projection import TARGETS, Projector  # noqa: E402
from jupiter.scoring import mean, summarize  # noqa: E402
from jupiter.stats import team_games  # noqa: E402

MIN_AVERAGE_MINUTES = 20


def game_day(tipoff):
    return (parse_time(tipoff) - timedelta(hours=10)).date()


def evaluate(facts, season):
    days = defaultdict(list)
    for fact in played(facts, season=season):
        if fact["stage"] == "REGULAR":
            days[game_day(fact["tipoff"])].append(fact)
    players, teams, minutes = (defaultdict(lambda: defaultdict(list)) for _ in range(3))
    for day, today in sorted(days.items()):
        projector = Projector(facts, datetime(day.year, day.month, day.day, 15, tzinfo=timezone.utc), replay=True)
        for fact in today:
            history = projector.players.get(fact["player_id"], [])
            forecast = projector.player(fact["player_id"], fact["opponent"])
            if not forecast["available"] or mean(h["seconds"] for h in history) < 60 * MIN_AVERAGE_MINUTES:
                continue
            actual = fact["seconds"] / 60
            minutes["minutes"][fact["game_id"]].append(
                (abs(forecast["minutes"] - actual), abs(mean(h["seconds"] for h in history) / 60 - actual)))
            for name in TARGETS:
                average = mean(h["stats"][name] for h in history)
                players[name][fact["game_id"]].append(
                    (abs(forecast["means"][name] - fact["stats"][name]), abs(average - fact["stats"][name])))
        for box in team_games(today).values():
            forecast = projector.team(box["team"], box["opponent"])
            if not forecast["available"]:
                continue
            own = [b["totals"] for b in projector.boxes if b["team"] == box["team"]]
            for name in TARGETS:
                teams[name][box["game_id"]].append((abs(forecast["means"][name] - box["totals"][name]),
                                                    abs(mean(o[name] for o in own) - box["totals"][name])))
    return {"players": {**summarize(minutes), **summarize(players)}, "teams": summarize(teams)}


if __name__ == "__main__":
    folder, season = Path(sys.argv[1]), int(sys.argv[2])
    everything = store.load(folder, "players", season - 1) + store.load(folder, "players", season)
    print(json.dumps({"season": season, "facts": len(everything), **evaluate(everything, season)}, indent=1))
