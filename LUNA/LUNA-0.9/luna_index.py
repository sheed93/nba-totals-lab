#!/usr/bin/env python3
"""LUNA index: how much usual scoring is announced absent, and what that has meant for totals.

Display only; the model never reads it. A "recent regular" played in one of the
team's last 5 games and averages at least 20 minutes over the last 10 played.
"""
from __future__ import annotations

import math

import quant_pipeline as Q
from model_trust import eastern_day

LEVELS = ((1, "Aucune"), (20, "Faible"), (45, "Modérée"), (10_000, "Forte"))


def regulars(past):
    """{player_id: (avg minutes, avg points, name)} from a team's earlier games, oldest first."""
    found = {}
    for player_id in {player for game in past[-5:] for player in game}:
        played = [game[player_id] for game in past if player_id in game][-10:]
        minutes = sum(row[0] for row in played) / len(played)
        if minutes >= 20:
            found[player_id] = (minutes, sum(row[1] for row in played) / len(played), played[-1][2])
    return found


def effect_study(archive, minutes):
    """Slope of (actual total - projection) against absent regular points, past games.

    Who sat out is read from the box score, so this assumes absences were known.
    """
    games = archive["games"]
    events = sorted((game["event"] for game in games.values()), key=lambda e: e["date"])
    original, Q.fetch_game = Q.fetch_game, lambda ev: (ev, games.get(str(ev["id"]), {}).get("stats", {}))
    history, caches, rows = {}, {}, []
    try:
        for event in events:
            game_id = str(event["id"])
            teams = [Q.canonical_code(event["homeCode"]), Q.canonical_code(event["awayCode"])]
            played = minutes.get(game_id)
            if not played:
                continue
            day = eastern_day(event["date"])
            if all(len(history.get(team, [])) >= 5 for team in teams):
                if day not in caches:
                    prior = [e for e in events if eastern_day(e["date"]) < day]
                    caches[day] = (Q.build_team_cache(prior, None), prior)
                cache, prior = caches[day]
                model = Q.project_form(event, cache["teams"], prior, cache.get("league_avg_total"))
                if model.get("available"):
                    absent = sum(row[1] for team in teams for player, row in regulars(history[team]).items()
                                 if player not in played.get(team, {}))
                    rows.append((absent, event["homeScore"] + event["awayScore"] - model["projected_total"]))
            for team in teams:
                history.setdefault(team, []).append(played.get(team, {}))
    finally:
        Q.fetch_game = original
    return fit(rows)


def fit(rows):
    count = len(rows)
    study = {"games": count, "per_point": 0.0, "margin_per_point": 0.0, "mean_points": 0.0}
    if count < 100:
        return study
    mean_x, mean_y = sum(r[0] for r in rows) / count, sum(r[1] for r in rows) / count
    spread = sum((r[0] - mean_x) ** 2 for r in rows)
    if not spread:
        return study
    slope = sum((r[0] - mean_x) * (r[1] - mean_y) for r in rows) / spread
    residual = sum((r[1] - mean_y - slope * (r[0] - mean_x)) ** 2 for r in rows)
    study.update(per_point=round(slope, 4), margin_per_point=round(1.96 * math.sqrt(residual / (count - 2) / spread), 4),
                 mean_points=round(mean_x, 1))
    return study


def team_view(code, listed, past):
    usual = regulars(past)
    view = {"code": code, "points": 0.0, "out": [], "uncertain": [], "other_listed": 0}
    for player_id, status in listed:
        if player_id not in usual:
            view["other_listed"] += 1
            continue
        minutes, points, name = usual[player_id]
        row = {"name": name, "points": round(points, 1), "minutes": round(minutes)}
        view["out" if status == "Out" else "uncertain"].append(row)
    for key in ("out", "uncertain"):
        view[key].sort(key=lambda row: -row["points"])
    view["points"] = round(sum(row["points"] for row in view["out"]), 1)
    return view


def game_index(teams, study, luna=None):
    """teams: [away view, home view]. `luna`: LUNA 1.0's part of the VENUS 2.0 projection, when it was used."""
    points = round(sum(team["points"] for team in teams), 1)
    level = next(label for limit, label in LEVELS if points < limit)
    if luna:
        return {"points": points, "level": level, "effect": round(luna["effect"], 1), "margin": round(luna["margin"], 1),
                "proven": abs(luna["effect"]) > luna["margin"], "included": True, "attack": round(luna["attack"], 1),
                "protection": round(luna["protection"], 1), "people": {code: view["people"] for code, view in luna["teams"].items()}, "teams": teams}
    delta = points - study["mean_points"]
    effect, margin = study["per_point"] * delta, study["margin_per_point"] * abs(delta)
    measured = bool(study["per_point"]) and abs(study["per_point"]) > study["margin_per_point"]
    return {"points": points, "level": level,
            "effect": round(effect, 1), "margin": round(margin, 1), "proven": measured, "teams": teams}
