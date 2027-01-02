"""THE ULTIMATE INTUITION, on trial: the five picks with the best gain on average over the whole day.

watch.py looks every five minutes, from the end of a night until 19:00 in Switzerland, or one hour
before the first game when that is earlier. Each pass writes down COACH's best picks by mean gain for
one franc. At the end these gains are averaged over every pass in which the game had prices; a pass
without the pick counts as zero. The five best averages are taken, with the same share each (since
1.2). A pick needs two hours of prices, a quarter of the passes, and a positive margin at the last one:
its chance and its price are the latest, they know the most.

After the lock the same passes go on until the last game starts, on the games still to come: this live
version follows the late absences and prices. It is only shown; the locked one is the one judged.

A hundred passes are not a hundred opinions: same model, nearly the same data. Coming back often
removes accidents, it proves nothing. That is why this one is judged beside the five others and
never changes them. Once locked, the judged version is never modified.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import coach, intuition, markets
from .coach import _day
from .facts import parse_time

VERSION = "ultimate-1.2"
MOOD = "ultimate"
LOCK = timedelta(hours=1)       # before the first game of the night, at the latest
EVENING, SWISS = time(19), ZoneInfo("Europe/Zurich")  # asked by Kilian on 02.01.2027
NIGHT = timedelta(hours=3)      # a game is over by then: the next night can start
AHEAD = timedelta(hours=36)     # as far as the ledger looks
SLOT = 5 * 60                   # seconds: two jobs passing together count once, the last one speaks
MIN_SLOTS, MIN_SPAN = 4, timedelta(hours=2)  # before anything is said about a game
OFTEN = 0.25                    # part of the passes in which a pick must be there
MAX_PICKS = 5
GROUPS = ("props", "defense")   # the only ones COACH's experience supports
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


def load(folder, name="ultimate"):
    """`name`: "ultimate" for the judged version, "evening" for the live one after the lock."""
    return [row for file in sorted(folder.glob(f"{name}_*.csv")) for row in _read(file)]


def _key(row):
    """One pick, whatever its line: the market moves the line during the day."""
    return row["game_id"], row["subject_id"], row["stat"], row["side"]


# ---------- when ----------

def calendar(rows):
    """{night: {game: tip-off}} from the forecast ledger, games already started included."""
    games = {row["game_id"]: row["tipoff"] for row in rows}  # the last row knows the last schedule
    out = defaultdict(dict)
    for game, tipoff in games.items():
        out[_day(tipoff)][game] = parse_time(tipoff)
    return dict(out)


def lock(games):
    """19:00 in Switzerland on the day of the night, or one hour before its first game when that is earlier."""
    first = min(games.values())
    evening = datetime.combine(datetime.fromisoformat(_day(first.isoformat())), EVENING, SWISS)
    return min(first - LOCK, evening.astimezone(first.tzinfo))


def open_nights(nights, now, early=False):
    """Nights to watch now: not locked, and the games of the nights before are over (unless `early`)."""
    out = []
    for day, games in sorted(nights.items()):
        before = [t for other, tips in nights.items() if other < day for t in tips.values()]
        if now < lock(games) and (early or not before or max(before) + NIGHT <= now):
            out.append(day)
    return out


def evening_nights(nights, now):
    """Nights already locked with a game still to come."""
    return [day for day, games in sorted(nights.items()) if lock(games) <= now < max(games.values())]


# ---------- one pass ----------

def gain(pick):
    """Mean gain for one franc, if COACH's chance is right."""
    return pick["chance"] / pick["cost"] - 1


def candidates(rows, prices, learned, now):
    """COACH's own judgment on every player line, up to 36 hours ahead. `prices`: {kind: open markets}, `rows`: the ledger."""
    last = {}
    for row in rows:
        if now < parse_time(row["tipoff"]) <= now + AHEAD:
            last[row["game_id"], row["kind"], row["subject_id"], row["model_version"]] = dict(row, is_home=int(row["is_home"]))
    voices = defaultdict(dict)
    for (*subject, version), row in last.items():
        voices[tuple(subject)][version] = row
    quotes = [q for kind, found in prices.items() for q in markets.read(kind, found, list(last.values()), now, AHEAD)[0]]
    return [coach.judge(item, learned) for item in coach.from_quotes(quotes, voices) if item["jupiter"] is not None and item["without_luna"] is not None]


def look(items, nights, now, early=False, groups=GROUPS, pool=intuition.pool):
    """({night: pool}, {night: lines of this pass}) for the nights being watched. VENUS gives its own groups and pool."""
    pools, lines, stamp = {}, {}, now.isoformat()
    for day in sorted({*open_nights(nights, now, early), *evening_nights(nights, now)}):
        mine = [i for i in items if _day(i["tipoff"]) == day and i["group"] in groups]
        if mine:
            pools[day] = pool(mine, gain)
            lines[day] = [dict(p, recorded_at=stamp) for p in pools[day]] + [
                {"game_id": game, "group": group, "recorded_at": stamp} for game, group in sorted({(i["game_id"], i["group"]) for i in mine})]
    return pools, lines


# ---------- the choice ----------

def _slot(stamp):
    return int(parse_time(stamp).timestamp() // SLOT)


def presence(passes):
    """{pick: passes with it}, {(game, group): slots with prices}, {pick: sum of its gains}."""
    last = {}
    for row in passes:
        slot = _slot(row["recorded_at"])
        last[slot] = max(last.get(slot, ""), row["recorded_at"])
    kept, seen, opened, gains = set(last.values()), defaultdict(int), defaultdict(set), defaultdict(float)
    for row in passes:
        if row["recorded_at"] in kept:
            if row["subject_id"]:
                seen[_key(row)] += 1
                gains[_key(row)] += gain({k: float(row[k]) for k in ("chance", "cost")})
            else:
                opened[row["game_id"], row["group"]].add(_slot(row["recorded_at"]))
    return seen, opened, gains


def choose(picks, passes):
    """The five picks of now with the best gain on average over the day. Empty when nothing deserves it."""
    seen, opened, gains = presence(passes)
    kept = []
    for pick in picks:
        there, slots = seen[_key(pick)], opened[pick["game_id"], pick["group"]]
        if len(slots) >= MIN_SLOTS and (max(slots) - min(slots)) * SLOT >= MIN_SPAN.total_seconds() and there / len(slots) >= OFTEN:
            kept.append(dict(pick, seen=there, slots=len(slots), average=gains[_key(pick)] / len(slots)))
    kept = sorted(kept, key=lambda p: (-p["average"], _key(p)))[:MAX_PICKS]
    return [dict(p, share=s) for p, s in zip(kept, intuition.share([1.0] * len(kept)))] if kept else []


def save(folder, pools, lines, now, late=()):
    """Append the passes, then the choice when it moved. `now`: time of the last pass. `late`: nights already locked at that time."""
    versions, written = {name: intuition._last(load(folder, name)) for name in ("ultimate", "evening")}, 0
    for day, rows in lines.items():
        _append(folder / f"passes_{day}.csv", PASS, rows)
    for day, pool in pools.items():
        name = "evening" if day in late else "ultimate"
        last = versions[name]
        rows = [dict(p, day=day, mood=MOOD, version=VERSION, recorded_at=now.isoformat()) for p in choose(pool, _read(folder / f"passes_{day}.csv"))]
        before = [r for r in last.get(day, []) if r["game_id"]]
        if intuition._moved(before, rows) or rows and before[0]["version"] != VERSION:
            # Nothing left worth keeping: an empty line takes the former version back.
            fresh = rows or [{"day": day, "mood": MOOD, "share": 0, "version": VERSION, "recorded_at": now.isoformat()}]
            _append(folder / f"{name}_{day[:7]}.csv", COLUMNS, fresh)
            written += len(fresh)
    return written


# ---------- the site and the e-mail ----------

def _told(rows, passes):
    """One version with its counts. The choice is written again only when it moves: its counts are read from the passes."""
    seen, opened, gains = presence(passes)
    rows = [dict(r, seen=seen[_key(r)], slots=len(opened[r["game_id"], r["group"]])) for r in rows if r["game_id"]]
    stamps = [r["recorded_at"] for r in passes]
    return dict(_view([dict(r, average=gains[_key(r)] / max(1, r["slots"])) for r in rows]), slots=len({_slot(s) for s in stamps}), last_pass=max(stamps, default=None))


def live(folder, nights, now):
    """What is known of the night under way and of the next ones; `evening` is the live version after the lock."""
    last, later, out = intuition._last(load(folder)), intuition._last(load(folder, "evening")), []
    for day, games in sorted(nights.items()):
        if max(games.values()) > now:
            passes, shut = _read(folder / f"passes_{day}.csv"), lock(games)
            before = [r for r in passes if parse_time(r["recorded_at"]) < shut]
            night = dict(_told(last.get(day, []), before), day=day, first=min(games.values()).isoformat(), lock=shut.isoformat())
            if len(before) < len(passes):
                coming = [r for r in later.get(day, []) if r["game_id"] and parse_time(r["tipoff"]) > now]
                night["evening"] = _told(coming, passes)
            out.append(night)
    return out


def _view(rows):
    if not rows:
        return {"picks": []}
    picks = [{k: r[k] for k in ("game_id", "subject_id", "group", "stat", "name", "team", "opponent", "tipoff", "side")} | {
        "line": float(r["line"]), "cost": float(r["cost"]), "chance": float(r["chance"]), "share": int(r["share"]), "seen": int(r["seen"]), "slots": int(r["slots"]), "average": round(r["average"], 4)}
        for r in rows]
    told = intuition.evening(picks, [p["share"] for p in picks])
    return {"picks": picks, "recorded_at": rows[0]["recorded_at"], **{k: round(told[k], 4) for k in ("mean", "ahead", "nothing", "bad", "good")}}


def report(folder, players, team_rows, now):
    """Judged by the same code and the same checkpoints as the five others."""
    rows = [r for day in intuition._last(load(folder)).values() for r in day if r["game_id"]]
    return dict(intuition.report(folder, players, team_rows, now, rows, (MOOD,)), version=VERSION)


def publish(folder, nights, players, team_rows, now):
    """site/ultimate.json: written by watch.py every half-hour and by run.py."""
    told = dict(report(folder, players, team_rows, now), live=live(folder, nights, now), generated_at=now.isoformat())
    (folder / "site").mkdir(exist_ok=True)
    (folder / "site" / "ultimate.json").write_text(json.dumps(told, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return told
