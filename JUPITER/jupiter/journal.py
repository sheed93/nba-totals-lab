"""The common journal: what every engine said before each game, what happened, and why they differ.

A view, not a new source: it is rebuilt from the append-only ledgers of NEPTUNE,
LUNA, JUPITER and COACH, which it only reads. Nothing here feeds a calculation.

Autopsy of a team's points: what separates the result from the forecast is split
exactly between the pace, the shots taken, the shooting, the free throws, overtime,
and what the engine expected differently from the plain averages of both teams.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import timedelta
from statistics import NormalDist

from . import absences, coach, duel, ledger, odds, projection, replay, teams as team_engine
from .facts import parse_time, team_code
from .markets import EASTERN
from .stats import possessions
from .store import latest

CAUSES = ("pace", "volume", "threes", "twos", "free_throws", "overtime", "engine")
MIN_GAMES = 10                  # games of each team before an autopsy
DAYS_SHOWN = 6
FACTORS = ("pace", "shots", "three_share", "three_accuracy", "two_accuracy", "free_throw_points")


def _lines(file):
    if not file.exists():
        return []
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]


def _day(moment):
    return parse_time(moment).astimezone(EASTERN).date()


# ---------- autopsy of a team ----------

def profile(box, minutes):
    """Six numbers that rebuild the points of a team in regulation time, or None."""
    t, plays = box["totals"], box["possessions"]
    twos = t["field_goals_attempted"] - t["three_pointers_attempted"]
    if not plays or min(twos, t["three_pointers_attempted"]) <= 0:
        return None
    return {"pace": plays * 240 / minutes, "shots": t["field_goals_attempted"] / plays,
            "three_share": t["three_pointers_attempted"] / t["field_goals_attempted"],
            "three_accuracy": t["three_pointers_made"] / t["three_pointers_attempted"],
            "two_accuracy": (t["field_goals_made"] - t["three_pointers_made"]) / twos, "free_throw_points": t["free_throws_made"] / plays}


def rebuild(p):
    """Points in 48 minutes from a profile."""
    shots = p["pace"] * p["shots"]
    return shots * (3 * p["three_share"] * p["three_accuracy"] + 2 * (1 - p["three_share"]) * p["two_accuracy"]) + p["pace"] * p["free_throw_points"]


def split(expected, seen):
    """Points due to each factor. Sums exactly to rebuild(seen) - rebuild(expected)."""
    parts = dict.fromkeys(FACTORS, 0.0)
    for order in (FACTORS, FACTORS[::-1]):
        now = dict(expected)
        for name in order:
            before = rebuild(now)
            now[name] = seen[name]
            parts[name] += (rebuild(now) - before) / 2
    return parts


class Averages:
    """Season averages of what a team does and concedes, before each game."""

    def __init__(self):
        self.made, self.allowed, self.league = (defaultdict(lambda: defaultdict(float)) for _ in range(3))
        self.games = defaultdict(int)

    def add(self, team, rival, seen):
        for cell in (self.made[team], self.allowed[rival], self.league["all"]):
            for name, value in seen.items():
                cell[name] += value
            cell["n"] += 1
        self.games[team] += 1

    def expected(self, team, rival):
        if min(self.made[team]["n"], self.allowed[rival]["n"]) < MIN_GAMES:
            return None
        own, given, league = self.made[team], self.allowed[rival], self.league["all"]
        return {name: own[name] / own["n"] + given[name] / given["n"] - league[name] / league["n"] for name in FACTORS}


def autopsies(facts, team_rows):
    """{(game, team): {"base": points expected from averages, "parts": {...}, "overtime": points, "minutes"}} for the season."""
    minutes = defaultdict(float)
    for (game, _), fact in facts.items():
        if fact["status"] == "PLAYED":
            minutes[game, fact["team"]] += fact["seconds"] / 60
    known, out, pending = Averages(), {}, []
    rows = sorted((r for r in team_rows.values() if r["stage"] == "REGULAR"), key=lambda r: (r["tipoff"], r["game_id"], r["team"]))
    day = None
    for row in rows:
        if _day(row["tipoff"]) != day:  # Games of one day never explain each other.
            for args in pending:
                known.add(*args)
            pending, day = [], _day(row["tipoff"])
        rival = team_rows.get((row["game_id"], row["opponent"]))
        if not rival:
            continue
        own, other = possessions(row["totals"]), possessions(rival["totals"])
        played = 48 + 5 * max(0, round((minutes[row["game_id"], row["team"]] / 5 - 48) / 5))
        if not own or not other:
            continue
        seen = profile({"totals": row["totals"], "possessions": (own + other) / 2}, played * 5)
        expected = known.expected(row["team"], row["opponent"])
        points = row["totals"]["points"]
        if seen and abs(rebuild(seen) * played / 48 - points) > 0.5:
            continue  # The shots of this box do not add up to its points: no autopsy, and no trace in the averages.
        if seen and expected:
            out[row["game_id"], row["team"]] = {"base": rebuild(expected), "parts": split(expected, seen),
                                                "overtime": points * (1 - 48 / played), "periods": (played - 48) // 5}
        if seen:
            pending.append((row["team"], row["opponent"], seen))
    return out


def causes(study, points, forecast):
    """{cause: points}, summing exactly to result - forecast."""
    p = study["parts"]
    out = {"pace": p["pace"], "volume": p["shots"] + p["three_share"], "threes": p["three_accuracy"], "twos": p["two_accuracy"],
           "free_throws": p["free_throw_points"], "overtime": study["overtime"], "engine": study["base"] - forecast}
    return {name: round(value, 1) for name, value in out.items()}


# ---------- autopsy of a player ----------

def player_causes(fact, row, history):
    """Points of a player: minutes, shooting, then shots taken. Sums exactly to result - forecast."""
    minutes, forecast, stats = fact["seconds"] / 60, float(row["points"]), fact["stats"]
    needed = ("field_goals_attempted", "three_pointers_attempted", "free_throws_attempted", "field_goals_made", "three_pointers_made", "free_throws_made")
    if not float(row["minutes"]) or any(stats[n] is None for n in needed):
        return None
    total = {n: sum(h["stats"][n] or 0 for h in history) for n in needed}

    def rate(made, tried):
        return made / tried if tried else 0.0

    twos = rate(total["field_goals_made"] - total["three_pointers_made"], total["field_goals_attempted"] - total["three_pointers_attempted"])
    worth = (stats["field_goals_attempted"] - stats["three_pointers_attempted"]) * 2 * twos \
        + stats["three_pointers_attempted"] * 3 * rate(total["three_pointers_made"], total["three_pointers_attempted"]) \
        + stats["free_throws_attempted"] * rate(total["free_throws_made"], total["free_throws_attempted"])
    at_pace = minutes * forecast / float(row["minutes"])
    return {"minutes": round(at_pace - forecast, 1), "attempts": round(worth - at_pace, 1), "shooting": round(stats["points"] - worth, 1)}


# ---------- what every engine said ----------

def market_totals(data):
    """{(away, home, day): total} from NEPTUNE's archive: the line closest to even before tip-off."""
    file, best = data / "market_history.json", {}
    if not file.exists():
        return {}
    for market in json.loads(file.read_text(encoding="utf-8")).get("markets", []):
        price = market.get("over_price")
        if price is None or not 0.35 <= price <= 0.65:
            continue
        try:
            key = team_code(market["away"]), team_code(market["home"]), market["date"]
        except ValueError:
            continue
        if key not in best or abs(price - 0.5) < abs(best[key][1] - 0.5):
            best[key] = float(market["line"]), price
    return {key: line + duel.MARKET_DEVIATION * NormalDist().inv_cdf(price) for key, (line, price) in best.items()}


def _voices(data, folder, season, team_rows):
    """Last word of every engine before tip-off."""
    starts = {game: row["tipoff"] for (game, _), row in team_rows.items() if row["stage"] == "REGULAR"}
    rows = ledger.load(folder)
    said = {version: ledger.official([r for r in rows if r["model_version"] == version], starts)
            for version in (projection.MODEL_VERSION, absences.MODEL_VERSION, team_engine.MODEL_VERSION)}
    again = {(r["game_id"], r["kind"], r["subject_id"]): r for r in replay.load(folder, season) if r["game_id"] in starts}
    neptune = {}
    for row in _lines(data / "predictions_ledger.jsonl"):
        game = str(row.get("match_id"))
        if row.get("event_type") == "settlement" and row.get("projected_total") is not None:
            neptune[game] = row
    return starts, said, again, neptune


# ---------- the season as a whole ----------

def _correlation(pairs):
    n = len(pairs)
    if n < 100:
        return None
    mx, my = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    top = sum((a - mx) * (b - my) for a, b in pairs)
    bottom = math.sqrt(sum((a - mx) ** 2 for a, _ in pairs) * sum((b - my) ** 2 for _, b in pairs))
    r = top / bottom if bottom else 0.0
    z, wide = math.atanh(max(-0.999, min(0.999, r))), 1.96 / math.sqrt(n - 3)
    return [round(r, 2), round(math.tanh(z - wide), 2), round(math.tanh(z + wide), 2)]


def season_view(lines):
    """lines: [(tipoff, team, {cause: points})]. Part of the errors due to each cause, and whether it comes back next game."""
    if len(lines) < 100:
        return None
    errors = [sum(parts.values()) for _, _, parts in lines]
    middle = sum(errors) / len(errors)
    spread = sum((e - middle) ** 2 for e in errors)
    last, pairs, out = {}, defaultdict(list), {}
    for _, team, parts in sorted(lines, key=lambda line: line[0]):
        if team in last:
            for name in CAUSES:
                pairs[name].append((last[team][name], parts[name]))
        last[team] = parts
    for name in CAUSES:
        mean = sum(parts[name] for _, _, parts in lines) / len(lines)
        out[name] = {"share": round(sum((parts[name] - mean) * (e - middle) for (_, _, parts), e in zip(lines, errors)) / spread, 3),
                     "size": round(sum(abs(parts[name]) for _, _, parts in lines) / len(lines), 1), "mean": round(mean, 2),
                     "repeats": None if name == "engine" else _correlation(pairs[name])}
    return {"lines": len(lines), "error": round(sum(map(abs, errors)) / len(errors), 2), "causes": out}


# ---------- what came in ----------

def intake(folder, data, players, now, days=7):
    """{source: {day: records}} over the last days, by day of arrival (UTC)."""
    wanted = {(now - timedelta(days=shift)).date().isoformat() for shift in range(days)}
    out = {name: defaultdict(int) for name in ("espn", "jupiter", "prices", "coach", "neptune", "luna")}
    for row in players:
        out["espn"][str(row["ingested_at"])[:10]] += 1
    for name, pattern in (("jupiter", "forecasts_*.csv"), ("prices", "quotes_*.csv"), ("coach", "coach_*.csv")):
        for file in folder.glob(pattern):
            with file.open(encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle):
                    out[name][row["recorded_at"][:10]] += 1
    for name, files in (("neptune", ("predictions_ledger.jsonl", "market_snapshots.jsonl")), ("luna", ("luna_snapshots.jsonl", "injury_reports.jsonl"))):
        for file in files:
            for row in _lines(data / file):
                out[name][str(row.get("captured_at") or row.get("settled_at") or "")[:10]] += 1
    return {name: {day: count for day, count in sorted(found.items()) if day in wanted} for name, found in out.items()}


# ---------- the journal ----------

def build(folder, data, players, team_rows, season, now):
    facts, seen = latest("players", players), latest("teams", team_rows)
    starts, said, again, neptune = _voices(data, folder, season, seen)
    base, candidate, better = said[projection.MODEL_VERSION], said[absences.MODEL_VERSION], said[team_engine.MODEL_VERSION]
    study, prices = autopsies(facts, seen), market_totals(data)
    before = duel.neptune_voices(data, lambda game, announced: parse_time(starts.get(game, announced)))
    history, by_game = defaultdict(list), defaultdict(list)
    for fact in sorted(facts.values(), key=lambda f: f["tipoff"]):
        by_game[fact["game_id"]].append(fact)
        if fact["status"] == "PLAYED" and fact["stage"] == "REGULAR":
            history[fact["player_id"]].append(fact)
    settled = defaultdict(list)
    for row, won, value in coach.settle(coach.load(folder), players, team_rows):
        if row["list"] == "CHOICE":
            settled[row["game_id"]].append((row, won, value))
    homes = {game: (team, row["opponent"]) for (game, team), row in seen.items() if row["is_home"] and game in starts}
    last_days = sorted({_day(t) for t in starts.values()})[-DAYS_SHOWN:]
    games, everything, scores = [], [], defaultdict(list)
    for game in sorted(homes, key=lambda g: (starts[g], g)):
        home, away = homes[game]
        if (game, away) not in seen:
            continue
        real = {team: seen[game, team]["totals"]["points"] for team in (home, away)}
        live = (game, "team", home) in base
        chosen = {team: (better if live and (game, "team", team) in better else base if live else again).get((game, "team", team)) for team in (home, away)}
        total = sum(real.values())
        line = prices.get((away, home, _day(starts[game]).isoformat()))
        if line is None and game in before:  # The archive comes later: meanwhile, the line NEPTUNE read before the game.
            line = duel.market_line(before[game])
        voices = {"market": line,
                  "neptune": float(neptune[game]["projected_total"]) if game in neptune else None,
                  "jupiter": sum(float(r["points"]) for r in chosen.values()) if all(chosen.values()) else None}
        for name, value in voices.items():
            if value is not None and voices["market"] is not None:
                scores[name].append((game, abs(value - total)))
        sides = {}
        for team in (home, away):
            if chosen[team] and (game, team) in study:
                sides[team] = causes(study[game, team], real[team], float(chosen[team]["points"]))
                everything.append((starts[game], team, sides[team]))
        if _day(starts[game]) not in last_days:
            continue
        people, late, wrong = [], [], []
        for fact in by_game[game]:
            row = (candidate if live else {}).get((game, "player", fact["player_id"])) or (base if live else again).get((game, "player", fact["player_id"]))
            if not row or float(row["average_minutes"]) < ledger.MIN_SCORED_MINUTES:
                continue
            if fact["status"] != "PLAYED":
                if live and row["listed"] != "Out":
                    late.append([fact["player_name"], fact["team"], row["listed"] or "NOT_LISTED", round(float(row["average_points"]), 1)])
                continue
            if live and row["listed"] == "Out":
                wrong.append([fact["player_name"], fact["team"]])
            parts = player_causes(fact, row, [h for h in history[fact["player_id"]] if h["tipoff"] < fact["tipoff"]])
            if parts:
                people.append([fact["player_name"], fact["team"], round(float(row["points"]), 1), fact["stats"]["points"], parts])
        people.sort(key=lambda p: (-abs(p[3] - p[2]), p[0]))
        picks = [[row["name"], row["side"], float(row["line"]), row["stat"], None if won is None else bool(won), value] for row, won, value in settled[game]]
        games.append({"id": game, "day": _day(starts[game]).isoformat(), "home": home, "away": away, "score": [real[home], real[away]], "live": live,
                      "overtime": max((study[game, t]["periods"] for t in (home, away) if (game, t) in study), default=0),
                      "voices": {k: None if v is None else round(v, 1) for k, v in voices.items()}, "forecast": {
                          t: round(float(chosen[t]["points"]), 1) for t in (home, away) if chosen[t]},
                      "causes": sides, "players": people[:6], "late": late, "wrong": wrong, "coach": picks})
    together = {game for game, _ in scores["market"]} & {game for game, _ in scores["jupiter"]}
    return {"generated_at": now.isoformat(), "season": season, "games": games[::-1], "causes": CAUSES,
            "season_view": season_view(everything),
            "scores": {name: {"games": len(rows), "error": round(sum(e for _, e in rows) / len(rows), 2)} if (
                rows := [r for r in scores[name] if name == "neptune" or r[0] in together]) else None for name in ("market", "neptune", "jupiter")},
            "intake": intake(folder, data, players, now)}
