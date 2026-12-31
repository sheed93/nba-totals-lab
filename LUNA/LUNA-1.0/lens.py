"""LUNA 1.0: what the announced absences change in the total of a game.

Two opposite effects, measured on 2024-25 and 2025-26 (see README):
- attack: a scorer who is out takes points away from the total;
- protection: a shot blocker who is out gives points back.
An absence counts only for what recent games do not show yet: a player out for the
whole season changes nothing, a returning one counts with the opposite sign.
"""
from __future__ import annotations

from collections import defaultdict

VERSION = "luna-1.0"
# Points on the total, per usual point and per usual block missing tonight. Fitted by engine/venus_study.py.
ATTACK, PROTECTION = -0.122, 2.148
# Standard errors and correlation of the two, for the margin shown beside the effect.
ERRORS, CORRELATION = (0.018, 0.365), -0.66
MEASURED_ON = 2493          # games replayed to check the gain
SHOWN = 6


class Lens:
    """`rotation`: jupiter.absences.Rotation built from the games known before tonight."""

    def __init__(self, rotation):
        self.rotation = rotation

    def gaps(self, team, chances):
        """[(player, gap, usual minutes, usual statistics)]: gap = share of the season's games played - chance to play tonight."""
        rotation, games = self.rotation, self.rotation.team_games[team]
        recent = rotation.teammates(team)
        people = {p for game in games for p in rotation.present[game, team] if rotation.history[p][-1]["team"] == team}
        out = []
        for player in sorted(people):
            share = sum(player in rotation.present[game, team] for game in games) / len(games)
            chance = chances[player] if chances.get(player) is not None else rotation.expected(player, team, chances) if player in recent else 0.0
            out.append((player, share - chance, *rotation.usual(player)))
        return out

    def team(self, team, chances):
        """`chances`: {player_id: chance to play} for the announced players only."""
        rotation = self.rotation
        view = {"points": 0.0, "blocks": 0.0, "minutes": 0.0, "people": []}
        for player, gap, minutes, usual in self.gaps(team, chances):
            points, blocks = usual["points"] * gap, usual["blocks"] * gap
            view["points"] += points
            view["blocks"] += blocks
            view["minutes"] += minutes * gap
            view["people"].append({"name": rotation.history[player][-1].get("player_name", player), "points": round(points, 1), "blocks": round(blocks, 2),
                                   "effect": round(ATTACK * points + PROTECTION * blocks, 1)})
        view["people"] = sorted((p for p in view["people"] if abs(p["effect"]) >= 0.2), key=lambda p: (-abs(p["effect"]), p["name"]))[:SHOWN]
        return view

    def game(self, home, away, chances):
        teams = {code: self.team(code, chances) for code in (home, away)}
        points, blocks = (sum(view[k] for view in teams.values()) for k in ("points", "blocks"))
        return dict(measure(points, blocks), version=VERSION, teams=teams)


def measure(points, blocks):
    attack, protection = ATTACK * points, PROTECTION * blocks
    a, b = ERRORS[0] * points, ERRORS[1] * blocks
    return {"points": round(points, 2), "blocks": round(blocks, 3), "attack": round(attack, 2), "protection": round(protection, 2),
            "effect": round(attack + protection, 2), "margin": round(1.96 * max(0.0, a * a + b * b + 2 * CORRELATION * a * b) ** 0.5, 2)}
