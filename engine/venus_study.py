#!/usr/bin/env python3
"""Replay VENUS 2.0 on three seasons with the production code, fit its weights on the first two, judge on the third.

Research only, run by hand:  python engine/venus_study.py path/to/data
Every game is forecast with the games of the previous days only.
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import venus  # noqa: E402
import lens  # noqa: E402
from jupiter.teams import _solve  # noqa: E402

NAMES = ("long", "short", "shooting", "points", "blocks")
WARMUP = 10                 # games of each team before a season is scored


def form(lines, home, away, level):
    """VENUS 1.2 rebuilt from the same lines, for seasons NEPTUNE did not archive."""
    sides = []
    for team in (home, away):
        own = [line for line in lines if line["team"] == team][-5:][::-1]
        other = {line["game"]: line for line in lines if line["rival"] == team}
        if len(own) < 5:
            return None
        w = [0.92 ** i for i in range(5)]
        mean = lambda values: sum(a * b for a, b in zip(w, values)) / sum(w)  # noqa: E731
        sides.append((mean([l["pace"] for l in own]), mean([l["scored"] for l in own]), mean([other[l["game"]]["scored"] for l in own])))
    (hp, ho, hd), (ap, ao, ad) = sides
    base = (hp + ap) / 2 * ((ho + ad) / 2 + (ao + hd) / 2) / 100 + 0.63
    return level + 0.75 * (base - level)


def collect(folder, years):
    out = []
    for year in years:
        replay, games = venus.Replay(folder, year), defaultdict(dict)
        for line in replay.lines:
            games[line["day"], line["game"]][line["home"]] = line
        count = defaultdict(int)
        for (day, game), pair in sorted(games.items()):
            home, away = pair[True], pair[False]
            found = replay.forecast(game, home["team"], away["team"], day)
            if found and min(count[home["team"]], count[away["team"]]) >= WARMUP:
                past = replay.memory.lines
                recent = [line["points"] for line in past[-300:]]
                old = form(past, home["team"], away["team"], 2 * sum(recent) / len(recent))
                if old is not None:
                    out.append({"season": year, "day": day.isoformat(), "game": game, "real": home["points"] + away["points"], "margin": home["points"] - away["points"],
                                "overtimes": home["overtimes"], "level": found["level"], "old": old, "expected_margin": found["margin"],
                                **found["views"], "points": found["luna"]["points"], "blocks": found["luna"]["blocks"], "code": found["memory_total"]})
            count[home["team"]] += 1
            count[away["team"]] += 1
        print(year, len(out), flush=True)
    return out


def fit(rows, ridge=0.004):
    """Least squares on (total - level), without constant. Returns weights, their errors and correlations."""
    scale = {n: (sum(r[n] ** 2 for r in rows) / len(rows)) ** 0.5 for n in NAMES}
    x = [[r[n] / scale[n] for n in NAMES] for r in rows]
    y = [r["real"] - r["level"] for r in rows]
    size = len(NAMES)
    normal = [[sum(a[i] * a[j] for a in x) + (ridge * len(x) if i == j else 0) for j in range(size)] for i in range(size)]
    w = _solve(normal, [sum(a[i] * b for a, b in zip(x, y)) for i in range(size)])
    noise = sum((b - sum(p * q for p, q in zip(w, a))) ** 2 for a, b in zip(x, y)) / len(x)
    inverse = [_solve(normal, [float(i == j) for i in range(size)]) for j in range(size)]
    errors = {n: (noise * inverse[i][i]) ** 0.5 / scale[n] for i, n in enumerate(NAMES)}
    link = inverse[3][4] / (inverse[3][3] * inverse[4][4]) ** 0.5
    return {n: w[i] / scale[n] for i, n in enumerate(NAMES)}, errors, link


def compare(rows, a, b, samples=2000):
    gaps = [abs(r[a] - r["real"]) - abs(r[b] - r["real"]) for r in rows]
    rng = random.Random(1)
    draws = sorted(sum(rng.choices(gaps, k=len(gaps))) / len(gaps) for _ in range(samples))
    return [round(sum(gaps) / len(gaps), 3), round(draws[int(samples * .025)], 3), round(draws[int(samples * .975) - 1], 3)]


def main(data):
    rows = collect(data / "jupiter", (2025, 2026, 2027))
    past, now = [r for r in rows if r["season"] < 2027], [r for r in rows if r["season"] == 2027]
    weights, errors, link = fit(past)
    print("weights", {k: round(v, 3) for k, v in weights.items()}, "errors", {k: round(v, 3) for k, v in errors.items()}, "correlation", round(link, 2))
    for year in (2025, 2026, 2027):  # Each past season is judged with the weights of the other one.
        used = fit([r for r in past if r["season"] != year])[0]
        for r in rows:
            if r["season"] == year:
                r["bare"] = r["level"] + sum(used[n] * r[n] for n in NAMES[:3])
                r["memory"] = r["bare"] + sum(used[n] * r[n] for n in NAMES[3:])
                r["new"], r["blind"] = venus.blend(r["memory"], r["old"]), venus.blend(r["bare"], r["old"])
    for name, group in (("2024-25", [r for r in past if r["season"] == 2025]), ("2025-26", [r for r in past if r["season"] == 2026]), ("2026-27", now), ("all", rows)):
        print(name, len(group), {k: round(sum(abs(r[k] - r["real"]) for r in group) / len(group), 3) for k in ("old", "bare", "memory", "blind", "new")},
              "new-old", compare(group, "new", "old"), "with-without LUNA", compare(group, "new", "blind"),
              "bias", round(sum(r["new"] - r["real"] for r in group) / len(group), 2), "rmse", round((sum((r["new"] - r["real"]) ** 2 for r in group) / len(group)) ** .5, 2))
    extra = [r for r in rows if r["overtimes"]]
    print("overtime", round(len(extra) / len(rows), 4), "points", round(sum((r["real"] - r["new"]) / r["overtimes"] for r in extra) / len(extra), 1),
          "expected", round(sum(venus.overtime_chance(r["expected_margin"]) for r in rows) / len(rows), 4))
    return rows


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    found = main(folder)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(found))
