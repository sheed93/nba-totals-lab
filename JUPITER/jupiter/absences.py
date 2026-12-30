"""How the absence, or return, of teammates changes a player's situation tonight.

For each teammate: his usual minutes x (share of the player's recent games he
took part in - chance that he plays tonight). A regular starter who is out gives
a positive shift; one who comes back gives a negative one. A teammate out for
months gives none: the player's recent games already reflect it.
"""
from __future__ import annotations

from collections import defaultdict

from .facts import played

HALF_LIFE, MEMORY = 4, 15       # in the player's own games
ROTATION_GAMES = 10             # a teammate was seen in the team's last games
REGULAR_MINUTES = 15            # a healthy regular plays; a healthy substitute plays as often as lately
DOUBTFUL = 0.5                  # Assumption, not measured yet: ESPN reports are archived since 30.12.2026.


def chance_to_play(report, game_day):
    """Chance that a listed player plays, or None when nothing is announced.

    `report`: {"status", "return_date"} or None. A player announced out until
    the day of the game, or earlier, is doubtful rather than out.
    """
    if not report:
        return None
    if report["status"] == "Out":
        back = report.get("return_date")
        return DOUBTFUL if back and back <= game_day else 0.0
    return DOUBTFUL if report["status"] == "Day-To-Day" else None


class Rotation:
    """Who played with whom this season. `facts`: known facts of the season, oldest first."""

    def __init__(self, facts):
        self.history, self.team_games, self.present = defaultdict(list), defaultdict(list), defaultdict(set)
        for fact in played(facts):
            game = fact["game_id"], fact["team"]
            if game not in self.present:
                self.team_games[fact["team"]].append(fact["game_id"])
            self.present[game].add(fact["player_id"])
            self.history[fact["player_id"]].append(fact)
        self._usual = {}

    @staticmethod
    def _weights(count):
        weights = [0.5 ** (i / HALF_LIFE) for i in range(count)]
        return [w / sum(weights) for w in weights]

    def usual(self, player):
        """(minutes, {statistic: per game}) in recent games."""
        if player not in self._usual:
            rows = self.history[player][-MEMORY:][::-1]
            pairs = list(zip(self._weights(len(rows)), rows))
            stats = {name: sum(w * (r["stats"][name] or 0) for w, r in pairs) for name in rows[0]["stats"]}
            self._usual[player] = sum(w * r["seconds"] / 60 for w, r in pairs), stats
        return self._usual[player]

    def teammates(self, team):
        """Players seen in the team's last games and not with another team since."""
        recent = self.team_games[team][-ROTATION_GAMES:]
        return {p for game in recent for p in self.present[game, team] if self.history[p][-1]["team"] == team}

    def expected(self, player, team, announced):
        """Chance that a teammate plays tonight. `announced`: {player: chance} from the injury report."""
        if announced.get(player) is not None:
            return announced[player]
        if self.usual(player)[0] >= REGULAR_MINUTES:
            return 1.0
        recent = self.team_games[team][-ROTATION_GAMES:]
        return sum(player in self.present[game, team] for game in recent) / len(recent)

    def missed(self, player, team):
        """Team games since the player's last one with it."""
        count = 0
        for game in reversed(self.team_games[team]):
            if player in self.present[game, team]:
                break
            count += 1
        return count

    def shift(self, player, team, announced):
        """(minutes, {statistic: amount}) left free, or taken back, by the teammates."""
        rows = self.history[player][-MEMORY:][::-1]
        pairs = [(w, r["game_id"]) for w, r in zip(self._weights(len(rows)), rows) if r["team"] == team]
        weight, minutes, stats = sum(w for w, _ in pairs), 0.0, defaultdict(float)
        if not weight:  # First game with a new team: nothing to compare with.
            return 0.0, stats
        for mate in sorted(self.teammates(team) - {player}):
            together = sum(w for w, game in pairs if mate in self.present[game, team]) / weight
            change = together - self.expected(mate, team, announced)
            usual, amounts = self.usual(mate)
            minutes += usual * change
            for name, value in amounts.items():
                stats[name] += value * change
        return minutes, stats


MODEL_VERSION = "jupiter-3.0-absences"
# Fitted on 2024-25 and 2025-26, checked on 2026-27 (see README). Minutes are in
# minutes, x is the 2.0 forecast / 30, shift is the minutes left free.
MINUTES = {"constant": 1.4006, "forecast": 0.9664, "average": -0.0191,
           "shift": 0.1285, "shift_x": -0.0311, "shift_x2": -0.0652,
           "back": -1.9026, "long_back": 3.5376, "back_x": 1.0534, "long_back_x": -7.0103}
LONG_ABSENCE = 5                # team games missed before a return
MAX_MINUTES = 44
# Extra production per unit left free. Only statistics tied to ball use.
RATE = {"points": 0.00281, "assists": 0.01115, "three_pointers_made": 0.0102, "turnovers": 0.02073}


def adjust(base, average, shift, freed, missed):
    """Turn a 2.0 player forecast into a 3.0 one. Teams are left alone: no gain was shown for them."""
    x, back, long_back = base["minutes"] / 30, missed >= 1, missed >= LONG_ABSENCE
    c = MINUTES
    minutes = (c["constant"] + c["forecast"] * base["minutes"] + c["average"] * average
               + shift * (c["shift"] + c["shift_x"] * x + c["shift_x2"] * x * x)
               + back * (c["back"] + c["back_x"] * x) + long_back * (c["long_back"] + c["long_back_x"] * x))
    minutes = min(MAX_MINUTES, max(0.0, minutes))
    means = {name: value / base["minutes"] * minutes * min(1.4, max(0.7, 1 + RATE.get(name, 0) * freed[name]))
             for name, value in base["means"].items()}
    return dict(base, model_version=MODEL_VERSION, minutes=minutes, means=means)
