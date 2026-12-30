"""Descriptive player and team statistics computed from facts. No forecast here."""
from __future__ import annotations

from collections import defaultdict

from .facts import STATS, played


def _ratio(top, bottom):
    return top / bottom if top is not None and bottom else None


def totals(rows):
    """Sum each statistic; None when any row lacks it, so a partial sum never passes as complete."""
    out = {}
    for name in STATS:
        values = [row["stats"][name] for row in rows]
        out[name] = sum(values) if values and None not in values else None
    return out


def possessions(box):
    parts = [box[k] for k in ("field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "turnovers")]
    if None in parts:
        return None
    shots, free_throws, rebounds, turnovers = parts
    return shots + 0.44 * free_throws - rebounds + turnovers


def team_games(facts):
    """{(game_id, team): box} with totals, minutes and opponent, from players who played."""
    groups = defaultdict(list)
    for fact in played(facts):
        groups[fact["game_id"], fact["team"]].append(fact)
    return {key: {"game_id": key[0], "team": key[1], "opponent": rows[0]["opponent"], "tipoff": rows[0]["tipoff"],
                  "season": rows[0]["season"], "is_home": rows[0]["is_home"], "players": len(rows),
                  "minutes": sum(r["seconds"] for r in rows) / 60, "totals": totals(rows)}
            for key, rows in groups.items()}


def window(rows):
    """Averages, per-36 rates and shooting for a set of one player's games."""
    minutes, total = sum(r["seconds"] for r in rows) / 60, totals(rows)
    attempts, free_throws = total["field_goals_attempted"], total["free_throws_attempted"]
    made, threes = total["field_goals_made"], total["three_pointers_made"]
    return {"games": len(rows), "minutes_per_game": _ratio(minutes, len(rows)),
            "per_game": {k: _ratio(v, len(rows)) for k, v in total.items()},
            "per_36": {k: _ratio(None if v is None else 36 * v, minutes) for k, v in total.items()},
            "effective_field_goal": _ratio(None if None in (made, threes) else made + threes / 2, attempts),
            "true_shooting": _ratio(total["points"],
                                    None if None in (attempts, free_throws) else 2 * (attempts + 0.44 * free_throws))}


def player_profile(facts, player_id, season, windows=(5, 10, 20)):
    """One season of one player. Other seasons are never mixed in."""
    rows = [f for f in played(facts, season=season) if f["player_id"] == str(player_id)]
    rows.sort(key=lambda f: f["tipoff"], reverse=True)
    return {"player_id": str(player_id), "season": season, "season_total": window(rows),
            "windows": {n: window(rows[:n]) for n in windows}}


def advanced(facts, player_id, season):
    """Usage, assist and rebound shares, team pace and ratings, over the games the player played."""
    boxes = team_games(facts)
    rows = [f for f in played(facts, season=season) if f["player_id"] == str(player_id)
            and (f["game_id"], f["opponent"]) in boxes]
    names = ("usage", "assist_share", "rebound_share", "team_pace", "team_offensive_rating", "team_defensive_rating")
    if not rows:
        return dict.fromkeys(names)
    own = [boxes[f["game_id"], f["team"]] for f in rows]
    other = [boxes[f["game_id"], f["opponent"]] for f in rows]

    def add(items, name):
        values = [box["totals"][name] for box in items]
        return None if None in values else sum(values)

    mine, minutes = totals(rows), sum(f["seconds"] for f in rows) / 60
    team, rival = {k: add(own, k) for k in STATS}, {k: add(other, k) for k in STATS}
    clock = sum(box["minutes"] for box in own) / 5
    share = minutes / clock

    def plays(box):
        parts = [box[k] for k in ("field_goals_attempted", "free_throws_attempted", "turnovers")]
        return None if None in parts else parts[0] + 0.44 * parts[1] + parts[2]

    team_plays, own_poss, rival_poss = plays(team), possessions(team), possessions(rival)
    baskets = None if None in (team["field_goals_made"], mine["field_goals_made"]) \
        else share * team["field_goals_made"] - mine["field_goals_made"]
    boards = None if None in (team["rebounds"], rival["rebounds"]) else share * (team["rebounds"] + rival["rebounds"])
    return {"usage": _ratio(plays(mine), None if team_plays is None else share * team_plays),
            "assist_share": _ratio(mine["assists"], baskets), "rebound_share": _ratio(mine["rebounds"], boards),
            "team_pace": None if None in (own_poss, rival_poss) else 48 * (own_poss + rival_poss) / 2 / clock,
            "team_offensive_rating": _ratio(None if team["points"] is None else 100 * team["points"], own_poss),
            "team_defensive_rating": _ratio(None if rival["points"] is None else 100 * rival["points"], rival_poss)}
