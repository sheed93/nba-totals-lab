#!/usr/bin/env python3
"""Fit LUNA 1.1 on 2024-25 and 2025-26 with the production code, compare it with LUNA 1.0 on three seasons.

Research only, run by hand:  python LUNA/LUNA-1.0/study_1_1.py path/to/data
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(Path(__file__).resolve().parent)]
import influence  # noqa: E402
import venus  # noqa: E402
import venus_study  # noqa: E402
from jupiter.teams import _solve  # noqa: E402


def collect(folder, years):
    rows, people = [], {}
    for year in years:
        for day, games in influence.past_games(folder, year):
            fresh = []
            for game, home, away, found, gaps in games:
                if not found:
                    continue
                past = [line for line in venus_lines(folder, year) if line["day"] < day]
                recent = [line["points"] for line in past[-300:]]
                form = venus_study.form(past, home["team"], away["team"], 2 * sum(recent) / len(recent))
                real, bare = home["points"] + away["points"], found["level"] + found["matchup"]
                fresh.append((gaps, real - bare))
                if form is not None:
                    rows.append({"season": year, "game": game, "real": real, "bare": bare, "form": form, "old": found["luna"]["effect"],
                                 "x": influence.features(gaps, people)})
            for gaps, surprise in fresh:
                influence.learn(people, gaps, surprise)
        print(year, len(rows), flush=True)
    return rows


_LINES = {}


def venus_lines(folder, year):
    if year not in _LINES:
        _LINES[year] = venus.Replay(folder, year).lines
    return _LINES[year]


def fit(rows, ridge=0.004):
    size = 3
    scale = [(sum(r["x"][i] ** 2 for r in rows) / len(rows)) ** 0.5 for i in range(size)]
    x = [[r["x"][i] / scale[i] for i in range(size)] for r in rows]
    y = [r["real"] - r["bare"] for r in rows]
    normal = [[sum(a[i] * a[j] for a in x) + (ridge * len(x) if i == j else 0) for j in range(size)] for i in range(size)]
    found = _solve(normal, [sum(a[i] * b for a, b in zip(x, y)) for i in range(size)])
    return [w / s for w, s in zip(found, scale)]


def main(data):
    rows = collect(data / "jupiter", (2025, 2026, 2027))
    past = [r for r in rows if r["season"] < 2027]
    print("STAR, PROTECTION, PERSONAL =", [round(w, 3) for w in fit(past)])
    for year in (2025, 2026, 2027):  # Each past season is judged with the weights of the other one.
        used = fit([r for r in past if r["season"] != year])
        for r in rows:
            if r["season"] == year:
                r["luna_1_0"] = venus.blend(r["bare"] + r["old"], r["form"])
                r["luna_1_1"] = venus.blend(r["bare"] + sum(w * v for w, v in zip(used, r["x"])), r["form"])
    for name, group in (*((str(y), [r for r in rows if r["season"] == y]) for y in (2025, 2026, 2027)), ("all", rows)):
        print(name, len(group), {k: round(sum(abs(r[k] - r["real"]) for r in group) / len(group), 3) for k in ("luna_1_0", "luna_1_1")},
              "1.1 - 1.0", venus_study.compare(group, "luna_1_1", "luna_1_0"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
