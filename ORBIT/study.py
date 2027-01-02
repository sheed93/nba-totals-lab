#!/usr/bin/env python3
"""Test every idea of the laboratory on the replayed seasons. Research only, by hand (about five minutes):

    python ORBIT/study.py path/to/data      -> ORBIT/evidence.json

Each game is forecast with the previous days only. Who sat out is read from the box score, for every engine.
Players are replayed with the frozen 2.0 engine: the live test uses the engine in production.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / name) for name in ("ORBIT", "VENUS", "engine", "JUPITER")]
from jupiter import replay as players_replay, store  # noqa: E402
from orbit import lab  # noqa: E402

sys.path.insert(0, str(ROOT / "VENUS"))
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("venus_season", ROOT / "VENUS" / "study.py")
venus_season = importlib.util.module_from_spec(spec)
spec.loader.exec_module(venus_season)


def season(folder, year):
    games = venus_season.replay(folder, year)
    wanted = {g["game"] for g in games}
    own = venus_season.jupiter(folder, year, wanted) if year > 2025 else {}
    people = defaultdict(list)
    if year > 2025:
        facts = [f for y in (year - 1, year) for f in store.latest("players", store.load(folder, "players", y)).values()]
        real = {(f["game_id"], f["player_id"]): f for f in facts}
        for row in players_replay.compute(facts, year, set()):
            fact = real.get((row["game_id"], row["subject_id"]))
            if row["kind"] == "player" and row["game_id"] in wanted and fact["status"] == "PLAYED" and float(row["average_minutes"]) >= 15:
                people[row["game_id"]].append({"team": row["team"], "points": float(row["points"]), "blocks": float(row["blocks"]), "average_blocks": float(row["average_blocks"]),
                                               "real_points": fact["stats"]["points"], "real_blocks": fact["stats"]["blocks"]})
    out = []
    for g in games:
        pair = [own.get((g["game"], g[side])) for side in ("home", "away")]
        out.append({"game": g["game"], "day": g["day"], "home": g["home"], "away": g["away"], "real": g["real"], "jupiter": tuple(pair) if None not in pair else None,
                    "venus": {k: g[k] for k in ("total", "margin", "luna", "pace")}, "players": people[g["game"]]})
    return out


def main(data):
    found = {idea.id: {} for idea in lab.IDEAS}
    for year in (2025, 2026, 2027):
        games = season(data / "jupiter", year)
        for idea in lab.IDEAS:
            result = lab.run(idea, games)
            if result:
                found[idea.id][f"{year - 1}-{year % 100}"] = result
        print(year, len(games), flush=True)
    (ROOT / "ORBIT" / "evidence.json").write_text(json.dumps({"made_on": date.today().isoformat(), "ideas": found}, separators=(",", ":")) + "\n", encoding="utf-8")
    for idea in lab.IDEAS:
        print(idea.id, lab.past(found[idea.id]), {k: (v["mean"], v["low"], v["high"], v["games"]) for k, v in found[idea.id].items()})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
