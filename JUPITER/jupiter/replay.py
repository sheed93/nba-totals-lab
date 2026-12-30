"""Forecasts recomputed for the games JUPITER did not forecast in time.

They use only what was known on the morning of each game (`replay=True`), with the
frozen 2.0 engine. They are for reading the past on the site: kept in their own file
and never read by the ledger, its verdicts, the confidence or the paper follow-up.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from . import ledger
from .facts import parse_time
from .projection import TARGETS, Projector
from .scoring import mean

COLUMNS = ("game_id", "kind", "subject_id", "name", "tipoff", "team", "opponent", "is_home", "games", "minutes",
           "average_minutes") + TARGETS + tuple(f"average_{name}" for name in TARGETS)


def _file(folder, season):
    return folder / f"replay_{season}.csv"


def load(folder, season):
    file = _file(folder, season)
    if not file.exists():
        return []
    with file.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def missing(facts, season, done):
    """{day: {game_id: [facts]}} of the finished regular-season games not in `done`."""
    days = defaultdict(lambda: defaultdict(list))
    for fact in facts:
        if fact["season"] == season and fact["stage"] == "REGULAR" and fact["game_id"] not in done:
            days[(parse_time(fact["tipoff"]) - timedelta(hours=10)).date()][fact["game_id"]].append(fact)
    return days


def compute(facts, season, done):
    rows = []
    for day, games in sorted(missing(facts, season, done).items()):
        projector = Projector(facts, datetime(day.year, day.month, day.day, 15, tzinfo=timezone.utc), replay=True)
        for game, present in sorted(games.items()):
            for team, opponent, is_home in sorted({(f["team"], f["opponent"], int(f["is_home"])) for f in present}):
                base = {"game_id": game, "tipoff": present[0]["tipoff"], "team": team, "opponent": opponent, "is_home": is_home}
                result = projector.team(team, opponent)
                if result["available"]:
                    own = [box["totals"] for box in projector.boxes if box["team"] == team]
                    rows.append(dict(base, kind="team", subject_id=team, name=team, games=result["games"], minutes="",
                                     average_minutes="", **ledger.numbers(result["means"], own)))
                for fact in sorted((f for f in present if f["team"] == team), key=lambda f: f["player_id"]):
                    history = projector.players.get(fact["player_id"], [])
                    average = mean(f["seconds"] for f in history) / 60 if history else 0
                    result = projector.player(fact["player_id"], opponent)
                    if result["available"] and average >= ledger.MIN_LISTED_MINUTES:
                        rows.append(dict(base, kind="player", subject_id=fact["player_id"], name=fact["player_name"],
                                         games=result["games"], minutes=round(result["minutes"], 2), average_minutes=round(average, 2),
                                         **ledger.numbers(result["means"], [f["stats"] for f in history])))
    return rows


def update(folder, facts, season, forecast_games):
    """Append the games that nothing covers yet. Returns how many were added."""
    old = load(folder, season)
    rows = compute(facts, season, {row["game_id"] for row in old} | set(forecast_games))
    if rows:
        fresh = not old
        with _file(folder, season).open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            if fresh:
                writer.writerow(COLUMNS)
            writer.writerows([row[k] for k in COLUMNS] for row in rows)
    return len({row["game_id"] for row in rows})
