"""Reads the projects' own files and builds games as they were known before tip-off. Writes nothing."""
from __future__ import annotations

import json
from collections import defaultdict

from jupiter import absences, ledger, projection, store
from jupiter.facts import parse_time, season_of
from jupiter.store import latest
from vcoach import games as register


def read(file):
    return json.loads(file.read_text(encoding="utf-8"))


def live_games(data, now):
    """Games whose VENUS 2.0 forecast and JUPITER forecasts were all written before the start."""
    folder, year = data / "jupiter", season_of(now)
    rows = {r["game"]: r for r in register.load(data / "venus") if r["said"] and r["said"].get("memory") is not None and parse_time(r["said"]["at"]) < parse_time(r["tipoff"])}
    facts = latest("players", store.load(folder, "players", year))
    starts = {game: row["tipoff"] for game, row in rows.items()}
    chosen = {}
    every = [r for r in ledger.load(folder) if r["kind"] == "player" and r["game_id"] in starts]
    for model in (projection.MODEL_VERSION, absences.MODEL_VERSION):  # the second one wins when it exists
        chosen.update(ledger.official([r for r in every if r["model_version"] == model], starts))
    people = defaultdict(list)
    for (game, _, player), row in chosen.items():
        fact = facts.get((game, player))
        if fact and fact["status"] == "PLAYED" and float(row["average_minutes"]) >= 15:
            people[game].append({"team": row["team"], "points": float(row["points"]), "blocks": float(row["blocks"]), "average_blocks": float(row["average_blocks"]),
                                 "real_points": fact["stats"]["points"], "real_blocks": fact["stats"]["blocks"]})
    out = []
    for game, row in sorted(rows.items(), key=lambda item: (item[1]["tipoff"], item[0])):
        said = row["said"]
        out.append({"game": game, "day": row["day"], "home": row["home"], "away": row["away"], "real": tuple(row["score"]), "jupiter": tuple(row["jupiter"]) if row["jupiter"] else None,
                    "venus": {k: said[k] for k in ("total", "margin", "luna", "pace")}, "players": people[game], "line": row["line"], "over": row["over"]})
    return out
