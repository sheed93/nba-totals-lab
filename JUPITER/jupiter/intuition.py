"""THE INTUITIONS OF COACH: five ways to share one sum between his picks, from the calmest to the boldest.

Every pick comes from COACH and has a positive margin at the price really payable. What
changes is how many picks are taken, which ones, and how much goes on each. All shares
are whole percents of any sum and add up to 100.

A fictional example, never an order nor an advice. Each night is written before its first
game; the last version written before that moment is the one judged. Nothing is ever modified.
"""
from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from datetime import timedelta

from .coach import PER_GAME, PER_STAT, PRICE_RANGE, _day, settle
from .facts import parse_time

VERSION = "intuition-1.0"
MOODS = ("calm", "steady", "balanced", "attack", "bold")  # the order of the site
MAX_BETS, MAX_POOL, MAX_SHARE = 10, 20, 50
ENOUGH = 0.95                   # the balanced one: smallest pack that keeps 95 % of the best gain / risk
APART = 15                      # two intuitions differ by at least 15 % of the sum
CHECKPOINTS = (50, 100)         # judged nights; fixed on 31.12.2026 before the first one
COLUMNS = ("day", "mood", "share", "game_id", "subject_id", "group", "stat", "name", "team", "opponent", "tipoff", "line", "side", "cost", "chance",
           "version", "recorded_at")


# ---------- the picks ----------

def pool(items, worth=None):
    """The picks supported by experience, best first (largest Kelly share, unless `worth` says otherwise), within the limits of COACH."""
    worth = worth or kelly
    out, people, games, stats = [], set(), Counter(), Counter()
    ready = []
    for item in items:
        if item["edge"] > 0 and PRICE_RANGE[0] <= item["market"] <= PRICE_RANGE[1]:
            chance = item["cost"] + item["edge"]
            ready.append(dict({k: item[k] for k in ("game_id", "subject_id", "group", "stat", "name", "team", "opponent", "tipoff", "line", "side")},
                              cost=round(item["cost"], 4), chance=round(chance, 4)))
    for pick in sorted(ready, key=lambda p: (-worth(p), p["game_id"], p["subject_id"], p["stat"], p["line"])):
        person = pick["game_id"], pick["subject_id"]
        if kelly(pick) <= 0 or len(out) >= MAX_POOL or person in people or games[pick["game_id"]] >= PER_GAME or stats[pick["stat"]] >= PER_STAT:
            continue
        out.append(pick)
        people.add(person)
        games[pick["game_id"]] += 1
        stats[pick["stat"]] += 1
    return out


def kelly(pick):
    return (pick["chance"] - pick["cost"]) / (1 - pick["cost"])


# ---------- one pack ----------

def share(weights):
    """Whole percents that add up to 100, none above MAX_SHARE when there are two picks or more. None when impossible."""
    limit = 100 if len(weights) == 1 else MAX_SHARE
    parts, free = [0.0] * len(weights), set(range(len(weights)))
    left = 100.0
    while free:
        total = sum(weights[i] for i in free)
        over = {i for i in free if weights[i] / total * left > limit + 1e-9}
        for i in over or free:
            parts[i] = limit if over else weights[i] / total * left
        if not over:
            break
        free -= over
        left = 100.0 - limit * (len(weights) - len(free))
    whole = [math.floor(p + 1e-9) for p in parts]
    for i in sorted(range(len(parts)), key=lambda i: (whole[i] - parts[i], i))[:100 - sum(whole)]:
        whole[i] += 1
    return whole if min(whole) >= 1 else None


def evening(picks, shares):
    """What a night can bring, in percent of the sum, as if the picks were independent."""
    nights = {0: 1.0}  # tenths of a percent given back: chance
    for pick, part in zip(picks, shares):
        won, following = round(part / pick["cost"] * 10), defaultdict(float)
        for back, chance in nights.items():
            following[back + won] += chance * pick["chance"]
            following[back] += chance * (1 - pick["chance"])
        nights = following
    ordered = sorted(nights.items())

    def tail(side):
        seen = 0.0
        for back, chance in side:
            seen += chance
            if seen >= 0.1 - 1e-12:
                return back / 10 - 100
    return {"mean": sum(s * (p["chance"] / p["cost"] - 1) for p, s in zip(picks, shares)),
            "risk": math.sqrt(sum(s * s * p["chance"] * (1 - p["chance"]) / p["cost"] ** 2 for p, s in zip(picks, shares))),
            "ahead": sum(c for back, c in ordered if back > 1000), "nothing": nights[0], "bad": tail(ordered), "good": tail(reversed(ordered))}


# ---------- the five ----------

def _candidates(picks):
    """Many sensible packs: the best n picks by four criteria, shared in three ways."""
    ways = {"kelly": kelly, "equal": lambda p: 1.0, "safe": lambda p: p["chance"] ** 2}
    orders = {"chance": lambda p: -p["chance"], "kelly": lambda p: -kelly(p), "return": lambda p: 1 - p["chance"] / p["cost"], "price": lambda p: p["cost"]}
    fewest, seen = min(3, len(picks)), {}
    for order in orders.values():
        ranked = sorted(range(len(picks)), key=lambda i: (order(picks[i]), i))
        for size in range(fewest, min(MAX_BETS, len(picks)) + 1):
            chosen = sorted(ranked[:size])
            for way in ways.values():
                shares = share([way(picks[i]) for i in chosen])
                if shares:
                    seen.setdefault((tuple(chosen), tuple(shares)), None)
    return [dict(evening([picks[i] for i in chosen], shares), chosen=dict(zip(chosen, shares))) for chosen, shares in seen]


def _balanced(picks):
    """The smallest pack, by Kelly shares, that keeps 95 % of the best gain for its risk."""
    packs = []
    for size in range(1, min(MAX_BETS, len(picks)) + 1):
        shares = share([kelly(p) for p in picks[:size]])
        if shares:
            packs.append(dict(evening(picks[:size], shares), chosen=dict(enumerate(shares))))
    best = max(p["mean"] / p["risk"] for p in packs)
    curve = [round(p["mean"] / p["risk"] / best, 3) for p in packs]
    return dict(next(p for p in packs if p["mean"] / p["risk"] >= ENOUGH * best), curve=curve)


# Chosen in this order, each away from the ones before. Only the bold one may often lose everything.
GOALS = {"calm": lambda p: (p["bad"], p["ahead"], p["mean"]),                         # loses the least on a bad night
         "steady": lambda p: (p["nothing"] < 0.1, p["ahead"], p["bad"], p["mean"]),   # ends ahead the most often
         "attack": lambda p: (p["nothing"] < 0.1, p["mean"], p["ahead"]),             # best mean gain
         "bold": lambda p: (p["nothing"] < 0.3, p["good"], p["mean"])}                # wins the most on a good night


def apart(a, b):
    return sum(abs(a.get(i, 0) - b.get(i, 0)) for i in set(a) | set(b)) / 2


def propose(picks):
    """Up to five intuitions that really differ. Fewer when there are too few picks: nothing is invented."""
    if not picks:
        return []
    packs, kept = _candidates(picks), {"balanced": _balanced(picks)}
    for mood, goal in GOALS.items():
        free = [p for p in packs if all(apart(p["chosen"], k["chosen"]) >= APART for k in kept.values())]
        if free:
            kept[mood] = max(free, key=goal)
    return [{"mood": mood, **{k: round(kept[mood][k], 4) for k in ("mean", "risk", "ahead", "nothing", "bad", "good")},
             **({"curve": kept[mood]["curve"], "of": len(picks)} if mood == "balanced" else {}),
             "picks": [dict(picks[i], share=s) for i, s in sorted(kept[mood]["chosen"].items(), key=lambda c: (-c[1], c[0]))]}
            for mood in MOODS if mood in kept]


# ---------- the record ----------

def load(folder):
    rows = []
    for file in sorted(folder.glob("intuitions_*.csv")):
        with file.open(encoding="utf-8", newline="") as handle:
            rows += csv.DictReader(handle)
    return rows


def _moved(old, new):
    """A new version is written when a pick changes, a share by 5 points or a price by 2 cents."""
    def view(rows):
        return {(r["mood"], r["game_id"], r["subject_id"], r["stat"], float(r["line"]), r["side"]): (float(r["share"]), float(r["cost"])) for r in rows}
    old, new = view(old), view(new)
    return set(old) != set(new) or any(abs(old[k][0] - new[k][0]) >= 5 or abs(old[k][1] - new[k][1]) >= 0.02 - 1e-9 for k in new)


def _last(rows):
    """{day: rows of its last version}"""
    stamps, out = {}, defaultdict(list)
    for row in rows:
        stamps[row["day"]] = max(stamps.get(row["day"], ""), row["recorded_at"])
    for row in rows:
        if row["recorded_at"] == stamps[row["day"]]:
            out[row["day"]].append(row)
    return out


def speak(folder, items, known, now):
    """The five intuitions of each coming night. A night is written until its first game with a price starts.

    `items` are the lines COACH has just judged, `known` everything he has recorded so far.
    """
    days, starts, last, live, written = defaultdict(list), defaultdict(list), _last(load(folder)), [], 0
    for item in items:
        if parse_time(item["tipoff"]) > now:
            days[_day(item["tipoff"])].append(item)
    for row in [*items, *known]:
        starts[_day(row["tipoff"])].append(parse_time(row["tipoff"]))
    for day in sorted(days):
        found = propose(pool(days[day]))
        if not found:
            continue
        open_ = min(starts[day]) > now
        live.append({"day": day, "open": open_, "moods": found})
        rows = [dict(pick, day=day, mood=mood["mood"], version=VERSION, recorded_at=now.isoformat()) for mood in found for pick in mood["picks"]]
        if open_ and _moved(last.get(day, []), rows):
            file = folder / f"intuitions_{day[:7]}.csv"
            new = not file.exists()
            with file.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, COLUMNS, lineterminator="\n")
                if new:
                    writer.writeheader()
                writer.writerows(rows)
            written += len(rows)
    return {"live": live, "generated_at": now.isoformat()}, written


# ---------- the judgment ----------

def _summary(nights):
    """How one intuition did, the same sum played every night."""
    gains = [n["gain"] for n in nights]
    if not gains:
        return None
    size, mean = len(gains), sum(gains) / len(gains)
    wide = 1.96 * math.sqrt(sum((g - mean) ** 2 for g in gains) / (size - 1) / size) if size > 1 else None
    return {"nights": size, "ahead": sum(g > 0 for g in gains), "mean": round(mean, 2), "total": round(sum(gains), 1), "best": max(gains), "worst": min(gains),
            "won": sum(n["won"] for n in nights), "bets": sum(n["bets"] for n in nights),
            "told_mean": round(sum(n["told_mean"] for n in nights) / size, 2), "told_ahead": round(sum(n["told_ahead"] for n in nights) / size, 4),
            "gain_95": None if wide is None else [round(mean - wide, 2), round(mean + wide, 2)]}


def report(folder, players, team_rows, now, recorded=None, names=MOODS):
    """Every night with its result, and the record of each intuition. A bet that is cancelled gives its share back."""
    nights = []
    for day, rows in sorted(_last(load(folder) if recorded is None else recorded).items()):
        ended = {id(row): (won, value) for row, won, value in settle(rows, players, team_rows)}
        moods = {}
        for mood in names:
            mine = [r for r in rows if r["mood"] == mood]
            if not mine:
                continue
            picks, gain, waiting = [], 0.0, False
            for row in mine:
                won, value = ended.get(id(row), (None, None))
                over = id(row) in ended or parse_time(row["tipoff"]) < now - timedelta(days=3)  # postponed: nobody can judge it
                waiting = waiting or not over
                part = float(row["share"])
                gain += 0 if won is None else part * (won / float(row["cost"]) - 1)
                picks.append({k: row[k] for k in ("game_id", "subject_id", "group", "stat", "name", "team", "opponent", "tipoff", "side")} | {
                    "line": float(row["line"]), "cost": float(row["cost"]), "chance": float(row["chance"]), "share": int(row["share"]),
                    "result": None if not over else "VOID" if won is None else "WON" if won else "LOST", "actual": value})
            told = evening(picks, [p["share"] for p in picks])
            judged = [p for p in picks if p["result"] in ("WON", "LOST")]
            moods[mood] = {"gain": None if waiting else round(gain, 1), "won": sum(p["result"] == "WON" for p in judged), "bets": len(judged),
                           "told_mean": round(told["mean"], 2), "told_ahead": round(told["ahead"], 4), "picks": picks}
        nights.append({"day": day, "recorded_at": rows[0]["recorded_at"], "moods": moods})
    score, checks = {}, {}
    for mood in names:
        done = [n["moods"][mood] for n in nights if mood in n["moods"] and n["moods"][mood]["gain"] is not None and n["moods"][mood]["bets"]]
        score[mood], checks[mood] = _summary(done), {}
        for size in CHECKPOINTS:
            part = _summary(done[:size]) if len(done) >= size else None
            checks[mood][str(size)] = {"status": "WAITING", "left": size - len(done)} if not part else {"status": "SHOWN" if part["gain_95"][0] > 0 else "NOT_SHOWN"}
    for night in nights[:-3]:  # The picks of older nights stay in the files, not on the site.
        for mood in night["moods"].values():
            mood.pop("picks")
    return {"version": VERSION, "nights": nights, "score": score, "checkpoints": checks}
