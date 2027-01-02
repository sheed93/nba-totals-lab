#!/usr/bin/env python3
"""Replay VENUS on the games already played, then look for where it beats the market and JUPITER.

Research only, by hand:  python VENUS/study.py path/to/data   -> VENUS/site/study.json
Every game is forecast with the previous days only; who sat out is read from the box score.
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import NormalDist, mean

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / name) for name in ("VENUS", "engine", "JUPITER")]
import venus  # noqa: E402
import venus_study  # noqa: E402
import model_trust  # noqa: E402
from jupiter import absences, markets, store, teams  # noqa: E402
from vcoach import bridge, coach, learn  # noqa: E402

WARMUP = 10


def replay(folder, year):
    """[{game, teams, real points, both memories, margin, LUNA}] of one season."""
    source, games, count, out = venus.Replay(folder, year), defaultdict(dict), defaultdict(int), []
    for line in source.lines:
        games[line["day"], line["game"]][line["home"]] = line
    for (day, game), pair in sorted(games.items()):
        if len(pair) != 2:
            continue
        home, away = pair[True], pair[False]
        found = source.forecast(game, home["team"], away["team"], day)
        if found and min(count[home["team"]], count[away["team"]]) >= WARMUP:
            past = source.memory.lines
            form = venus_study.form(past, home["team"], away["team"], 2 * mean(line["points"] for line in past[-300:]))
            if form is not None:
                out.append({"game": game, "day": day.isoformat(), "home": home["team"], "away": away["team"], "real": (home["points"], away["points"]), "memory": found["memory_total"],
                            "form": form, "total": venus.blend(found["memory_total"], form), "margin": found["margin"], "luna": found["luna"]["effect"], "pace": found["pace"]})
        count[home["team"]] += 1
        count[away["team"]] += 1
    return out


def jupiter(folder, year, wanted):
    """{(game, team): points forecast by JUPITER's team engine}, replayed the same way."""
    def season(kind, y):
        return [r for r in store.latest(kind, store.load(folder, kind, y)).values() if r["stage"] == "REGULAR"]
    before, boxes, facts = season("teams", year - 1), season("teams", year), sorted(season("players", year), key=lambda f: (f["tipoff"], f["game_id"]))
    played, days, out = defaultdict(set), defaultdict(list), {}
    for fact in facts:
        if fact["status"] == "PLAYED":
            played[fact["game_id"]].add(fact["player_id"])
    for box in boxes:
        if box["game_id"] in wanted:
            days[venus.day_of(box["tipoff"])].append(box)
    for day, today in sorted(days.items()):
        rotation = absences.Rotation([f for f in facts if venus.day_of(f["tipoff"]) < day])
        engine = teams.TeamEngine([b for b in boxes if venus.day_of(b["tipoff"]) < day], before, rotation, min(b["tipoff"] for b in today))
        for box in today:
            people = {p for t in (box["team"], box["opponent"]) for g in rotation.team_games[t] for p in rotation.present[g, t]}
            said = engine.team(box["team"], box["opponent"], box["is_home"], box["tipoff"], {p: float(p in played[box["game_id"]]) for p in people})
            if said["available"]:
                out[box["game_id"], box["team"]] = said["means"]["points"]
    return out


def interval(values, samples=2000):
    rng = random.Random(1)
    draws = sorted(mean(rng.choices(values, k=len(values))) for _ in range(samples))
    return [round(mean(values), 3), round(draws[int(samples * 0.025)], 3), round(draws[int(samples * 0.975) - 1], 3)]


def against_jupiter(games, said):
    rows = [(g, [said[g["game"], g[s]] for s in ("home", "away")], coach.split(g["total"], g["margin"])) for g in games if all((g["game"], g[s]) in said for s in ("home", "away"))]
    def team(points, real): return mean(abs(a - b) for a, b in zip(points, real))
    def total(points, real): return abs(sum(points) - sum(real))
    mixed = [[(1 - bridge.SHARE) * a + bridge.SHARE * b for a, b in zip(j, v)] for _, j, v in rows]
    out = {"games": len(rows)}
    for name, points in (("jupiter", [r[1] for r in rows]), ("venus", [r[2] for r in rows]), ("bridge", mixed)):
        out[name] = {k: round(mean(f(p, r[0]["real"]) for p, r in zip(points, rows)), 2) for k, f in (("team", team), ("total", total))}
    for name, points in (("venus", [r[2] for r in rows]), ("bridge", mixed)):
        out[f"{name}_gain"] = {k: interval([f(p, r[0]["real"]) - f(r[1], r[0]["real"]) for p, r in zip(points, rows)]) for k, f in (("team", team), ("total", total))}
    return out


def main(data):
    folder, seasons, now, recipes = data / "jupiter", {}, [], defaultdict(dict)
    for year in (2025, 2026, 2027):
        games, name = replay(folder, year), f"{year - 1}-{year % 100}"
        for recipe in learn.RECIPES:
            if recipe != "current":
                recipes[recipe][name] = interval([abs(learn.mix(g["memory"], g["form"], g["luna"], recipe) - sum(g["real"])) - abs(g["total"] - sum(g["real"])) for g in games])
        if year > 2025:
            seasons[name] = against_jupiter(games, jupiter(folder, year, {g["game"] for g in games}))
        now = games
    lines = {(day, home, away): m for (away, home, day), m in model_trust.main_lines(json.loads((data / "market_history.json").read_text())["markets"]).items()}
    rows, cells = [], defaultdict(list)
    for g in now:
        line, real = lines.get((g["day"], g["home"], g["away"])), sum(g["real"])
        row = [g["day"], g["home"], g["away"], round(g["total"], 1), real, *(round(p, 1) for p in coach.split(g["total"], g["margin"])), *g["real"], round(g["luna"], 1), round(g["pace"], 1), None, None, None, None]
        if line and line["line"] % 1 == 0.5:
            voice = {"home": g["home"], "away": g["away"], **{k: g[k] for k in ("total", "memory", "form", "margin")}}
            whole, memory, form = (coach.chance(voice, view, "total", "GAME", line["line"]) for view in ("total", "memory", "form"))
            price, kind = line["over_price"], coach.signal(line["over_price"], whole, memory, form)
            row[11:] = [line["line"], round(price, 3), round(whole, 3), kind]
            side = whole > price
            cells[kind].append((g["day"], (real > line["line"]) == side, markets.cost(min(0.99, (price if side else 1 - price) + 0.01))))
        rows.append(row)
    days = sorted({c[0] for group in cells.values() for c in group})
    middle = days[len(days) // 2]
    signals = {}
    for kind, group in cells.items():
        halves = [[c[1] for c in group if (c[0] < middle) == first] for first in (True, False)]
        signals[kind] = {"games": len(group), "won": sum(c[1] for c in group), "right": interval([float(c[1]) for c in group]), "gain": interval([c[1] - c[2] for c in group]),
                         "halves": [[len(h), sum(h)] for h in halves]}
    priced = [(r[11] + coach.TOTAL_DEVIATION * NormalDist().inv_cdf(r[12]), r[3], r[4]) for r in rows if r[11]]
    told = {"made_on": date.today().isoformat(), "columns": ["day", "home", "away", "venus", "real", "venus_home", "venus_away", "home_points", "away_points", "luna", "pace", "line", "price", "chance", "signal"],
            "rows": rows, "signals": signals, "market": {"games": len(priced), "market": round(mean(abs(m - r) for m, _, r in priced), 2), "venus": round(mean(abs(v - r) for _, v, r in priced), 2)},
            "jupiter": seasons, "recipes": recipes}
    (ROOT / "VENUS" / "site" / "study.json").write_text(json.dumps(told, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in told.items() if k not in ("rows", "columns")}, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
