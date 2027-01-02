"""Files of the VENUS site, in data/venus/site. Nothing here enters a calculation."""
from __future__ import annotations

import json
from collections import defaultdict

import venus
from jupiter import duel, intuition, ledger, store, ultimate
from jupiter.facts import parse_time, season_of
from jupiter.store import latest

from . import bridge, coach


def _json(file):
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def write(folder, name, value):
    (folder / "site").mkdir(parents=True, exist_ok=True)
    (folder / "site" / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def _view(row):
    """One forecast of VENUS for the site. Old versions had one memory only."""
    if not row:
        return None
    total, margin = float(row["projected_total"]), float(row["expected_margin"])
    return {"total": round(total, 1), "memory": row.get("memory_total"), "form": row.get("challenger_total"), "points": [round(p, 1) for p in coach.split(total, margin)],
            "margin": round(coach.MARGIN_SHIFT + coach.MARGIN_SLOPE * margin, 1), "pace": row.get("expected_pace"), "luna": row.get("luna_effect"),
            "version": row.get("model_version"), "at": row["captured_at"]}


def index(data, now):
    """The nights of JUPITER's index, with VENUS's own figures."""
    source = _json(data / "jupiter" / "site" / "index.json")
    starts = {g["id"]: g["tipoff"] for d in source["days"] for g in d["games"]}
    said = duel.neptune_voices(data, lambda game, announced: min(now, parse_time(starts.get(game, announced))))
    feed = {str(g["id"]): g for g in _json(data / "market_feed.json").get("games", [])}
    days = []
    for day in source["days"]:
        games = []
        for g in day["games"]:
            told, old = feed.get(g["id"], {}), g.get("neptune") or {}
            model = told.get("model") or {}
            games.append({k: g.get(k) for k in ("id", "tipoff", "status", "home", "away", "score")} | {
                "venus": _view(said.get(g["id"])), "line": old.get("line"), "over": old.get("over"), "level": model.get("league_level"),
                "jupiter": {"points": g["points"], "total": round(sum(g["points"]), 1)} if g.get("points") and None not in g["points"] else None,
                "rest": [model.get("home_rest_days"), model.get("away_rest_days")], "people": (old.get("luna") or {}).get("people", []), "out": (g.get("luna") or {}).get("out", [])})
        days.append({"day": day["day"], "games": games})
    return {"generated_at": now.isoformat(), "today": source["today"], "days": days, "sources": source.get("sources", []), "deviation": [coach.TOTAL_DEVIATION, coach.TEAM_DEVIATION]}


def ratings(data, now):
    """Attack, defence and pace of the thirty teams, as VENUS sees them today."""
    engine = venus.Venus(data, now)
    memory = venus.Memory(engine.lines, engine.starts, engine.facts, venus.day_of(now.isoformat()))
    if not memory.ready:
        return {"teams": {}}
    games, out = defaultdict(list), {}
    points = {(line["game"], line["team"]): line["points"] for line in memory.lines}
    for line in memory.lines:
        games[line["team"]].append((line["day"].isoformat(), line["points"], points.get((line["game"], line["rival"])), line["pace"]))
    fair, pace = memory.ratings["fair", venus.LONG], memory.ratings["pace", venus.LONG]
    for team, lines in games.items():
        whole, last = [a + b for _, a, b, _ in lines if b is not None], [a + b for _, a, b, _ in lines[-5:] if b is not None]
        out[team] = {"attack": round(fair["attack"][team], 1), "defence": round(fair["defence"][team], 1), "pace": round(pace["mean"] + pace["attack"][team] + pace["defence"][team], 1),
                     "total": round(sum(whole) / len(whole), 1), "last": round(sum(last) / len(last), 1), "games": len(lines),
                     "scored": round(sum(x[1] for x in lines) / len(lines), 1), "allowed": round(sum(x[2] for x in lines if x[2] is not None) / len(whole), 1), "form": [[d, a, b] for d, a, b, _ in lines[-8:]]}
    return {"teams": out, "level": round(memory.level, 1), "pace": round(pace["mean"], 1)}


def run(data, rows, items, now):
    """One pass: judge JUPITER's prices with VENUS, record, settle, publish. `items`, `rows`: read by JUPITER just before."""
    folder, source, season = data / "venus", data / "jupiter", season_of(now)
    folder.mkdir(parents=True, exist_ok=True)
    players, teams = [], store.load(source, "teams", season)
    learned = coach.experience(coach.tools.settle(coach.load(folder), players, teams))
    lines = coach.read([i for i in items if parse_time(i["tipoff"]) > now], coach.voices(data, now), learned)
    written = coach.record(folder, lines, now)
    found, _ = intuition.speak(folder, coach.one_per_game(lines, coach._kelly), coach.load(folder), now)
    nights = ultimate.calendar(ledger.load(source))
    pools, passes = ultimate.look(lines, nights, now, groups=("total", "team"), pool=coach.pool)
    ultimate.save(folder, pools, passes, now, ultimate.evening_nights(nights, now))
    linked = bridge.record(folder, data, rows, now)
    write(folder, "index", index(data, now))
    write(folder, "coach", dict(coach.report(folder, players, teams, now), board={"lines": coach.board(lines), "generated_at": now.isoformat()},
                                intuitions=dict(found, **intuition.report(folder, players, teams, now))))
    ultimate.publish(folder, nights, players, teams, now)
    write(folder, "bridge", bridge.report(folder, teams, now))
    try:
        write(folder, "teams", ratings(data, now))
    except (OSError, KeyError, ValueError, ZeroDivisionError) as error:
        print("VENUS team ratings not refreshed:", type(error).__name__, error)
    return {"lines": len(lines), "written": written, "intuitions": [(n["day"], len(n["moods"])) for n in found["live"]], "bridge": linked}
