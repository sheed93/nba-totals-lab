"""COACH OF VENUS: game totals and team totals only, one pick per game.

VENUS has two memories: the long one (every game, opponents, absences) and the form (last
five games). Its chance is used where the archive was good: both memories on the same side
of the market, and a moderate gap. On 341 games of 2026-27 that made 110 games, 64.5 % right;
memories apart: 49 %; gap of 8 points of chance or more: 42 %. The rule was found on those very
games, so it is only on trial: the live record decides (see README).

Same principle as JUPITER's COACH: market price + share x gap, and a positive margin at the price
really payable. Prices and JUPITER's opinion come from JUPITER's own pass: nothing is fetched here.
Paper only. Every line is written before the game and never modified.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import timedelta
from statistics import NormalDist

from jupiter import coach as tools, duel, intuition, markets
from jupiter.coach import KEY, _day
from jupiter.facts import parse_time, team_code

VERSION = "venus-coach-1.0"
# Measured on 2,152 games of 2024-25 and 2025-26 replayed by engine/venus.py, checked on 2026-27.
TOTAL_DEVIATION, TEAM_DEVIATION = 18.3, 11.67
MARGIN_SHIFT, MARGIN_SLOPE = -0.17, 1.098
MODERATE = 0.08                 # beyond this gap the market knew something VENUS did not
SIGNALS = ("agree", "apart", "far")
# Starting share of a gap. Team totals have no price archive: a smaller share, on trust only.
PRIOR = {("total", "agree"): 0.6, ("team", "agree"): 0.4}
PATIENCE = 1.5                  # worth about 600 lines with a 5-point gap: a few lucky nights must not move it
CHECKPOINTS = (100, 200)        # settled choices; fixed on 02.01.2027 before the first one
NUMBERS = ("line", "bid", "ask", "cost", "market", "venus", "memory", "form", "jupiter", "coach", "edge", "weight", "luna", "liquidity")
COLUMNS = ("list", "group", *KEY, "name", "team", "opponent", "tipoff", "side", "signal", *NUMBERS, "version")


# ---------- VENUS's opinion ----------

def split(total, margin):
    """(home points, away points) from a total and VENUS's raw margin."""
    lead = MARGIN_SHIFT + MARGIN_SLOPE * margin
    return (total + lead) / 2, (total - lead) / 2


def voices(data, now, current=None):
    """{game: last forecast of VENUS with both memories} for the games not started. `current`: what learn.py keeps today."""
    from . import learn
    current, out = current or {"recipe": "current", "deviation": TOTAL_DEVIATION}, {}
    for game, row in duel.neptune_voices(data, lambda _, announced: now + timedelta(seconds=1) if parse_time(announced) > now else None).items():
        if row.get("memory_total") is not None and row.get("challenger_total") is not None:
            out[game] = {"home": team_code(row["home"]), "away": team_code(row["away"]), "total": learn.mix(float(row["memory_total"]), float(row["challenger_total"]), float(row.get("luna_effect") or 0), current["recipe"]),
                         "wide": current["deviation"] / TOTAL_DEVIATION, "memory": float(row["memory_total"]),
                         "form": float(row["challenger_total"]), "margin": float(row["expected_margin"]), "luna": float(row.get("luna_effect") or 0)}
    return out


def chance(voice, view, group, subject, line):
    """VENUS's chance to finish above the line, seen by `view`: total, memory or form."""
    wide = voice.get("wide", 1.0)
    if group == "total":
        return 1 - NormalDist(voice[view], wide * TOTAL_DEVIATION).cdf(line)
    home, away = split(voice[view], voice["margin"])
    return 1 - NormalDist(home if subject == voice["home"] else away, wide * TEAM_DEVIATION).cdf(line)


def signal(market, whole, memory, form):
    if abs(whole - market) >= MODERATE:
        return "far"
    return "agree" if (memory > market) == (form > market) == (whole > market) else "apart"


def judge(item, voice, learned):
    """One priced line with VENUS's view, COACH's chance and margin. `item` was read by JUPITER."""
    group, line = item["group"], float(item["line"])
    middle = (item["bid"] + item["ask"]) / 2
    whole, memory, form = (chance(voice, view, group, item["subject_id"], line) for view in ("total", "memory", "form"))
    side, kind = "over" if whole > middle else "under", signal(middle, whole, memory, form)
    weight = learned[group, kind]["weight"]
    price = markets.cost(item["ask"] if side == "over" else 1 - item["bid"])
    gap = max(-tools.MAX_GAP, min(tools.MAX_GAP, whole - middle))
    final = middle + weight * gap
    mine = final if side == "over" else 1 - final
    return {k: item[k] for k in ("group", *KEY, "name", "team", "opponent", "tipoff", "line", "bid", "ask", "liquidity")} | {
        "side": side, "signal": kind, "market": middle, "cost": price, "venus": whole, "memory": memory, "form": form, "jupiter": item.get("jupiter"),
        "coach": final, "weight": weight, "edge": mine - price, "raw": (whole if side == "over" else 1 - whole) - price, "luna": voice["luna"]}


def read(items, said, learned):
    """JUPITER's lines on totals and team points, judged by VENUS."""
    return [judge(i, said[i["game_id"]], learned) for i in items
            if i["game_id"] in said and (i["group"] == "total" or i["group"] == "team" and i["stat"] == "points")]


# ---------- experience ----------

def load(folder):
    rows = []
    for file in sorted(folder.glob("coach_*.csv")):
        with file.open(encoding="utf-8", newline="") as handle:
            rows += csv.DictReader(handle)
    return rows


def experience(settled):
    """{(group, signal): weight and live record}. The first line of each subject counts, once."""
    first = {}
    for row, won, _ in sorted(settled, key=lambda s: s[0]["recorded_at"]):
        if won is not None:
            first.setdefault(tuple(row[k] for k in KEY), (row, won))
    out = {}
    for group in ("total", "team"):
        for kind in SIGNALS:
            prior, top, bottom, cases = PRIOR.get((group, kind), 0.0), 0.0, 0.0, []
            for row, won in first.values():
                if (row["group"], row["signal"]) == (group, kind):
                    price = float(row["market"]) if row["side"] == "over" else 1 - float(row["market"])
                    gap = min(tools.MAX_GAP, abs(float(row["venus"]) - float(row["market"])))
                    top, bottom = top + gap * (won - price), bottom + gap * gap
                    cases.append(won)
            out[group, kind] = {"weight": round(min(1.0, max(0.0, (PATIENCE * prior + top) / (PATIENCE + bottom))), 3), "prior": prior,
                                "lines": len(cases), "won": sum(cases)}
    return out


# ---------- decision ----------

def usable(items):
    return [i for i in items if tools.PRICE_RANGE[0] <= i["market"] <= tools.PRICE_RANGE[1]]


def one_per_game(items, worth):
    """The best line of each game: a total and its two teams tell nearly the same story."""
    best = {}
    for item in usable(items):
        if item["edge"] > 0 and (item["game_id"] not in best or worth(item) > worth(best[item["game_id"]])):
            best[item["game_id"]] = item
    return list(best.values())


def _kelly(item):
    return item["edge"] / (1 - item["cost"])


def _gain(item):
    return item["edge"] / item["cost"]


def pool(items, worth=None):
    """What the intuitions may use."""
    return intuition.pool(one_per_game(items, _gain if worth else _kelly), worth)


def record(folder, items, now):
    """One choice per game at most, and one reference line per subject to learn from. Written once."""
    known = load(folder)
    chosen, seen, lines = {r["game_id"] for r in known if r["list"] == "CHOICE"}, {tuple(r[k] for k in KEY) for r in known if r["list"] == "SEEN"}, []
    main = {}
    for item in usable(items):
        if parse_time(item["tipoff"]) <= now:
            raise ValueError("COACH cannot speak after tip-off")
        key = tuple(item[k] for k in KEY)
        if key not in seen and (key not in main or abs(item["market"] - 0.5) < abs(main[key]["market"] - 0.5)):
            main[key] = item
    lines += [("CHOICE", i) for i in one_per_game(items, _kelly) if i["game_id"] not in chosen] + [("SEEN", i) for i in main.values()]
    for kind, item in lines:
        file = folder / f"coach_{_day(item['tipoff'])}.csv"
        new = not file.exists()
        with file.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            if new:
                writer.writerow(COLUMNS + ("recorded_at",))
            row = dict(item, list=kind, version=VERSION)
            writer.writerow(["" if row.get(k) is None else round(row[k], 4) if isinstance(row[k], float) else row[k] for k in COLUMNS] + [now.isoformat()])
    return {kind: sum(k == kind for k, _ in lines) for kind in ("CHOICE", "SEEN")}


def board(items):
    """Best line of each subject: what experience supports first, then the widest gaps."""
    best = {}
    for item in usable(items):
        key = tuple(item[k] for k in KEY)
        rank = item["edge"] > 0, item["edge"] if item["edge"] > 0 else -abs(item["market"] - 0.5)  # otherwise the most balanced line
        if key not in best or rank > best[key][0]:
            best[key] = rank, item
    return [{k: round(v, 4) if isinstance(v, float) else v for k, v in dict(i, backed=i["edge"] > 0).items()}
            for _, i in sorted(best.values(), key=lambda b: (-b[1]["edge"], b[1]["game_id"], b[1]["subject_id"]))]


# ---------- record of results ----------

def report(folder, players, team_rows, now):
    settled = tools.settle(load(folder), players, team_rows)
    done = sorted((s for s in settled if s[0]["list"] == "CHOICE" and s[1] is not None), key=lambda s: (s[0]["tipoff"], s[0]["game_id"]))
    ended, lines, checks = {(s[0]["list"], *(s[0][k] for k in KEY)): s for s in settled}, [], {}
    for size in CHECKPOINTS:
        part = tools._score(done[:size]) if len(done) >= size else None
        checks[str(size)] = {"status": "WAITING", "left": size - len(done)} if not part else {"status": "SHOWN" if part["gain_95"][0] > 0 else "NOT_SHOWN"}
    for row in load(folder):
        if row["list"] == "CHOICE" and parse_time(row["tipoff"]) >= now - timedelta(days=5):
            end = ended.get(("CHOICE", *(row[k] for k in KEY)))
            lines.append({k: (float(row[k]) if row[k] != "" else None) if k in NUMBERS else row[k] for k in COLUMNS if k != "version"} | {
                "recorded_at": row["recorded_at"], "day": _day(row["tipoff"]), "result": None if not end else "VOID" if end[1] is None else "WON" if end[1] else "LOST",
                "actual": end[2] if end else None})
    return {"version": VERSION, "generated_at": now.isoformat(), "lines": lines, "score": tools._score(done), "checkpoints": checks,
            "experience": [dict(value, group=key[0], signal=key[1]) for key, value in experience(settled).items()]}
