"""Is the collection complete, and do the players add up to the official team totals?"""
from __future__ import annotations

from collections import defaultdict

from .facts import STATS
from .store import latest

MIN_COVERAGE = 0.99


def season_report(players, teams, expected, rejected=()):
    """`expected`: ids of every finished official game, from a calendar and not from the box scores."""
    players, teams = latest("players", players), latest("teams", teams)
    sums, on_court, sides = defaultdict(lambda: dict.fromkeys(STATS, 0.0)), defaultdict(int), defaultdict(set)
    for fact in players.values():
        if fact["status"] == "PLAYED":
            key = fact["game_id"], fact["team"]
            on_court[key] += 1
            for name in STATS:
                sums[key][name] += fact["stats"][name] or 0
    differences = []
    for (game, team), row in sorted(teams.items()):
        if on_court[game, team] >= 5:
            sides[game].add(team)
        for name, official in row["totals"].items():
            if official is not None and official != sums[game, team][name]:
                differences.append([game, team, name, int(sums[game, team][name]), int(official)])
    complete = {game for game, both in sides.items() if len(both) == 2}
    expected = set(expected) | {game for game, _ in teams}
    missing = sorted(expected - complete)
    tipoffs = [row["tipoff"] for row in teams.values()]
    return {"games_expected": len(expected), "games_complete": len(expected) - len(missing),
            "coverage": round(1 - len(missing) / len(expected), 5) if expected else None, "missing_games": missing,
            "player_rows": len(players), "played_rows": sum(on_court.values()), "team_rows": len(teams),
            "first_game": min(tipoffs, default=None), "last_game": max(tipoffs, default=None),
            "comparisons": sum(v is not None for row in teams.values() for v in row["totals"].values()),
            "differences_columns": ["game_id", "team", "statistic", "players_sum", "official"],
            "differences": differences, "rejected_rows": list(rejected)}


def acceptable(report):
    """Up to one game may be late; beyond that, 99 % of the games are required."""
    return len(report["missing_games"]) <= max(1, (1 - MIN_COVERAGE) * report["games_expected"])
