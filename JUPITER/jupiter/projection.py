"""The single JUPITER projection engine: expected means, no probability yet.

Player: expected minutes x per-minute rate x opponent factor.
Team: season mean shrunk toward the league x what the opponent concedes.
Constants were chosen on 2025-26 and checked on 2026-27 (see README).
"""
from __future__ import annotations

from collections import defaultdict

from .facts import known_facts, parse_time, played, season_of
from .stats import team_games

MODEL_VERSION = "jupiter-2.0-baseline"
TARGETS = ("points", "rebounds", "assists", "three_pointers_made", "steals", "blocks", "turnovers")
MIN_GAMES = 10
MINUTES_HALF_LIFE, RATE_HALF_LIFE = 4, 20          # in games
RATE_PRIOR_MINUTES, OPPONENT_PRIOR_MINUTES = 100, 3000
LAST_SEASON_MINUTES = 300                          # enough to use last season as the prior
TEAM_PRIOR_GAMES = 10


class Projector:
    """Everything known at `cutoff`, ready to project any player or team."""

    def __init__(self, facts, cutoff, *, replay=False):
        self.cutoff = parse_time(cutoff)
        self.season = season_of(self.cutoff)
        known = known_facts(facts, self.cutoff, replay=replay)
        self.reconstructed = sum(f["basis"] == "RECONSTRUCTED" for f in known)
        self.players, self.previous = defaultdict(list), defaultdict(list)
        self.league, self.conceded = [], defaultdict(list)
        for fact in played(known):
            if fact["stage"] != "REGULAR":  # measured on the regular season only
                continue
            if fact["season"] == self.season:
                self.players[fact["player_id"]].append(fact)
                self.league.append(fact)
                self.conceded[fact["opponent"]].append(fact)
            elif fact["season"] == self.season - 1:
                self.previous[fact["player_id"]].append(fact)
        self.boxes = sorted(team_games(self.league).values(), key=lambda box: box["tipoff"])
        self._league_rate = {name: self._rate(self.league, name) for name in TARGETS}

    @staticmethod
    def _sums(rows, name):
        """(statistic, minutes) over the rows that report it."""
        pairs = [(r["stats"][name], r["seconds"] / 60) for r in rows if r["stats"][name] is not None]
        return sum(p[0] for p in pairs), sum(p[1] for p in pairs)

    @classmethod
    def _rate(cls, rows, name):
        total, minutes = cls._sums(rows, name)
        return total / minutes if minutes else None

    def _opponent_factor(self, opponent, name):
        league = self._league_rate[name]
        if not league:
            return 1.0
        total, minutes = self._sums(self.conceded[opponent], name)
        return (total + OPPONENT_PRIOR_MINUTES * league) / (minutes + OPPONENT_PRIOR_MINUTES) / league

    def player(self, player_id, opponent):
        rows = self.players.get(str(player_id), [])[::-1]  # newest first
        base = {"model_version": MODEL_VERSION, "player_id": str(player_id), "opponent": opponent,
                "cutoff": self.cutoff.isoformat(), "season": self.season, "games": len(rows)}
        if len(rows) < MIN_GAMES:
            return dict(base, available=False, reason=f"fewer than {MIN_GAMES} games this season")
        weights = [0.5 ** (i / MINUTES_HALF_LIFE) for i in range(len(rows))]
        minutes = sum(w * r["seconds"] / 60 for w, r in zip(weights, rows)) / sum(weights)
        last = self.previous.get(str(player_id), [])
        use_last = sum(r["seconds"] for r in last) / 60 > LAST_SEASON_MINUTES
        means = {}
        for name in TARGETS:
            prior = self._rate(last, name) if use_last else None
            prior = self._league_rate[name] if prior is None else prior
            top, bottom = RATE_PRIOR_MINUTES * prior, RATE_PRIOR_MINUTES
            for i, row in enumerate(rows):
                if row["stats"][name] is not None:
                    weight = 0.5 ** (i / RATE_HALF_LIFE)
                    top += weight * row["stats"][name]
                    bottom += weight * row["seconds"] / 60
            means[name] = minutes * top / bottom * self._opponent_factor(opponent, name)
        return dict(base, available=True, minutes=minutes, means=means)

    def team(self, team, opponent):
        own = [b["totals"] for b in self.boxes if b["team"] == team]
        allowed = [b["totals"] for b in self.boxes if b["opponent"] == opponent]
        base = {"model_version": MODEL_VERSION, "team": team, "opponent": opponent,
                "cutoff": self.cutoff.isoformat(), "season": self.season, "games": len(own)}
        if min(len(own), len(allowed)) < MIN_GAMES:
            return dict(base, available=False, reason=f"fewer than {MIN_GAMES} games this season")
        means = {}
        for name in TARGETS:
            values = [b["totals"][name] for b in self.boxes if b["totals"][name] is not None]
            league = sum(values) / len(values) if values else None

            def shrunk(boxes):
                known = [box[name] for box in boxes if box[name] is not None]
                return (sum(known) + TEAM_PRIOR_GAMES * league) / (len(known) + TEAM_PRIOR_GAMES)

            means[name] = shrunk(own) * shrunk(allowed) / league if league else None
        return dict(base, available=True, means=means)
