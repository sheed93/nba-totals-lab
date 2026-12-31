"""JUPITER'S OWN RECORD, night after night: everything it said, not only what COACH picked.

Three questions, each on all the lines there are:
1. every forecast really recorded before the game, against the season average;
2. every game: winner, total and margin;
3. every subject and statistic with a tight price, on the side JUPITER prefers, at the price
   really payable. COACH's picks and what he left aside are counted apart, to see if he sorts well.

A view, recomputed at each pass from the ledgers: nothing is written elsewhere, nothing enters
a calculation, and the official verdicts keep their own rules (ledger, markets, coach).
"""
from __future__ import annotations

from collections import defaultdict

from . import absences, coach, ledger, projection, teams
from .coach import _day
from .store import latest

VERSION = "daily-1.0"
STATS = ("points", "rebounds", "assists", "three_pointers_made", "steals", "blocks", "turnovers")
GROUPS = ("props", "defense", "team", "total", "winner", "spread")


def forecasts(rows, starts):
    """{(game, kind, subject): row}: what the site showed last before the game (4.0 teams, 3.0 players, else 2.0)."""
    out = {}
    for version in (projection.MODEL_VERSION, absences.MODEL_VERSION, teams.MODEL_VERSION):
        chosen = ledger.official([r for r in rows if r["model_version"] == version], starts)
        out.update({key: row for key, row in chosen.items() if key[1] == "team" or version != teams.MODEL_VERSION})
    return out


def _said(chosen, facts, boxes):
    """[(kind, stat, error, error of the season average)] for each figure that has a result."""
    out, absent = [], 0
    for (game, kind, subject), row in chosen.items():
        if kind == "team":
            actual = boxes[game, subject]["totals"] if (game, subject) in boxes else None
        else:
            fact = facts.get((game, subject))
            actual = fact["stats"] if fact and fact["status"] == "PLAYED" else None
        if actual is None:
            absent += 1
            continue
        for stat in STATS:
            if actual[stat] is not None and row[stat] != "" and row[f"average_{stat}"] != "":
                out.append((kind, stat, abs(float(row[stat]) - actual[stat]), abs(float(row[f"average_{stat}"]) - actual[stat])))
    return out, absent


def _errors(said):
    if not said:
        return None
    return {"figures": len(said), "own": round(sum(s[2] for s in said) / len(said), 2), "usual": round(sum(s[3] for s in said) / len(said), 2),
            "closer": sum(s[2] < s[3] for s in said), "farther": sum(s[2] > s[3] for s in said)}


def _games(chosen, boxes):
    """[(winner found, error on the total, error on the margin)] per game."""
    sides, out = defaultdict(dict), []
    for (game, kind, subject), row in chosen.items():
        if kind == "team" and (game, subject) in boxes:
            sides[game][subject] = float(row["points"]), boxes[game, subject]["totals"]["points"]
    for pair in sides.values():
        if len(pair) == 2:
            (mine, real), (other, real_other) = (pair[k] for k in sorted(pair))
            out.append(((mine > other) == (real > real_other), abs(mine + other - real - real_other), abs(mine - other - real + real_other)))
    return out


def _bets(settled):
    """Won lines against the mean price paid: the share to beat."""
    done = [s for s in settled if s[1] is not None]
    if not done:
        return None
    score = coach._score(done)
    return {"lines": score["settled"], "won": score["won"], "games": score["games"], "gain": score["mean_gain"], "gain_95": score["gain_95"],
            "price": round(sum(float(r["cost"]) for r, _, _ in done) / len(done), 4)}


def _night(said, absent, games, settled):
    """The same summary for one night or for all of them."""
    picked = {tuple(r[k] for k in coach.KEY) for r, _, _ in settled if r["list"] == "CHOICE"}
    seen = [s for s in settled if s[0]["list"] == "SEEN"]
    return {"games": len(games), "winners": sum(g[0] for g in games), "absent": absent,
            "total_error": round(sum(g[1] for g in games) / len(games), 1) if games else None,
            "margin_error": round(sum(g[2] for g in games) / len(games), 1) if games else None,
            "forecasts": {kind: {"figures": sum(s[0] == kind for s in said), "closer": sum(s[0] == kind and s[2] < s[3] for s in said),
                                 "farther": sum(s[0] == kind and s[2] > s[3] for s in said),
                                 "stats": {stat: found for stat in STATS if (found := _errors([s for s in said if s[:2] == (kind, stat)]))}}
                          for kind in ("player", "team")},
            "market": {"all": _bets(seen), "coach": _bets([s for s in settled if s[0]["list"] == "CHOICE"]),
                       "left": _bets([s for s in seen if tuple(s[0][k] for k in coach.KEY) not in picked]),
                       "groups": {group: found for group in GROUPS if (found := _bets([s for s in seen if s[0]["group"] == group]))}}}


def report(folder, players, team_rows, now):
    facts, boxes = latest("players", players), latest("teams", team_rows)
    starts = {game: row["tipoff"] for (game, _), row in boxes.items() if row["stage"] == "REGULAR"}
    chosen, bets = defaultdict(dict), defaultdict(list)
    for key, row in forecasts(ledger.load(folder), starts).items():
        chosen[_day(starts[key[0]])][key] = row
    for line in coach.settle(coach.load(folder), players, team_rows):
        if line[0]["game_id"] in starts:
            bets[_day(starts[line[0]["game_id"]])].append(line)
    nights, everything = [], ([], 0, [], [])
    for day in sorted(set(chosen) | set(bets)):
        said, absent = _said(chosen[day], facts, boxes)
        parts = said, absent, _games(chosen[day], boxes), bets[day]
        nights.append(dict(_night(*parts), day=day))
        everything = tuple(a + b for a, b in zip(everything, parts))
    return {"version": VERSION, "generated_at": now.isoformat(), "nights": nights, "all": _night(*everything) if nights else None}
