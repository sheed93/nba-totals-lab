#!/usr/bin/env python3
"""Replay a season with the production engine and compare it with season averages.

    pip install pandas pyarrow
    python JUPITER/evaluate.py player_box_2026.parquet player_box_2027.parquet

Files: https://github.com/sportsdataverse/sportsdataverse-data (release
espn_nba_player_boxscores). The last file is evaluated; earlier ones are history.
Each day is forecast at 15:00 UTC with replay=True. Regular season only.
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jupiter.espn import read_rows  # noqa: E402
from jupiter.facts import parse_time, played  # noqa: E402
from jupiter.projection import TARGETS, Projector  # noqa: E402
from jupiter.stats import team_games  # noqa: E402

MIN_AVERAGE_MINUTES = 20


def load(path):
    import pandas
    frame = pandas.read_parquet(path)
    rows = frame[frame.season_type == 2].to_dict("records")
    return read_rows(rows, ingested_at=datetime.now(timezone.utc))


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def game_day(tipoff):
    return (parse_time(tipoff) - timedelta(hours=10)).date()


def summarize(errors, samples=1000):
    """errors: {statistic: {game: [(engine error, average error)]}}; bootstrap over games, not rows."""
    rng, report = random.Random(1), {}
    for name, games in errors.items():
        blocks = [(sum(a - b for a, b in rows), len(rows)) for rows in games.values()]
        draws = sorted(sum(b[0] for b in pick) / sum(b[1] for b in pick)
                       for pick in (rng.choices(blocks, k=len(blocks)) for _ in range(samples)))
        rows = [r for block in games.values() for r in block]
        report[name] = {"rows": len(rows), "games": len(games), "engine_mae": round(mean(r[0] for r in rows), 3),
                        "season_average_mae": round(mean(r[1] for r in rows), 3),
                        "difference_95": [round(draws[int(samples * 0.025)], 3), round(draws[int(samples * 0.975) - 1], 3)]}
    return report


def evaluate(facts, season):
    days = defaultdict(list)
    for fact in played(facts, season=season):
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
    everything, refused = [], []
    for path in sys.argv[1:]:
        accepted, rejected = load(path)
        if len(rejected) > 0.01 * (len(accepted) + len(rejected)):
            raise SystemExit(f"{path}: {len(rejected)} rows refused, first: {rejected[0]['reason']}")
        everything += accepted
        refused += rejected
    season = max(f["season"] for f in everything)
    print(json.dumps({"season": season, "facts": len(everything), "rejected": len(refused),
                      "rejected_examples": refused[:3], **evaluate(everything, season)}, indent=1))
