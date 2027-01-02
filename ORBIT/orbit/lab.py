"""THE LABORATORY: what one project can teach another, tested the same way on the past and live.

An idea is one function: it reads a game as it was known before tip-off and returns, line by line,
the error with the idea minus the error without. The same function runs on the replayed seasons
(study.py) and on the forecasts really written before the games (live).

An idea never changes a model. When it is proven, ORBIT asks the owner.
  past:  SOLID    better for sure in every replayed season
         HINT     better in every season, for sure in one at least
         NOTHING  anything else
  live:  PROVEN or NOT_PROVEN, read only at 200, 400 and 800 games, at 99.5 %
Rules fixed on 02.01.2027, before the first live verdict.
"""
from __future__ import annotations

from collections import namedtuple

from . import stats

IN_USE = {"luna_total"}         # already inside a production forecast: watched, not proposed
CHECKPOINTS, LEVEL = (200, 400, 800), 0.995
Idea = namedtuple("Idea", "id source target title question unit measure")


# ---------- a game: {"real": (home, away), "venus": {...}, "jupiter": (home, away) or None, "players": [...]} ----------

def split(total, lead):
    return (total + lead) / 2, (total - lead) / 2


def venus_lead(game):
    return -0.17 + 1.098 * game["venus"]["margin"]


def jupiter_lead(game):
    return -0.32 + 1.056 * (game["jupiter"][0] - game["jupiter"][1])


def venus_points(game):
    return split(game["venus"]["total"], venus_lead(game))


def _teams(game, new, old):
    return [abs(a - r) - abs(b - r) for a, b, r in zip(new, old, game["real"])]


def _total(game, new, old):
    real = sum(game["real"])
    return [abs(new - real) - abs(old - real)]


def team_bridge(game):
    """JUPITER's team points, three quarters of the way to VENUS."""
    if game["jupiter"]:
        return _teams(game, [0.25 * j + 0.75 * v for j, v in zip(game["jupiter"], venus_points(game))], game["jupiter"])


def player_bridge(game):
    """Points of JUPITER's players, scaled by what VENUS expects from their team."""
    if not game["jupiter"]:
        return None
    scale = dict(zip((game["home"], game["away"]), (v / j for v, j in zip(venus_points(game), game["jupiter"]))))
    return [abs(p["points"] * scale[p["team"]] - p["real_points"]) - abs(p["points"] - p["real_points"]) for p in game["players"]]


def margin_bridge(game):
    """VENUS's team points with half of JUPITER's margin."""
    if game["jupiter"]:
        return _teams(game, split(game["venus"]["total"], (venus_lead(game) + jupiter_lead(game)) / 2), venus_points(game))


def luna_total(game):
    """VENUS's total with LUNA, against the same without."""
    v = game["venus"]
    return None if v["luna"] is None else _total(game, v["total"], v["total"] - 0.75 * v["luna"])


def pace_players(game):
    """Players' points scaled by VENUS's pace."""
    return [abs(p["points"] * game["venus"]["pace"] / 100 - p["real_points"]) - abs(p["points"] - p["real_points"]) for p in game["players"]] if game["venus"]["pace"] else None


def blocks_average(game):
    """Blocks: half JUPITER's engine, half the season average."""
    return [abs((p["blocks"] + p["average_blocks"]) / 2 - p["real_blocks"]) - abs(p["blocks"] - p["real_blocks"]) for p in game["players"]]


def uneven_games(game):
    """VENUS adds two points when one team is a big favourite."""
    total = game["venus"]["total"]
    return _total(game, total + 2, total) if abs(game["venus"]["margin"]) >= 9 else None


IDEAS = (
    Idea("team_bridge", "VENUS", "JUPITER", "Le Pont des équipes", "Les points d'équipe de Jupiter, rapprochés de Vénus aux trois quarts.", "points par équipe", team_bridge),
    Idea("player_bridge", "VENUS", "JUPITER", "Le Pont des joueurs", "Les points des joueurs de Jupiter, mis à l'échelle de ce que Vénus attend de leur équipe.", "points par joueur", player_bridge),
    Idea("margin_bridge", "JUPITER", "VENUS", "L'écart de Jupiter", "Les points d'équipe de Vénus, avec la moitié de l'écart prévu par Jupiter.", "points par équipe", margin_bridge),
    Idea("luna_total", "LUNA", "VENUS", "Les absences dans le total", "Le total de Vénus avec LUNA, comparé au même sans LUNA.", "points sur le total", luna_total),
    Idea("uneven_games", "VENUS", "VENUS", "Les matchs déséquilibrés", "Deux points de plus quand une équipe est largement favorite.", "points sur le total", uneven_games),
    Idea("blocks_average", "JUPITER", "JUPITER", "Les contres", "Moitié Jupiter, moitié moyenne de saison.", "contres par joueur", blocks_average),
    Idea("pace_players", "VENUS", "JUPITER", "Le rythme de Vénus", "Les points des joueurs, corrigés par le rythme attendu.", "points par joueur", pace_players),
)


def run(idea, games, level=0.95):
    blocks = {}
    for game in games:
        found = idea.measure(game)
        if found:
            blocks[game["game"]] = found
    return stats.gain(blocks, level)


def past(seasons):
    """`seasons`: {name: result of run}"""
    found = [s for s in seasons.values() if s]
    if not found or any(s["mean"] >= 0 for s in found):
        return "NOTHING"
    sure = sum(s["high"] < 0 for s in found)
    return "SOLID" if sure == len(found) and len(found) > 1 else "HINT" if sure else "NOTHING"


def verdict(idea, games):
    """Live verdict, read at the checkpoints only. `games`: in the order they were played."""
    usable = [g for g in games if idea.measure(g)]
    reached = [n for n in CHECKPOINTS if len(usable) >= n]
    if not reached:
        return {"status": "WAITING", "games": len(usable), "next": CHECKPOINTS[0]}
    checks = {n: run(idea, usable[:n], LEVEL) for n in reached}
    proven = next((n for n in reached if checks[n]["high"] < 0), None)
    return {"status": "PROVEN" if proven else "NOT_PROVEN", "games": len(usable), "at": proven or reached[-1],
            "next": next((n for n in CHECKPOINTS if n > len(usable)), None), "result": checks[proven or reached[-1]]}


def decision(before, live, used=False):
    """What to do now: one word for the page and for the owner."""
    if used:
        return "KEEP" if live["status"] == "PROVEN" or before != "NOTHING" or live["status"] == "WAITING" else "REVIEW"
    if live["status"] == "PROVEN":
        return "DECIDE" if before != "NOTHING" else "CHECK"  # proven live but not in the past: look twice
    if live["status"] == "NOT_PROVEN" and not live["next"]:
        return "DROP"
    return {"SOLID": "TEST", "HINT": "TEST", "NOTHING": "DROP"}[before]
