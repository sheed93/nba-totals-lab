"""Team engine 4.0, beside the frozen 2.0: opponents really faced, home court, form, rest and absences.

A rating model gives each team an attack and a defence from every game of the
season, recent games counting more and last season serving as a starting point.
Points are pace x efficiency. A second step adds back-to-backs and the absences
announced on both sides. Constants: see README.
"""
from __future__ import annotations

from collections import defaultdict

from .facts import parse_time
from .projection import TARGETS
from .stats import possessions

MODEL_VERSION = "jupiter-4.0-teams"
HALF_LIFE = {"points": 60}      # days; 80 for the other statistics
PRIOR_GAMES, HOME_PRIOR = 10, 4 # weight of the starting point; the home edge moves four times less
CARRIED = 0.5                   # share of last season's rating kept as the starting point
MIN_BOXES = 120                 # team lines needed before any rating
FEATURES = ("rating", "back_to_back", "rival_back_to_back", "own_lost", "own_minutes", "rival_points", "rival_minutes")
# Constant, then one weight per feature. Fitted on 2024-25 and 2025-26 with this very code (see README).
WEIGHTS = {
    "points": (-16.21581, 1.14374, -1.22644, 1.00664, -0.17536, 0.06099, -0.01592, 0.02124),
    "rebounds": (-1.89732, 1.04385, -0.58801, 0.36485, -0.26673, 0.04725, 0.02563, -0.00531),
    "assists": (-2.64906, 1.11087, -0.65635, 0.36513, -0.11241, 0.00731, -0.00173, 0.00425),
    "three_pointers_made": (-0.58173, 1.04699, -0.11839, 0.16793, -0.50408, 0.02864, -0.00528, 0.00462),
    "steals": (0.43449, 0.93709, -0.23296, 0.20876, -0.37944, 0.01244, 0.02011, -0.0087),
    "blocks": (0.47356, 0.90022, -0.27897, -0.04243, -0.37519, 0.00684, 0.01251, -0.00153),
    "turnovers": (-0.50389, 1.01568, 0.06761, -0.18974, -0.07473, 0.00685, 0.02311, -0.01298),
}


def _solve(matrix, right):
    """Gauss elimination for a symmetric positive definite system."""
    size, rows = len(right), [row[:] + [value] for row, value in zip(matrix, right)]
    for i in range(size):
        pivot = rows[i]
        for j in range(i + 1, size):
            factor = rows[j][i] / pivot[i]
            if factor:
                row = rows[j]
                for k in range(i, size + 1):
                    row[k] -= factor * pivot[k]
    out = [0.0] * size
    for i in reversed(range(size)):
        out[i] = (rows[i][size] - sum(rows[i][k] * out[k] for k in range(i + 1, size))) / rows[i][i]
    return out


def ratings(lines, cutoff, half_life, start=None):
    """lines: [(tipoff, team, opponent, is_home, value)] -> {"mean", "home", "attack", "defence"} seen at `cutoff`."""
    codes = sorted({line[1] for line in lines} | {line[2] for line in lines})
    place, count = {code: i for i, code in enumerate(codes)}, len(codes)
    weights = [0.5 ** ((cutoff - line[0]).total_seconds() / 86400 / half_life) for line in lines]
    level = sum(w * line[4] for w, line in zip(weights, lines)) / sum(weights)
    size = 2 * count + 1
    matrix = [[0.0] * size for _ in range(size)]
    right = [0.0] * size
    for i in range(size):
        strength = PRIOR_GAMES * (HOME_PRIOR if i == size - 1 else 1)
        matrix[i][i] = strength
        if start:
            target = start["home"] if i == size - 1 else CARRIED * (
                start["attack"].get(codes[i], 0) if i < count else start["defence"].get(codes[i - count], 0))
            right[i] = strength * target
    for weight, (_, team, rival, home, value) in zip(weights, lines):
        cells = ((place[team], 1.0), (count + place[rival], 1.0), (size - 1, 0.5 if home else -0.5))
        for a, x in cells:
            right[a] += weight * x * (value - level)
            for b, y in cells:
                matrix[a][b] += weight * x * y
    found = _solve(matrix, right)
    return {"mean": level, "home": found[-1], "attack": dict(zip(codes, found)), "defence": dict(zip(codes, found[count:]))}


def _expected(rating, team, rival, home):
    return rating["mean"] + rating["attack"].get(team, 0) + rating["defence"].get(rival, 0) + (0.5 if home else -0.5) * rating["home"]


def series(boxes):
    """{name: lines} for every statistic, the pace and the points per 100 possessions."""
    pairs, out = {(b["game_id"], b["team"]): b for b in boxes}, defaultdict(list)
    for box in boxes:
        rival = pairs.get((box["game_id"], box["opponent"]))
        if not rival:
            continue
        head = parse_time(box["tipoff"]), box["team"], box["opponent"], bool(box["is_home"])
        own, other = possessions(box["totals"]), possessions(rival["totals"])
        if own and other:
            pace = (own + other) / 2
            out["pace"].append((*head, pace))
            out["efficiency"].append((*head, 100 * box["totals"]["points"] / pace))
        for name in TARGETS[1:]:
            if box["totals"][name] is not None:
                out[name].append((*head, float(box["totals"][name])))
    return out


def _all_ratings(boxes, cutoff, starts=None):
    lines = series(boxes)
    return {name: ratings(rows, cutoff, HALF_LIFE["points"] if name in ("pace", "efficiency") else 80, (starts or {}).get(name))
            for name, rows in lines.items() if len(rows) >= MIN_BOXES}


class TeamEngine:
    """`boxes`, `previous`: this season's and last season's team lines known at `cutoff`. `rotation`: absences.Rotation."""

    _last = {}  # last season's ratings do not change from one day to the next

    def __init__(self, boxes, previous, rotation, cutoff):
        self.cutoff, self.rotation = parse_time(cutoff), rotation
        starts = None
        if len(previous) >= MIN_BOXES:
            key = len(previous), max(b["tipoff"] for b in previous)
            if key not in self._last:
                self._last[key] = _all_ratings(previous, max(parse_time(b["tipoff"]) for b in previous))
            starts = self._last[key]
        self.ratings = _all_ratings(boxes, self.cutoff, starts)
        self.last_day, self.games = {}, defaultdict(int)
        for box in boxes:
            day = parse_time(box["tipoff"])
            self.last_day[box["team"]] = max(day, self.last_day.get(box["team"], day))
            self.games[box["team"]] += 1

    def lost(self, team, announced):
        """(minutes, {statistic}) usually on court for the team this season and not expected tonight."""
        rotation, games = self.rotation, self.rotation.team_games[team]
        if not games:
            return 0.0, defaultdict(float)
        minutes, stats, recent = 0.0, defaultdict(float), rotation.teammates(team)
        people = {p for game in games for p in rotation.present[game, team] if rotation.history[p][-1]["team"] == team}
        for player in sorted(people):
            share = sum(player in rotation.present[game, team] for game in games) / len(games)
            chance = announced[player] if announced.get(player) is not None else (
                rotation.expected(player, team, announced) if player in recent else 0.0)
            usual, amounts = rotation.usual(player)
            minutes += usual * (share - chance)
            for name, value in amounts.items():
                stats[name] += value * (share - chance)
        return minutes, stats

    def features(self, team, rival, home, tipoff, announced):
        """{statistic: values in the order of FEATURES}, or None when the season is too young."""
        if not {"pace", "efficiency", *TARGETS[1:]} <= self.ratings.keys():
            return None
        start = parse_time(tipoff)

        def tired(code):
            last = self.last_day.get(code)
            return float(last is not None and (start - last).total_seconds() < 36 * 3600)

        own_minutes, own = self.lost(team, announced)
        rival_minutes, other = self.lost(rival, announced)
        out = {}
        for name in TARGETS:
            rating = _expected(self.ratings["pace"], team, rival, home) * _expected(self.ratings["efficiency"], team, rival, home) / 100 \
                if name == "points" else _expected(self.ratings[name], team, rival, home)
            out[name] = (rating, tired(team), tired(rival), own[name], own_minutes, other["points"], rival_minutes)
        return out

    def team(self, team, rival, home, tipoff, announced):
        values = self.features(team, rival, home, tipoff, announced)
        if not values:
            return {"model_version": MODEL_VERSION, "available": False, "reason": "season too young"}
        means = {name: max(0.0, WEIGHTS[name][0] + sum(w * v for w, v in zip(WEIGHTS[name][1:], row))) for name, row in values.items()}
        return {"model_version": MODEL_VERSION, "available": True, "games": self.games[team], "means": means}
