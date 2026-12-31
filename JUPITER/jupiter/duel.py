"""NEPTUNE and JUPITER on the same games, and DUO: one forecast made from both.

NEPTUNE is the steadier on the total, JUPITER on the margin, and their errors are not
quite the same: a mix is closer than either. DUO is written before tip-off in its own
ledger and judged there. It only reads NEPTUNE, LUNA and JUPITER: nothing comes back to them.

Weights fixed on 31.12.2026 from 335 replayed games (09.11 to 29.12.2026, see README).
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import timedelta
from statistics import NormalDist

from . import absences, ledger, odds, projection, teams as team_engine
from .facts import parse_time, team_code
from .markets import EASTERN
from .scoring import mean, summarize
from .stats import possessions
from .store import latest

MODEL_VERSION = "duo-1.0"
NEPTUNE_TOTAL, NEPTUNE_MARGIN = 0.5, 0.35  # the rest is JUPITER's share
MARGIN_DEVIATION = 14.3
CHECKPOINTS = (200, 400)        # recorded games; the verdict is read there only
MOVE = 0.3                      # points
MARKET_DEVIATION = 18.6         # used only to turn a price into an expected total
NIGHTS = 5
VOICES = ("neptune", "jupiter", "duo")
COLUMNS = ("game_id", "tipoff", "home", "away", "neptune_total", "neptune_margin", "neptune_pace", "jupiter_total", "jupiter_margin",
           "jupiter_pace", "jupiter_model", "total", "margin", "model_version")
NUMBERS = ("neptune_total", "neptune_margin", "jupiter_total", "jupiter_margin")


def _day(moment):
    return parse_time(moment).astimezone(EASTERN).date()


def mix(neptune, jupiter):
    """(total, margin of the home team) from two (total, margin)."""
    return (NEPTUNE_TOTAL * neptune[0] + (1 - NEPTUNE_TOTAL) * jupiter[0], NEPTUNE_MARGIN * neptune[1] + (1 - NEPTUNE_MARGIN) * jupiter[1])


def home_wins(margin):
    return 1 - NormalDist(margin, MARGIN_DEVIATION).cdf(0)


# ---------- the two voices ----------

def neptune_voices(data, before):
    """{game: NEPTUNE's last recorded forecast before `before(game, announced tip-off)`}. Read only."""
    file, out = data / "predictions_ledger.jsonl", {}
    if not file.exists():
        return out
    for line in file.read_text(encoding="utf-8").splitlines():
        row = json.loads(line) if line.strip() else {}
        if row.get("event_type") != "prediction" or row.get("projected_total") is None or row.get("expected_margin") is None:
            continue
        game = str(row["match_id"])
        limit = before(game, row["game_date"])
        if limit and parse_time(row["captured_at"]) < limit and (game not in out or row["captured_at"] >= out[game]["captured_at"]):
            out[game] = row
    return out


def jupiter_voice(sides, home, away):
    """(total, margin, model): 4.0 when both teams have it, else 2.0. `sides`: {(model, team): points}."""
    for model in (team_engine.MODEL_VERSION, projection.MODEL_VERSION):
        if (model, home) in sides and (model, away) in sides:
            h, a = float(sides[model, home]), float(sides[model, away])
            return h + a, odds.margin(h, a, model), model
    return None


class Pace:
    """JUPITER's expected pace, from the games finished before a day. Computed once per day."""

    def __init__(self, boxes):
        self.lines, self.known = team_engine.series(boxes)["pace"], {}

    def __call__(self, home, away, tipoff):
        day = _day(tipoff)
        if day not in self.known:
            lines = [line for line in self.lines if line[0].astimezone(EASTERN).date() < day]
            self.known[day] = team_engine.ratings(lines, parse_time(tipoff), team_engine.HALF_LIFE["points"]) if len(lines) >= team_engine.MIN_BOXES else None
        rating = self.known[day]
        if not rating:
            return None
        return (rating["mean"] * 2 + sum(rating[side][team] if team in rating[side] else 0 for side in ("attack", "defence") for team in (home, away))) / 2


# ---------- ledger ----------

def load(folder):
    rows = []
    for file in sorted(folder.glob("duo_*.csv")):
        with file.open(encoding="utf-8", newline="") as handle:
            rows += csv.DictReader(handle)
    return rows


def record(folder, data, rows, team_rows, now):
    """Write DUO for the coming games both engines have forecast. Appends only what is new or has moved."""
    sides, games = defaultdict(dict), {}
    for row in rows:
        if row["kind"] == "team":
            sides[row["game_id"]][row["model_version"], row["team"]] = row["points"]
            if row["is_home"]:
                games[row["game_id"]] = row["tipoff"], row["team"], row["opponent"]
    known = {row["game_id"]: row for row in load(folder)}
    voices = neptune_voices(data, lambda game, announced: now + timedelta(seconds=1) if game in games else None)
    pace = Pace([r for r in latest("teams", team_rows).values() if r["stage"] == "REGULAR"])
    lines = defaultdict(list)
    for game, (tipoff, home, away) in sorted(games.items()):
        if parse_time(tipoff) <= now:
            raise ValueError("DUO cannot speak after tip-off")
        said, own = voices.get(game), jupiter_voice(sides[game], home, away)
        if not said or not own or (team_code(said["home"]), team_code(said["away"])) != (home, away):
            continue
        theirs = float(said["projected_total"]), float(said["expected_margin"])
        total, margin = mix(theirs, own)
        speed = pace(home, away, tipoff)
        new = dict(zip(COLUMNS, (game, tipoff, home, away, *theirs, said.get("expected_pace") or "", round(own[0], 2), round(own[1], 2),
                                 "" if speed is None else round(speed, 2), own[2], round(total, 2), round(margin, 2), f"{MODEL_VERSION}+{said.get('model_version')}")))
        old = known.get(game)
        if not old or old["tipoff"] != tipoff or old["jupiter_model"] != own[2] or old["model_version"] != new["model_version"] or any(abs(float(old[k]) - new[k]) >= MOVE for k in NUMBERS):
            lines[folder / f"duo_{parse_time(tipoff):%Y-%m}.csv"].append([new[k] for k in COLUMNS] + [now.isoformat()])
    for file, fresh in lines.items():
        first = not file.exists()
        with file.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            if first:
                writer.writerow(COLUMNS + ("recorded_at",))
            writer.writerows(fresh)
    return sum(map(len, lines.values()))


# ---------- the comparison ----------

def market_line(row):
    """Total expected by the market when NEPTUNE spoke, or None."""
    line, price = row.get("market_line"), row.get("entry_price_over")
    if line is None:
        return None
    return float(line) + (MARKET_DEVIATION * NormalDist().inv_cdf(price) if price and 0.05 < price < 0.95 else 0)


def _gap(theirs, own):
    """JUPITER's total minus NEPTUNE's, split exactly between pace and points per possession."""
    (t1, p1), (t2, p2) = theirs, own
    if not p1 or not p2:
        return None
    pace = (p2 - p1) * (t1 / p1 + t2 / p2) / 2
    return {"pace": round(pace, 1), "efficiency": round(t2 - t1 - pace, 1)}


def _score(games):
    """Mean errors of every voice on the same games."""
    out = {"games": len(games)}
    for name in VOICES:
        out[name] = {"total": round(mean(abs(g[name][0] - g["real"][0]) for g in games), 2), "margin": round(mean(abs(g[name][1] - g["real"][1]) for g in games), 2),
                     "winners": sum((g[name][1] > 0) == (g["real"][1] > 0) for g in games),
                     "closest_total": sum(abs(g[name][0] - g["real"][0]) == min(abs(g[v][0] - g["real"][0]) for v in ("neptune", "jupiter")) for g in games)}
    lined = [g for g in games if g["line"] is not None and g["line"] != g["real"][0]]
    out["lined"] = len(lined)
    for name in VOICES:  # over or under the market line, like the real total
        out[name]["right"] = sum((g[name][0] > g["line"]) == (g["real"][0] > g["line"]) for g in lined)
    priced = [g for g in games if g["market"] is not None]
    if priced:
        out["market"] = {"games": len(priced), "total": round(mean(abs(g["market"] - g["real"][0]) for g in priced), 2)}
    return out


def _verdict(games):
    """DUO against each engine, on the games it really recorded before tip-off."""
    if not games:
        return {"games": 0, "against": {}, "checkpoints": {str(n): "WAITING" for n in CHECKPOINTS}}

    def against(rows):
        errors = defaultdict(dict)
        for g in rows:
            for rival in ("neptune", "jupiter"):
                for place, what in enumerate(("total", "margin")):
                    errors[f"{what}_{rival}"][g["id"]] = [(abs(g["duo"][place] - g["real"][place]), abs(g[rival][place] - g["real"][place]))]
        return summarize(errors, names=("duo", "rival"))

    def status(n):
        if len(games) < n:
            return "WAITING"
        found = against(sorted(games, key=lambda g: (g["tipoff"], g["id"]))[:n])
        proven = [what for what in ("total", "margin") if all(found[f"{what}_{rival}"]["difference_95"][1] < 0 for rival in ("neptune", "jupiter"))]
        return "BETTER: " + ", ".join(proven) if proven else "NOT PROVEN"

    return {"games": len(games), "against": against(games), "checkpoints": {str(n): status(n) for n in CHECKPOINTS}}


def _luna(rows, facts, starts):
    """{day: what the announced absences brought}: players' points with (3.0) and without (2.0) LUNA, and announcements kept."""
    chosen = {model: ledger.official([r for r in rows if r["model_version"] == model and r["kind"] == "player"], starts)
              for model in (projection.MODEL_VERSION, absences.MODEL_VERSION)}
    out = defaultdict(lambda: {"without": [], "with": [], "out": [0, 0], "missed": 0})
    for key, row in chosen[projection.MODEL_VERSION].items():
        fact = facts.get((key[0], key[2]))
        if not fact or float(row["average_minutes"]) < ledger.MIN_SCORED_MINUTES:
            continue
        cell, played = out[_day(starts[key[0]]).isoformat()], fact["status"] == "PLAYED"
        if row["listed"] == "Out":
            cell["out"][0] += not played
            cell["out"][1] += 1
        elif not played:
            cell["missed"] += 1
        other = chosen[absences.MODEL_VERSION].get(key)
        if played and other:
            cell["without"].append(abs(float(row["points"]) - fact["stats"]["points"]))
            cell["with"].append(abs(float(other["points"]) - fact["stats"]["points"]))
    return {day: {"players": len(c["with"]), "without": round(mean(c["without"]), 2) if c["without"] else None,
                  "with": round(mean(c["with"]), 2) if c["with"] else None, "out_right": c["out"][0], "out": c["out"][1], "missed": c["missed"]}
            for day, c in out.items()}


def build(folder, data, players, team_rows, now):
    """Everything the page needs: the last nights, the record since the start, and the coming games."""
    seen = {key: row for key, row in latest("teams", team_rows).items() if row["stage"] == "REGULAR"}
    starts = {game: row["tipoff"] for (game, _), row in seen.items()}
    homes = {game: (row["team"], row["opponent"]) for (game, _), row in seen.items() if row["is_home"] and (game, row["opponent"]) in seen}
    rows = ledger.load(folder)
    sides = defaultdict(dict)
    for model in (projection.MODEL_VERSION, team_engine.MODEL_VERSION):
        for (game, kind, team), row in ledger.official([r for r in rows if r["model_version"] == model and r["kind"] == "team"], starts).items():
            sides[game][model, team] = row["points"]
    voices = neptune_voices(data, lambda game, announced: parse_time(starts.get(game, announced)))
    written, coming = {}, {}
    for row in load(folder):
        if row["game_id"] in starts:
            if parse_time(row["recorded_at"]) < parse_time(starts[row["game_id"]]):
                written[row["game_id"]] = row
        elif parse_time(row["tipoff"]) > now:
            coming[row["game_id"]] = row
    pace, games = Pace(list(seen.values())), []
    for game in sorted(homes, key=lambda g: (starts[g], g)):
        home, away = homes[game]
        kept = written.get(game)
        if kept:  # Exactly what was compared that evening.
            theirs, own = ((float(kept[f"{name}_total"]), float(kept[f"{name}_margin"])) for name in ("neptune", "jupiter"))
            speeds = [float(kept[k]) if kept[k] else None for k in ("neptune_pace", "jupiter_pace")]
            both = float(kept["total"]), float(kept["margin"])
        else:
            said, found = voices.get(game), jupiter_voice(sides[game], home, away) if game in sides else None
            if not said or not found:
                continue
            theirs, own = (float(said["projected_total"]), float(said["expected_margin"])), found[:2]
            speeds, both = [said.get("expected_pace"), pace(home, away, starts[game])], mix((float(said["projected_total"]), float(said["expected_margin"])), found)
        points = [seen[game, team]["totals"]["points"] for team in (home, away)]
        plays = [possessions(seen[game, team]["totals"]) for team in (home, away)]
        games.append({"id": game, "tipoff": starts[game], "day": _day(starts[game]).isoformat(), "home": home, "away": away, "score": points, "recorded": bool(kept), "mix": kept["model_version"] if kept else None,
                      "real": (sum(points), points[0] - points[1]), "neptune": theirs, "jupiter": own, "duo": both,
                      "market": market_line(voices[game]) if game in voices else None, "line": voices.get(game, {}).get("market_line"),
                      "pace": [*speeds, sum(plays) / 2 if all(plays) else None], "gap": _gap((theirs[0], speeds[0]), (own[0], speeds[1]))})
    # A new version of NEPTUNE makes another DUO: its verdict starts again.
    latest_mix = max((r for r in load(folder)), key=lambda r: r["recorded_at"], default={}).get("model_version", MODEL_VERSION)
    luna = _luna(rows, latest("players", players), starts)
    nights = []
    for day in sorted({g["day"] for g in games})[-NIGHTS:][::-1]:
        tonight = [g for g in games if g["day"] == day]
        nights.append({"day": day, "score": _score(tonight), "luna": luna.get(day), "games": [_plain(g) for g in tonight]})
    ahead = [{"id": r["game_id"], "tipoff": r["tipoff"], "home": r["home"], "away": r["away"], "home_wins": round(home_wins(float(r["margin"])), 3),
              **{name: [round(float(r[f"{name}_total"]), 1), round(float(r[f"{name}_margin"]), 1)] for name in ("neptune", "jupiter")},
              "duo": [round(float(r["total"]), 1), round(float(r["margin"]), 1)]} for r in sorted(coming.values(), key=lambda r: (r["tipoff"], r["game_id"]))]
    return {"generated_at": now.isoformat(), "model": MODEL_VERSION, "weights": {"total": NEPTUNE_TOTAL, "margin": NEPTUNE_MARGIN},
            "nights": nights, "all": _score(games) if games else None, "verdict": _verdict([g for g in games if g["mix"] == latest_mix]), "coming": ahead}


def _plain(game):
    def short(value):
        return None if value is None else [short(v) for v in value] if isinstance(value, (list, tuple)) else round(value, 1)

    return {k: short(v) if k in (*VOICES, "real", "market", "pace") else v for k, v in game.items() if k not in ("tipoff", "day")}
