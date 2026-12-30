"""Compact files for the JUPITER site, in data/jupiter/site.

index.json: the list of games and the state of the project. day_<0-6>.json: every
detail of the games of one US day, one file per weekday, rewritten a week later.
Everything comes from the ledgers: nothing is computed for the site alone.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import timedelta

from . import absences, ledger, markets, odds, projection
from .facts import parse_time
from .markets import EASTERN
from .store import latest, load

BEFORE, AFTER = 4, 2            # days shown around today
STATS = projection.TARGETS      # order of every list of numbers
RECENT = 10


def _day(tipoff):
    return parse_time(tipoff).astimezone(EASTERN).date()


def _numbers(row, prefix=""):
    return [round(float(row[prefix + name]), 2) if row[prefix + name] != "" else None for name in STATS]


def _json(file):
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _latest_forecasts(rows, starts):
    """{model: {(game, kind, subject): row}}: the last one before tip-off."""
    return {version: ledger.official([r for r in rows if r["model_version"] == version], starts)
            for version in (projection.MODEL_VERSION, absences.MODEL_VERSION)}


def _form(team, boxes, tipoff):
    """Last five results of a team and its days of rest before this game."""
    past = [b for b in boxes[team] if b[0] < tipoff]
    rest = (_day(tipoff) - _day(past[-1][0])).days if past else None
    return {"rest": rest, "form": [[_day(b[0]).isoformat(), b[1], int(b[2]), b[3], b[4]] for b in past[-5:]]}


def build(folder, data, reports, now):
    today = now.astimezone(EASTERN).date()
    window = {today + timedelta(days=shift) for shift in range(-BEFORE, AFTER + 1)}
    season = projection.season_of(now)
    teams = latest("teams", load(folder, "teams", season))
    facts = latest("players", load(folder, "players", season))
    boxes, history, finals = defaultdict(list), defaultdict(list), defaultdict(dict)
    for (game, team), row in sorted(teams.items(), key=lambda item: item[1]["tipoff"]):
        rival = teams.get((game, row["opponent"]))
        if rival:
            boxes[team].append((row["tipoff"], row["opponent"], row["is_home"], int(row["totals"]["points"]), int(rival["totals"]["points"])))
            finals[game][team] = row
    for fact in sorted(facts.values(), key=lambda f: f["tipoff"]):
        if fact["status"] == "PLAYED":
            history[fact["player_id"]].append(fact)

    rows = [r for r in ledger.load(folder) if _day(r["tipoff"]) in window]
    starts, sides = {}, {}
    for row in rows:
        starts[row["game_id"]] = row["tipoff"]
        home, away = (row["team"], row["opponent"]) if row["is_home"] == "1" else (row["opponent"], row["team"])
        sides[row["game_id"]] = home, away, row["stage"]
    for game, both in finals.items():
        for team, row in both.items():
            if row["is_home"] and _day(row["tipoff"]) in window:
                starts[game], sides[game] = row["tipoff"], (team, row["opponent"], row["stage"])
    chosen = _latest_forecasts(rows, starts)
    base, candidate = chosen[projection.MODEL_VERSION], chosen[absences.MODEL_VERSION]
    prices = defaultdict(dict)
    for row in markets.load(folder):
        if row["game_id"] in starts and parse_time(row["recorded_at"]) < parse_time(starts[row["game_id"]]):
            prices[row["game_id"]][tuple(row[k] for k in markets.KEY[1:])] = row
    feed = {str(g["id"]): g for g in _json(data / "market_feed.json").get("games", [])}
    luna = _json(data / "luna_index.json").get("games", {})
    people = defaultdict(list)
    for (game, kind, subject), row in base.items():
        if kind == "player":
            people[game].append((subject, row, candidate.get((game, kind, subject))))

    site = folder / "site"
    site.mkdir(parents=True, exist_ok=True)
    days, count = [], 0
    for day in sorted(window):
        file = site / f"day_{day.weekday()}.json"
        before = _json(file)
        kept = before.get("games", {}) if before.get("day") == day.isoformat() else {}
        games = {}
        for game in sorted((g for g in starts if _day(starts[g]) == day), key=lambda g: (starts[g], g)):
            games[game] = _game(game, starts[game], sides[game], base, people[game], prices[game], finals.get(game), facts,
                                history, boxes, reports, feed.get(game), luna.get(game), kept.get(game, {}), now)
        file.write_text(json.dumps({"day": day.isoformat(), "generated_at": now.isoformat(), "games": games},
                                   ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        if games:
            days.append({"day": day.isoformat(), "file": file.name, "games": [_summary(k, g) for k, g in games.items()]})
            count += len(games)
    evaluation, checked = _json(folder / "evaluation.json"), _json(folder / "quality.json")
    current = checked.get("seasons", {}).get(str(season), {})
    index = {"schema": 1, "generated_at": now.isoformat(), "today": today.isoformat(), "stats": STATS,
             "models": {"base": projection.MODEL_VERSION, "candidate": absences.MODEL_VERSION},
             "odds": odds.constants(projection.MODEL_VERSION, absences.MODEL_VERSION),
             "rule": {"min_edge": markets.MIN_EDGE, "fee": markets.FEE, "max_spread": markets.MAX_SPREAD}, "days": days,
             "results": {k: evaluation.get(k) for k in ("generated_at", "models", "announced_status", "comparison", "market", "confidence")},
             "data": {"collected_at": checked.get("generated_at"), "season": season,
                      **{k: current.get(k) for k in ("games_expected", "games_complete", "played_rows", "comparisons")},
                      "differences": len(current.get("differences", []))},
             "prices": _json(folder / "markets.json")}
    (site / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return f"{count} games over {len(days)} days"


def _game(game, tipoff, side, base, people, prices, final, facts, history, boxes, reports, neptune, luna, kept, now):
    home, away, stage = side
    out = {"tipoff": tipoff, "stage": stage, "home": home, "away": away, "status": "FINAL" if final else "SCHEDULED",
           "teams": {}, "players": [], "quotes": []}
    for team in (home, away):
        row = base.get((game, "team", team))
        out["teams"][team] = {"mean": _numbers(row) if row else None, "average": _numbers(row, "average_") if row else None,
                              "actual": [final[team]["totals"][n] for n in STATS] if final else None, **_form(team, boxes, tipoff)}
    if all(out["teams"][t]["mean"] for t in (home, away)):
        h, a = (out["teams"][t]["mean"][0] for t in (home, away))
        out["game"] = {"home_wins": round(odds.home_wins(h, a), 3), "margin": round(odds.margin(h, a), 1), "total": round(h + a, 1)}
    for subject, row, other in sorted(people, key=lambda p: -float(p[1]["points"])):
        fact = facts.get((game, subject))
        report = (reports or {}).get(subject) if not final else None
        out["players"].append({
            "id": subject, "name": row["name"], "team": row["team"], "listed": row["listed"],
            "return": (report or {}).get("return_date"), "games": int(row["games"]), "average_minutes": float(row["average_minutes"]),
            "minutes": [float(row["minutes"]), float(other["minutes"]) if other else None],
            "base": _numbers(row), "candidate": _numbers(other) if other else None, "average": _numbers(row, "average_"),
            "last": [[_day(f["tipoff"]).isoformat(), f["opponent"], int(f["is_home"]), round(f["seconds"] / 60),
                      *(None if f["stats"][n] is None else int(f["stats"][n]) for n in STATS)]
                     for f in history[subject] if f["tipoff"] < tipoff][-RECENT:],
            "actual": None if not final else [round(fact["seconds"] / 60), *(fact["stats"][n] for n in STATS)]
            if fact and fact["status"] == "PLAYED" else "DID_NOT_PLAY"})
    for (kind, subject, stat, line), row in sorted(prices.items()):
        out["quotes"].append([kind, subject, stat, float(line), float(row["bid"]), float(row["ask"]), int(row["liquidity"]), row["recorded_at"]])
    # What NEPTUNE and LUNA said before the game is kept once it is over.
    model = (neptune or {}).get("model") or {}
    fresh = neptune and neptune.get("state") == "pre" and parse_time(tipoff) > now
    out["neptune"] = {"total": model.get("projected_total") if model.get("available") else None, "line": neptune.get("marketLine"),
                      "over": neptune.get("overProbability")} if fresh else kept.get("neptune")
    out["luna"] = luna if luna and parse_time(tipoff) > now else kept.get("luna")
    return out


def _recent_regular(person, team):
    """LUNA's rule: announced out, 20 minutes or more, and seen in one of the team's last five games."""
    return (person["listed"] == "Out" and person["average_minutes"] >= 20 and bool(person["last"]) and bool(team["form"])
            and person["last"][-1][0] >= team["form"][0][0])


def _summary(game, item):
    """One line of the home page."""
    gaps = []
    for kind, subject, stat, line, bid, ask, *_ in item["quotes"]:
        place = STATS.index(stat)
        if kind == "team":
            mean, model, name = (item["teams"][subject]["mean"] or [None] * 7)[place], projection.MODEL_VERSION, subject
        else:
            person = next((p for p in item["players"] if p["id"] == subject), None)
            if not person or person["listed"] or not person["candidate"]:
                continue
            mean, model, name = person["candidate"][place], absences.MODEL_VERSION, person["name"]
        if mean is not None:
            edge, side, _ = markets.best_side(odds.over(kind, stat, mean, line, model), bid, ask)
            if edge > 0:
                gaps.append([round(edge, 3), kind, subject, name, stat, line, side])
    gaps.sort(key=lambda gap: -gap[0])
    best = {}
    for gap in gaps:  # Neighbouring lines tell the same story: keep the widest gap.
        best.setdefault((gap[2], gap[4]), gap)
    gaps = list(best.values())
    actual = {t: v["actual"][0] for t, v in item["teams"].items() if v["actual"]}
    luna = item.get("luna") or {}
    moves = [[p["name"], p["team"], round(p["minutes"][1] - p["minutes"][0], 1), round(p["candidate"][0] - p["base"][0], 1)]
             for p in item["players"] if p["candidate"] and p["listed"] != "Out" and abs(p["minutes"][1] - p["minutes"][0]) >= 2]
    out = [p["name"] for p in sorted(item["players"], key=lambda p: -p["average"][0]) if _recent_regular(p, item["teams"][p["team"]])]
    return {"id": game, "tipoff": item["tipoff"], "status": item["status"], "home": item["home"], "away": item["away"],
            "points": [(item["teams"][t]["mean"] or [None])[0] for t in (item["home"], item["away"])],
            "game": item.get("game"), "neptune": item.get("neptune"), "score": [actual[item["home"]], actual[item["away"]]] if actual else None,
            "players": len(item["players"]), "quotes": len(item["quotes"]), "gaps": gaps[:3],
            "moves": sorted(moves, key=lambda m: (-abs(m[2]), m[0]))[:4],
            "luna": {"level": luna.get("level"), "out": out} if item["players"] else None}
