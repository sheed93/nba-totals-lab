"""THE ULTIMATE INTUITION, on trial: the picks that came back all day and are still good at the last price.

Every pass of the day is written down. A pick is kept when it was in COACH's pool in at least
half of the half-hours in which its game had prices, over two hours at least, and when it still
has a positive margin now. Its chance and its price are the latest ones: they know the most.

A hundred passes are not a hundred opinions: same model, nearly the same data. Coming back
often removes accidents, it proves nothing. That is why this one is judged beside the five
others and never changes them. Frozen when the first game with a price starts.
"""
from __future__ import annotations

import csv
from collections import defaultdict

from . import intuition
from .coach import _day
from .facts import parse_time

VERSION = "ultimate-1.0"
MOOD = "ultimate"
SLOT = 30 * 60                  # seconds: several passes in the same half-hour count once, the last one speaks
MIN_SLOTS = 4                   # half-hours seen before anything is said
OFTEN = 0.5                     # part of the half-hours in which a pick must be there
MAX_PICKS = 5
GROUPS = ("props", "defense")   # the only ones COACH's experience supports; the others open hours earlier
COLUMNS = intuition.COLUMNS + ("seen", "slots")
PASS = ("game_id", "subject_id", "group", "stat", "side", "line", "cost", "chance", "recorded_at")


def _read(file):
    if not file.exists():
        return []
    with file.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _append(file, columns, rows):
    new = not file.exists()
    with file.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, columns, lineterminator="\n", extrasaction="ignore")
        if new:
            writer.writeheader()
        writer.writerows(rows)


def load(folder):
    return [row for file in sorted(folder.glob("ultimate_*.csv")) for row in _read(file)]


def _key(row):
    """One pick, whatever its line: the market moves the line during the day."""
    return row["game_id"], row["subject_id"], row["stat"], row["side"]


def presence(passes):
    """{pick: half-hours with it}, {(game, group): half-hours with prices}. The last pass of each half-hour speaks."""
    last = {}
    for row in passes:
        slot = int(parse_time(row["recorded_at"]).timestamp() // SLOT)
        last[slot] = max(last.get(slot, ""), row["recorded_at"])
    seen, opened = defaultdict(int), defaultdict(int)
    for row in passes:
        if row["recorded_at"] in last.values():
            if row["subject_id"]:
                seen[_key(row)] += 1
            else:
                opened[row["game_id"], row["group"]] += 1
    return seen, opened


def choose(picks, passes):
    """The picks of now that came back often enough, with their shares. Empty when nothing deserves it."""
    seen, opened = presence(passes)
    kept = []
    for pick in picks:
        there, slots = seen[_key(pick)], opened[pick["game_id"], pick["group"]]
        if slots >= MIN_SLOTS and there / slots >= OFTEN:
            kept.append(dict(pick, seen=there, slots=slots))

    def weight(pick):
        return intuition.kelly(pick) * pick["seen"] / pick["slots"]
    kept = sorted(kept, key=lambda p: (-weight(p), _key(p)))[:MAX_PICKS]
    while kept:
        shares = intuition.share([weight(p) for p in kept])
        if shares:
            return [dict(p, share=s) for p, s in zip(kept, shares)]
        kept.pop()  # The last one is worth less than 1 %.
    return []


def speak(folder, items, known, now):
    """Write this pass, then the ultimate intuition if it moved. After the first game it is only read back."""
    days, starts, live, written = defaultdict(list), defaultdict(list), [], 0
    for item in items:
        if parse_time(item["tipoff"]) > now:
            days[_day(item["tipoff"])].append(item)
    for row in [*items, *known]:
        starts[_day(row["tipoff"])].append(parse_time(row["tipoff"]))
    last = intuition._last(load(folder))
    for day in sorted(days):
        open_ = min(starts[day]) > now
        file = folder / f"passes_{day}.csv"
        if open_:
            stamp, pool = now.isoformat(), intuition.pool(days[day])
            groups = sorted({(i["game_id"], i["group"]) for i in days[day] if i["group"] in GROUPS})
            _append(file, PASS, [dict(p, recorded_at=stamp) for p in pool] + [
                {"game_id": game, "group": group, "recorded_at": stamp} for game, group in groups])
            rows = [dict(p, day=day, mood=MOOD, version=VERSION, recorded_at=stamp) for p in choose(pool, _read(file))]
            old = [r for r in last.get(day, []) if r["game_id"]]
            if intuition._moved(old, rows):
                # Nothing left worth keeping: an empty line takes the former version back.
                fresh = rows or [{"day": day, "mood": MOOD, "share": 0, "version": VERSION, "recorded_at": stamp}]
                _append(folder / f"ultimate_{day[:7]}.csv", COLUMNS, fresh)
                written += len(fresh)
                last[day] = fresh
        passes = _read(file)
        live.append(dict(_view([r for r in last.get(day, []) if r.get("game_id")]), day=day, open=open_,
                         slots=len({int(parse_time(r["recorded_at"]).timestamp() // SLOT) for r in passes}), first=min(starts[day]).isoformat()))
    return live, written


def _view(rows):
    if not rows:
        return {"picks": []}
    picks = [{k: r[k] for k in ("game_id", "subject_id", "group", "stat", "name", "team", "opponent", "tipoff", "side")} | {
        "line": float(r["line"]), "cost": float(r["cost"]), "chance": float(r["chance"]), "share": int(r["share"]), "seen": int(r["seen"]), "slots": int(r["slots"])}
        for r in rows]
    told = intuition.evening(picks, [p["share"] for p in picks])
    return {"picks": picks, "recorded_at": rows[0]["recorded_at"], **{k: round(told[k], 4) for k in ("mean", "ahead", "nothing", "bad", "good")}}


def report(folder, players, team_rows, now):
    """Judged by the same code and the same checkpoints as the five others."""
    rows = [r for day in intuition._last(load(folder)).values() for r in day if r["game_id"]]
    return dict(intuition.report(folder, players, team_rows, now, rows, (MOOD,)), version=VERSION)
