"""VENUS 2.0: the total of a game from a long memory, the opponents really faced and the absences.

  total = 0.75 x memory + 0.25 x form          form = VENUS 1.2, the last five games
  memory = level of the league + what this matchup adds or removes + LUNA

- Level: points per game in the league, halved in weight every 15 days.
- Matchup: every game of the season counts, less and less with time; each team has an
  attack and a defence measured against the opponents it really met; last season is the start.
- Three-point luck: attempts count, not the success of the night.
- LUNA: scorers and shot blockers missing tonight.

Read only: the box scores collected by JUPITER and the ESPN injury reports archived by LUNA.
When they are missing or late, the caller keeps VENUS 1.2. Weights: engine/venus_study.py.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "LUNA" / "LUNA-1.0", ROOT / "JUPITER"):
    if str(folder) not in sys.path:
        sys.path.insert(1, str(folder))

import influence  # noqa: E402
import lens  # noqa: E402
from jupiter import absences, store  # noqa: E402
from jupiter.facts import season_of  # noqa: E402
from jupiter.stats import possessions  # noqa: E402
from jupiter.teams import _solve  # noqa: E402

VERSION = "venus-2.0-memory"
FORM_SHARE = 0.25
LEVEL_DAYS = 15
PRIOR_GAMES, HOME_PRIOR, CARRIED, START_DAYS = 5, 4, 0.5, 80
MIN_LINES = 60                      # team lines before any rating: about two weeks of games
LONG, SHORT, MIDDLE = 80, 10, 40    # half-lives in days
# Weight of each matchup view, in points per point. Fitted on 2024-25 and 2025-26 only.
WEIGHTS = {"long": 0.433, "short": 0.462, "shooting": 0.337}
OT_POINTS = 20.0
LATE, WATCHED = timedelta(hours=12), timedelta(days=3)  # a game of the last days still unknown after 12 hours: the memory is too old
EASTERN = ZoneInfo("America/New_York")


def moment(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def day_of(value):
    return moment(value).astimezone(EASTERN).date()


def overtime_chance(margin):
    """About one game in 23 (2,854 games); a little more when the teams are close."""
    return 0.033 + 0.045 * math.exp(-abs(margin) / 3)


def lines_of(rows, minutes, luck=None):
    """One line per team and game, oldest first. `luck`: usual three-point accuracy."""
    out = []
    for (game, team), row in rows.items():
        rival = rows.get((game, row["opponent"]))
        if row["stage"] != "REGULAR" or not rival:
            continue
        own, other = possessions(row["totals"]), possessions(rival["totals"])
        if not own or not other:
            continue
        t, plays = row["totals"], (own + other) / 2
        extra = max(0, round((minutes.get((game, team), 240) / 5 - 48) / 5))
        twos = t["field_goals_made"] - t["three_pointers_made"]
        out.append({"game": game, "day": day_of(row["tipoff"]), "team": team, "rival": row["opponent"], "home": bool(row["is_home"]), "points": t["points"],
                    "pace": plays * 48 / (48 + 5 * extra), "scored": 100 * t["points"] / plays, "overtimes": extra,
                    "fair": None if luck is None else 100 * (3 * luck * t["three_pointers_attempted"] + 2 * twos + t["free_throws_made"]) / plays})
    return sorted(out, key=lambda line: (line["day"], line["game"], line["team"]))


def accuracy(rows):
    """Three-point accuracy of the league over a season."""
    made, tried = (sum(r["totals"][k] for r in rows.values()) for k in ("three_pointers_made", "three_pointers_attempted"))
    return made / tried


def ratings(lines, cutoff, half_life, name, start=None):
    """Attack and defence of every team against the opponents it met, recent games counting more."""
    codes = sorted({line["team"] for line in lines} | {line["rival"] for line in lines} | set((start or {}).get("attack", ())))
    place, count = {code: i for i, code in enumerate(codes)}, len(codes)
    size = 2 * count + 1
    weights = [0.5 ** ((cutoff - line["day"]).days / half_life) for line in lines]
    level = sum(w * line[name] for w, line in zip(weights, lines)) / sum(weights)
    matrix, right = [[0.0] * size for _ in range(size)], [0.0] * size
    for i in range(size):
        matrix[i][i] = float(PRIOR_GAMES * (HOME_PRIOR if i == size - 1 else 1))
        if start:
            target = start["home"] if i == size - 1 else CARRIED * (start["attack"].get(codes[i], 0) if i < count else start["defence"].get(codes[i - count], 0))
            right[i] = matrix[i][i] * target
    for weight, line in zip(weights, lines):
        cells = ((place[line["team"]], 1.0), (count + place[line["rival"]], 1.0), (size - 1, 0.5 if line["home"] else -0.5))
        for a, x in cells:
            right[a] += weight * x * (line[name] - level)
            for b, y in cells:
                matrix[a][b] += weight * x * y
    found = _solve(matrix, right)
    return {"mean": level, "home": found[-1], "attack": dict(zip(codes, found)), "defence": dict(zip(codes, found[count:]))}


def expected(rating, team, rival, home):
    return rating["mean"] + rating["attack"].get(team, 0) + rating["defence"].get(rival, 0) + (0.5 if home else -0.5) * rating["home"]


class Memory:
    """Everything known before `day`. `lines`: this season's, any date; `starts`: last season's final ratings."""

    def __init__(self, lines, starts, facts, day):
        self.day, self.lines = day, [line for line in lines if line["day"] < day]
        self.ready = len(self.lines) >= MIN_LINES
        if not self.ready:
            return
        ages = [0.5 ** ((day - line["day"]).days / LEVEL_DAYS) for line in self.lines]
        self.level = 2 * sum(w * line["points"] for w, line in zip(ages, self.lines)) / sum(ages)
        self.ratings = {(name, days): ratings(self.lines, day, days, name, starts.get(name))
                        for name, days in (("pace", LONG), ("pace", SHORT), ("pace", MIDDLE), ("fair", LONG), ("fair", SHORT), ("scored", MIDDLE))}
        self.lens = lens.Lens(absences.Rotation([f for f in facts if day_of(f["tipoff"]) < day]))

    def views(self, home, away):
        """({view: points above or below an average matchup}, expected pace, margin)."""
        out = {}
        for view, name, days in (("long", "fair", LONG), ("short", "fair", SHORT), ("shooting", "scored", MIDDLE)):
            pace, points = self.ratings["pace", days], self.ratings[name, days]
            both = [(expected(pace, *side), expected(points, *side)) for side in ((home, away, True), (away, home, False))]
            speed = (both[0][0] + both[1][0]) / 2
            out[view] = speed * (both[0][1] + both[1][1]) / 100 - 2 * pace["mean"] * points["mean"] / 100
        efficiency = [both[0][1], both[1][1]]
        return out, speed, efficiency

    def forecast(self, home, away, chances):
        """None when a team is unknown."""
        if not self.ready or not {home, away} <= self.ratings["pace", LONG]["attack"].keys():
            return None
        views, pace, efficiency = self.views(home, away)
        luna = self.lens.game(home, away, chances)
        matchup = sum(WEIGHTS[view] * value for view, value in views.items())
        margin = pace * (efficiency[0] - efficiency[1]) / 100
        return {"memory_total": self.level + matchup + luna["effect"], "level": self.level, "matchup": matchup, "views": views, "luna": luna,
                "pace": pace, "efficiency": efficiency, "margin": margin, "overtime": overtime_chance(margin)}


def blend(memory, form):
    return (1 - FORM_SHARE) * memory + FORM_SHARE * form


# ---------- season files ----------

def season(folder, year):
    """(team rows, minutes, player facts) collected by JUPITER for one season."""
    rows, facts = store.latest("teams", store.load(folder, "teams", year)), store.latest("players", store.load(folder, "players", year))
    minutes = defaultdict(float)
    for (game, _), fact in facts.items():
        if fact["status"] == "PLAYED":
            minutes[game, fact["team"]] += fact["seconds"] / 60
    known = sorted((f for f in facts.values() if f["stage"] == "REGULAR"), key=lambda f: (f["tipoff"], f["game_id"]))
    return rows, minutes, known


def starting_point(folder, year):
    """({name: final ratings of that season}, its three-point accuracy)."""
    rows = store.latest("teams", store.load(folder, "teams", year))
    luck = accuracy(rows)
    lines = lines_of(rows, {}, luck)
    end = lines[-1]["day"]
    return {name: ratings(lines, end, START_DAYS, name) for name in ("pace", "fair", "scored")}, luck


def announced(file, day):
    """{player_id: chance to play} from the last archived report of each team."""
    teams = {}
    if file.exists():
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                teams[row["team"]] = row["players"]
    return {str(p["id"]): absences.chance_to_play(p, day.isoformat()) for players in teams.values() for p in players if p.get("id")}


class Venus:
    """Production entry: one per run. Memories are kept per game day."""

    def __init__(self, data, now):
        folder, year = data / "jupiter", season_of(now)
        self.data, self.memories = data, {}
        self.starts, luck = starting_point(folder, year - 1)
        rows, minutes, self.facts = season(folder, year)
        self.lines = lines_of(rows, minutes, luck)
        self.known = {game for game, _ in rows}
        try:
            self.people = influence.load(data)
        except (OSError, KeyError, TypeError, ValueError):
            self.people = None

    def missing(self, events, now):
        """Finished games that should be known by now and are not."""
        return [str(e["id"]) for e in events if e.get("completed") and e.get("regular", True) and str(e["id"]) not in self.known
                and now - WATCHED < moment(e["date"]) < now - LATE]

    def forecast(self, home, away, date):
        day = day_of(date)
        if day not in self.memories:
            self.memories[day] = Memory(self.lines, self.starts, self.facts, day), announced(self.data / "injury_reports.jsonl", day)
        memory, chances = self.memories[day]
        found = memory.forecast(home, away, chances)
        if found and getattr(self, "people", None) is not None:  # LUNA 1.1, recorded beside: it never touches the forecast.
            try:
                found["luna_1_1"] = influence.effect([gap for team in (home, away) for gap in memory.lens.gaps(team, chances)], self.people)
            except (KeyError, TypeError, ValueError) as error:
                print("LUNA 1.1 skipped:", type(error).__name__, str(error)[:120])
        return found


class Replay:
    """The same calculation as if every past day were today. Who sat out is read from the box score."""

    def __init__(self, folder, year):
        self.starts, luck = starting_point(folder, year - 1) if store.load(folder, "teams", year - 1) else ({}, None)
        rows, minutes, self.facts = season(folder, year)
        self.lines = lines_of(rows, minutes, luck or accuracy(rows))
        self.played = defaultdict(set)
        for fact in self.facts:
            if fact["status"] == "PLAYED":
                self.played[fact["game_id"]].add(fact["player_id"])
        self.day, self.memory = None, None

    def forecast(self, game, home, away, day):
        if day != self.day:
            self.day, self.memory = day, Memory(self.lines, self.starts, self.facts, day)
        if not self.memory.ready or not self.played[game]:
            return None
        people = {p for team in (home, away) for key in self.memory.lens.rotation.team_games[team] for p in self.memory.lens.rotation.present[key, team]}
        return self.memory.forecast(home, away, {p: float(p in self.played[game]) for p in people})
