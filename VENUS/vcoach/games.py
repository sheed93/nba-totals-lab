"""THE REGISTER: every finished game since 28.12.2026 with everything known about it, one line each, never modified.

Two forecasts live side by side and are never mixed:
- `said`: what was really written before the game, by the version of that day;
- `today`: what the current VENUS gives with the games of the previous days only (who sat out is read
  from the box score). Computed once, when the game enters the register.
"""
from __future__ import annotations

import json
from collections import defaultdict

import venus
import venus_study
from jupiter import duel, ledger, store
from jupiter.facts import parse_time, season_of
from jupiter.stats import possessions
from jupiter.store import latest

from .coach import split

START = "2026-12-28"            # the first forecast ever recorded
PARTS = ("total", "memory", "form", "margin", "luna", "pace")


def load(folder):
    return [json.loads(line) for file in sorted(folder.glob("games_*.jsonl")) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]


def _said(row):
    if not row:
        return None
    return {"total": row["projected_total"], "memory": row.get("memory_total"), "form": row.get("challenger_total"), "margin": row["expected_margin"],
            "luna": row.get("luna_effect"), "pace": row.get("expected_pace"), "version": row.get("model_version") or "venus-baseline", "at": row["captured_at"]}


def people(luna):
    return sorted(([p["name"], code, p["effect"]] for code, side in luna["teams"].items() for p in side["people"]), key=lambda p: -abs(p[2]))[:8]


def update(folder, data, now):
    """Add the games finished since the last pass. Returns how many."""
    source, year = data / "jupiter", season_of(now)
    boxes = {key: row for key, row in latest("teams", store.load(source, "teams", year)).items() if row["stage"] == "REGULAR"}
    known = {row["game"] for row in load(folder)}
    sides = defaultdict(dict)
    for (game, _), row in boxes.items():
        sides[game][bool(row["is_home"])] = row
    fresh = sorted((g for g, pair in sides.items() if len(pair) == 2 and g not in known and venus.day_of(pair[True]["tipoff"]).isoformat() >= START), key=lambda g: (sides[g][True]["tipoff"], g))
    if not fresh:
        return 0
    starts = {g: parse_time(sides[g][True]["tipoff"]) for g in fresh}
    voices = duel.neptune_voices(data, lambda game, _: starts.get(game))
    own = defaultdict(dict)
    for model in (duel.projection.MODEL_VERSION, duel.team_engine.MODEL_VERSION):
        rows = [r for r in ledger.load(source) if r["game_id"] in starts and r["kind"] == "team" and r["model_version"] == model]
        for (game, _, team), row in ledger.official(rows, {g: sides[g][True]["tipoff"] for g in fresh}).items():
            own[game][team] = float(row["points"])
    replay, lines = venus.Replay(source, year), []
    for game in fresh:
        home, away = sides[game][True], sides[game][False]
        day = venus.day_of(home["tipoff"])
        found = replay.forecast(game, home["team"], away["team"], day)
        past = [line for line in replay.lines if line["day"] < day]
        form = venus_study.form(past, home["team"], away["team"], 2 * sum(line["points"] for line in past[-300:]) / len(past[-300:])) if past else None
        today = None if not found or form is None else {
            "total": round(venus.blend(found["memory_total"], form), 2), "memory": round(found["memory_total"], 2), "form": round(form, 2), "margin": round(found["margin"], 2),
            "luna": found["luna"]["effect"], "pace": round(found["pace"], 2), "level": round(found["level"], 2), "people": people(found["luna"])}
        plays = [possessions(box["totals"]) for box in (home, away)]
        played = next((line for line in replay.lines if line["game"] == game), {})
        row = voices.get(game)
        points = own.get(game, {})
        lines.append({"game": game, "day": day.isoformat(), "tipoff": home["tipoff"], "home": home["team"], "away": away["team"], "score": [home["totals"]["points"], away["totals"]["points"]],
                      "overtimes": played.get("overtimes", 0), "pace": round(played["pace"], 1) if played.get("pace") else round(sum(plays) / 2, 1) if all(plays) else None,
                      "threes": [[int(box["totals"]["three_pointers_made"]), int(box["totals"]["three_pointers_attempted"])] for box in (home, away)],
                      "line": row.get("market_line") if row else None, "over": row.get("entry_price_over") if row else None, "said": _said(row), "today": today,
                      "jupiter": [round(points[t], 1) for t in (home["team"], away["team"])] if len(points) == 2 else None, "recorded_at": now.isoformat()})
    with (folder / f"games_{year}.jsonl").open("a", encoding="utf-8") as handle:
        handle.writelines(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n" for line in lines)
    return len(lines)


def points(voice):
    return split(float(voice["total"]), float(voice["margin"]))
