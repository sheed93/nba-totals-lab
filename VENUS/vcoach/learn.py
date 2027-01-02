"""VENUS IMPROVES ITSELF, with rules written in advance. Computed again from the register at each pass.

Three things move, each at its own speed:
1. the margin of error behind every percentage: a little after each game;
2. how far a gap with the market is trusted: coach.experience, after each settled line;
3. the recipe (share of the recent form, strength of LUNA): four others run beside it. Every 200
   games one may replace it, only if it was closer with 99.5 % confidence and also on the replayed
   seasons. Otherwise nothing changes.
Only forecasts really written before a game count. This touches the Coach and the site of VENUS:
neither the engine (engine/venus.py) nor JUPITER. Rules fixed on 02.01.2027, before the first verdict.
"""
from __future__ import annotations

import csv
import random
from math import sqrt
from statistics import NormalDist, mean

from . import coach, games

VERSION = "learn-1.0"
# name: (share of the recent form, strength of LUNA)
RECIPES = {"current": (0.25, 1.0), "more_form": (0.40, 1.0), "less_form": (0.10, 1.0), "no_luna": (0.25, 0.0), "strong_luna": (0.25, 1.5)}
EVERY, LEVEL = 200, 0.995
PATIENCE = 400                  # games: weight of the two seasons behind the starting margin of error
COLUMNS = ("day", "games", "right", "lined", "venus", "market", "deviation", "total_weight", "team_weight", "recipe", "recorded_at")


def mix(memory, form, luna, recipe):
    share, strength = RECIPES[recipe]
    return (1 - share) * (memory + (strength - 1) * luna) + share * form


def official(rows):
    """Games whose two memories were written before tip-off."""
    return sorted((r for r in rows if r["said"] and r["said"].get("memory") is not None and r["said"].get("form") is not None), key=lambda r: (r["tipoff"], r["game"]))


def _error(row, recipe):
    said = row["said"]
    return abs(mix(said["memory"], said["form"], said["luna"] or 0, recipe) - sum(row["score"]))


def gain(rows, recipe, base, level=0.95, samples=2000):
    """[mean difference of error, low, high]: negative means closer than `base`."""
    gaps, rng = [_error(r, recipe) - _error(r, base) for r in rows], random.Random(1)
    draws = sorted(mean(rng.choices(gaps, k=len(gaps))) for _ in range(samples))
    edge = int(samples * (1 - level) / 2)
    return [round(mean(gaps), 3), round(draws[edge], 3), round(draws[-1 - edge], 3)]


def choose(rows, seasons):
    """(recipe in use, [every decision]). `seasons`: {recipe: mean gain on the replayed seasons}."""
    now, log = "current", []
    for size in range(EVERY, len(rows) + 1, EVERY):
        part = rows[:size]
        found = {name: gain(part, name, now, LEVEL) for name in RECIPES if name != now}
        ready = [name for name, g in found.items() if g[2] < 0 and seasons.get(name, 0.0) < seasons.get(now, 0.0)]
        new = min(ready, key=lambda n: found[n][0]) if ready else now
        log.append({"games": size, "day": part[-1]["day"], "from": now, "to": new})
        now = new
    return now, log


def deviation(rows, recipe="current"):
    """Usual distance between VENUS and the real total, corrected a little by each game."""
    squares = sum(_error(r, recipe) ** 2 for r in rows)
    return sqrt((PATIENCE * coach.TOTAL_DEVIATION ** 2 + squares) / (PATIENCE + len(rows)))


def state(folder, study):
    """What the Coach uses now."""
    rows = official(games.load(folder))
    seasons = {name: mean(s[0] for s in found.values()) for name, found in (study.get("recipes") or {}).items()}
    recipe, log = choose(rows, seasons)
    return {"recipe": recipe, "deviation": deviation(rows, recipe), "log": log, "rows": rows}


def expected(line, price):
    """Total the market really expects behind a line and its price."""
    return None if line is None or price is None or not 0.03 < price < 0.97 else line + coach.TOTAL_DEVIATION * NormalDist().inv_cdf(price)


def _diary(folder):
    file = folder / "learning.csv"
    if not file.exists():
        return []
    with file.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write(folder, now, experience, current):
    """One line per finished night: what VENUS did and what she keeps from it."""
    done, rows = {r["day"] for r in _diary(folder)}, games.load(folder)
    nights = sorted({r["day"] for r in rows} - done)
    file, new = folder / "learning.csv", not (folder / "learning.csv").exists()
    with file.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        if new:
            writer.writerow(COLUMNS)
        for day in nights:
            night = [r for r in rows if r["day"] == day and r["said"]]
            if not night:
                continue
            lined = [r for r in night if r["line"] is not None]
            market = [abs(m - sum(r["score"])) for r in lined if (m := expected(r["line"], r["over"])) is not None]
            until = official([r for r in rows if r["day"] <= day])
            writer.writerow([day, len(night), sum((r["said"]["total"] > r["line"]) == (sum(r["score"]) > r["line"]) for r in lined), len(lined),
                             round(mean(abs(r["said"]["total"] - sum(r["score"])) for r in night), 2), round(mean(market), 2) if market else "",
                             round(deviation(until, current["recipe"]), 2), experience["total", "agree"]["weight"], experience["team", "agree"]["weight"], current["recipe"], now.isoformat()])
    return len(nights)


def report(folder, current, experience, study, now):
    rows = current["rows"]
    trials = [{"name": name, "games": len(rows), "live": gain(rows, name, current["recipe"]) if len(rows) >= 2 else None, "seasons": (study.get("recipes") or {}).get(name)}
              for name in RECIPES if name != current["recipe"]]
    return {"version": VERSION, "generated_at": now.isoformat(), "recipe": current["recipe"], "deviation": round(current["deviation"], 2), "start": coach.TOTAL_DEVIATION,
            "games": len(rows), "next": (len(rows) // EVERY + 1) * EVERY, "trials": trials, "log": current["log"], "diary": _diary(folder)[-30:],
            "trust": {f"{g}_{s}": experience[g, s] for g in ("total", "team") for s in coach.SIGNALS}}
