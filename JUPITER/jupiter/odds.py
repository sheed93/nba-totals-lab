"""Chance that a statistic exceeds a line, from the forecast mean.

Players: negative binomial, wider than Poisson. Teams: normal, except steals and
blocks. Every constant was fitted on 2024-25 and 2025-26 and checked on 2026-27.
A player's chance assumes that he plays.
"""
from __future__ import annotations

import math
from statistics import NormalDist

from . import absences, projection, teams

VERSION = "jupiter-odds-1.1"
SUM = "points_rebounds_assists"
STATS = projection.TARGETS + (SUM,)
# variance = mean + spread x mean^2
PLAYER = {
    projection.MODEL_VERSION: {"points": 0.1596, "rebounds": 0.0592, "assists": 0.0691, "three_pointers_made": 0.0989,
                               "steals": 0.0578, "blocks": 0.1128, "turnovers": 0.0074, SUM: 0.1034},
    absences.MODEL_VERSION: {"points": 0.1538, "rebounds": 0.0583, "assists": 0.0653, "three_pointers_made": 0.0992,
                             "steals": 0.0621, "blocks": 0.1200, "turnovers": 0.0056, SUM: 0.0980}}
TEAM_NORMAL = {"points": (0.02, 11.93), "rebounds": (-0.05, 6.49), "assists": (0.28, 4.84),
               "three_pointers_made": (0.07, 3.73), "turnovers": (-0.36, 3.74)}  # mean correction, deviation
TEAM_COUNT = {"steals": 0.0101, "blocks": 0.0285}
# Same for the 4.0 team engine, measured on the same two seasons.
TEAM_NORMAL_4 = {"points": (0.0, 11.70), "rebounds": (0.0, 6.40), "assists": (0.0, 4.77),
                 "three_pointers_made": (0.0, 3.66), "turnovers": (0.0, 3.72)}
TEAM_COUNT_4 = {"steals": 0.0082, "blocks": 0.0256}
MIN_MEAN = 0.05
# Whole game, from the two team means: margin = HOME_EDGE + MARGIN_SLOPE x (home - away).
HOME_EDGE, MARGIN_SLOPE, MARGIN_DEVIATION, TOTAL_DEVIATION = 1.58, 1.114, 14.53, 18.84
GAME_4 = (-0.32, 1.056, 14.21, 18.58)  # 4.0 already counts the home court in each team's points


def over_count(mean, spread, line):
    """P(X > line) for a negative binomial of this mean."""
    mean, size = max(mean, MIN_MEAN), 1 / spread
    chance = total = math.exp(size * math.log(size / (size + mean)))
    for k in range(int(line)):
        chance *= (k + size) / (k + 1) * mean / (size + mean)
        total += chance
    return min(1.0, max(0.0, 1 - total))


def over(kind, stat, mean, line, model):
    """Chance of finishing above a half-point line, or None when it cannot be computed."""
    if line < 0 or line % 1 != 0.5:
        return None  # A whole line can end in a tie.
    if kind == "player":
        return over_count(mean, PLAYER[model][stat], line)
    normal, count = (TEAM_NORMAL_4, TEAM_COUNT_4) if model == teams.MODEL_VERSION else (TEAM_NORMAL, TEAM_COUNT)
    if stat in count:
        return over_count(mean, count[stat], line)
    if stat not in normal:
        return None
    shift, deviation = normal[stat]
    return 1 - NormalDist(mean + shift, deviation).cdf(line)


def _game(model):
    return GAME_4 if model == teams.MODEL_VERSION else (HOME_EDGE, MARGIN_SLOPE, MARGIN_DEVIATION, TOTAL_DEVIATION)


def margin(home, away, model=projection.MODEL_VERSION):
    return _game(model)[0] + _game(model)[1] * (home - away)


def home_wins(home, away, model=projection.MODEL_VERSION):
    """Chance that the home team wins."""
    return margin_over(home, away, 0, model)


def margin_over(home, away, line, model):
    """Chance that the home team wins by more than `line` (negative: loses by less)."""
    return 1 - NormalDist(margin(home, away, model), _game(model)[2]).cdf(line)


def total_over(total, line, model):
    return 1 - NormalDist(total, _game(model)[3]).cdf(line)


def constants(base, candidate):
    """Everything the site needs to compute the same chances for any line."""
    return {"version": VERSION, "player": {"base": PLAYER[base], "candidate": PLAYER[candidate]},
            "team_normal": TEAM_NORMAL, "team_count": TEAM_COUNT, "min_mean": MIN_MEAN,
            "team_normal_4": TEAM_NORMAL_4, "team_count_4": TEAM_COUNT_4, "game_4": GAME_4,
            "margin": [HOME_EDGE, MARGIN_SLOPE, MARGIN_DEVIATION], "total_deviation": TOTAL_DEVIATION}


def value(row, stat, prefix=""):
    """Mean of a ledger row for a statistic, the sum included."""
    parts = ("points", "rebounds", "assists") if stat == SUM else (stat,)
    texts = [row[prefix + name] for name in parts]
    return None if "" in texts else sum(map(float, texts))


BINS = (0, 0.2, 0.35, 0.45, 0.55, 0.65, 0.8, 1)


def reliability(pairs):
    """pairs: (announced chance, happened) -> [announced, observed, cases] per band."""
    table = []
    for low, high in zip(BINS, BINS[1:]):
        band = [(p, y) for p, y in pairs if low <= p < high or p == high == 1]
        if band:
            table.append([round(sum(p for p, _ in band) / len(band), 3), round(sum(y for _, y in band) / len(band), 3), len(band)])
    return table


def brier(pairs):
    return round(sum((p - y) ** 2 for p, y in pairs) / len(pairs), 4) if pairs else None
