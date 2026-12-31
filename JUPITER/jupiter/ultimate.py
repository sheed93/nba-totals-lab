"""THE ULTIMATE INTUITION, on trial: the picks that came back all day and are still good at the last price.

watch.py looks every five minutes, from the end of a night until one hour before the first game
of the next one. Each pass is written down. A pick is kept when it was in COACH's pool in at least
half of the passes in which its game had prices, over two hours at least, and when it still has a
positive margin at the last pass. Its chance and its price are the latest ones: they know the most.

A hundred passes are not a hundred opinions: same model, nearly the same data. Coming back often
removes accidents, it proves nothing. That is why this one is judged beside the five others and
never changes them. Locked one hour before the first game of the night, then never modified.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import timedelta

from . import coach, intuition, markets
from .coach import _day
from .facts import parse_time

VERSION = "ultimate-1.1"
MOOD = "ultimate"
LOCK = timedelta(hours=1)       # before the first game of the night
NIGHT = timedelta(hours=3)      # a game is over by then: the next night can start
AHEAD = timedelta(hours=36)     # as far as the ledger looks
SLOT = 5 * 60                   # seconds: two jobs passing together count once, the last one speaks
MIN_SLOTS, MIN_SPAN = 4, timedelta(hours=2)  # before anything is said about a game
OFTEN = 0.5                     # part of the passes in which a pick must be there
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


def load(folder):
    return [row for file in sorted(folder.glob("ultimate_*.csv")) for row in _read(file)]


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
    return min(games.values()) - LOCK


def open_nights(nights, now, early=False):
    """Nights to watch now: not locked, and the games of the nights before are over (unless `early`)."""
    out = []
    for day, games in sorted(nights.items()):
        before = [t for other, tips in nights.items() if other < day for t in tips.values()]
        if now < lock(games) and (early or not before or max(before) + NIGHT <= now):
            out.append(day)
    return out


# ---------- one pass ----------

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


def look(items, nights, now, early=False):
    """({night: pool}, {night: lines of this pass}) for the nights being watched."""
    pools, lines, stamp = {}, {}, now.isoformat()
    for day in open_nights(nights, now, early):
        mine = [i for i in items if _day(i["tipoff"]) == day and i["group"] in GROUPS]
        if mine:
            pools[day] = intuition.pool(mine)
            lines[day] = [dict(p, recorded_at=stamp) for p in pools[day]] + [
                {"game_id": game, "group": group, "recorded_at": stamp} for game, group in sorted({(i["game_id"], i["group"]) for i in mine})]
    return pools, lines


# ---------- the choice ----------

def _slot(stamp):
    return int(parse_time(stamp).timestamp() // SLOT)


def presence(passes):
    """{pick: passes with it}, {(game, group): slots with prices}."""
    last = {}
    for row in passes:
        slot = _slot(row["recorded_at"])
        last[slot] = max(last.get(slot, ""), row["recorded_at"])
    kept, seen, opened = set(last.values()), defaultdict(int), defaultdict(set)
    for row in passes:
        if row["recorded_at"] in kept:
            if row["subject_id"]:
                seen[_key(row)] += 1
            else:
                opened[row["game_id"], row["group"]].add(_slot(row["recorded_at"]))
    return seen, opened


def choose(picks, passes):
    """The picks of now that came back often enough, with their shares. Empty when nothing deserves it."""
    seen, opened = presence(passes)
    kept = []
    for pick in picks:
        there, slots = seen[_key(pick)], opened[pick["game_id"], pick["group"]]
        if len(slots) >= MIN_SLOTS and (max(slots) - min(slots)) * SLOT >= MIN_SPAN.total_seconds() and there / len(slots) >= OFTEN:
            kept.append(dict(pick, seen=there, slots=len(slots)))

    def weight(pick):
        return intuition.kelly(pick) * pick["seen"] / pick["slots"]
    kept = sorted(kept, key=lambda p: (-weight(p), _key(p)))[:MAX_PICKS]
    while kept:
        shares = intuition.share([weight(p) for p in kept])
        if shares:
            return [dict(p, share=s) for p, s in zip(kept, shares)]
        kept.pop()  # The last one is worth less than 1 %.
    return []


def save(folder, pools, lines, now):
    """Append the passes, then the choice when it moved. `now`: time of the last pass, always before the lock."""
    last, written = intuition._last(load(folder)), 0
    for day, rows in lines.items():
        _append(folder / f"passes_{day}.csv", PASS, rows)
    for day, pool in pools.items():
        rows = [dict(p, day=day, mood=MOOD, version=VERSION, recorded_at=now.isoformat()) for p in choose(pool, _read(folder / f"passes_{day}.csv"))]
        if intuition._moved([r for r in last.get(day, []) if r["game_id"]], rows):
            # Nothing left worth keeping: an empty line takes the former version back.
            fresh = rows or [{"day": day, "mood": MOOD, "share": 0, "version": VERSION, "recorded_at": now.isoformat()}]
            _append(folder / f"ultimate_{day[:7]}.csv", COLUMNS, fresh)
            written += len(fresh)
    return written


# ---------- the site and the e-mail ----------

def live(folder, nights, now):
    """What is known of the night under way and of the next ones."""
    last, out = intuition._last(load(folder)), []
    for day, games in sorted(nights.items()):
        if max(games.values()) > now:
            passes = _read(folder / f"passes_{day}.csv")
            stamps, (seen, opened) = [r["recorded_at"] for r in passes], presence(passes)
            # The choice is written again only when it moves: its counts are read from the passes.
            rows = [dict(r, seen=seen[_key(r)], slots=len(opened[r["game_id"], r["group"]])) for r in last.get(day, []) if r["game_id"]]
            out.append(dict(_view(rows), day=day, first=min(games.values()).isoformat(), lock=lock(games).isoformat(),
                            slots=len({_slot(s) for s in stamps}), last_pass=max(stamps, default=None)))
    return out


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


def publish(folder, nights, players, team_rows, now):
    """site/ultimate.json: written by watch.py every half-hour and by run.py."""
    told = dict(report(folder, players, team_rows, now), live=live(folder, nights, now), generated_at=now.isoformat())
    (folder / "site").mkdir(exist_ok=True)
    (folder / "site" / "ultimate.json").write_text(json.dumps(told, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return told
