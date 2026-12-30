"""Forecast ledger: written before tip-off, never modified, settled from the collected facts.

A forecast is recorded again only when its content changes. The official one is
the last recorded before the real tip-off. Season averages are stored beside it,
so the comparison uses exactly what was known at that moment.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import timedelta

from .facts import known_facts, parse_time
from .projection import MODEL_VERSION, TARGETS, Projector
from .scoring import mean, summarize
from .store import latest

HORIZON, MARGIN = timedelta(hours=36), timedelta(minutes=10)
MIN_LISTED_MINUTES = 10      # season average needed to be forecast at all
MIN_SCORED_MINUTES = 20      # season average needed to count in the evaluation
# Games. The verdict is read there only, not every day. Chosen before the first real forecast:
# in replay, 200 games were too few to show a gain that 347 games did show.
CHECKPOINTS = (400, 700)
GATE = ("points", "rebounds", "assists")
SUBJECT = ("game_id", "kind", "subject_id")
COLUMNS = SUBJECT + ("name", "tipoff", "stage", "team", "opponent", "is_home", "listed", "games", "minutes",
                     "average_minutes") + TARGETS + tuple(f"average_{name}" for name in TARGETS) + (
                         "facts_until", "model_version")


def roster(known, team, games=3, days=30):
    """Players seen with the team lately and not with another team since."""
    last = {}
    for fact in known:  # oldest first
        last[fact["player_id"]] = fact
    recent = sorted({(f["tipoff"], f["game_id"]) for f in known if f["team"] == team})[-games:]
    if not recent:
        return []
    ids, floor = {game for _, game in recent}, parse_time(recent[-1][0]) - timedelta(days=days)
    return [f for f in last.values() if f["team"] == team
            and (f["game_id"] in ids or (f["status"] == "PLAYED" and parse_time(f["tipoff"]) >= floor))]


def forecast(facts, games, reports, now):
    """Rows for the games starting within HORIZON. `reports`: {team: {player_id: status}}."""
    known, projector, rows = known_facts(facts, now), Projector(facts, now), []
    until = max((f["tipoff"] for f in known), default="")
    for game in games:
        if not now + MARGIN < parse_time(game["tipoff"]) <= now + HORIZON:
            continue
        for team, opponent, is_home in ((game["home"], game["away"], True), (game["away"], game["home"], False)):
            base = {"game_id": game["game_id"], "tipoff": game["tipoff"], "stage": game["stage"], "team": team,
                    "opponent": opponent, "is_home": int(is_home), "facts_until": until, "model_version": MODEL_VERSION}
            result = projector.team(team, opponent)
            if result["available"]:
                own = [box["totals"] for box in projector.boxes if box["team"] == team]
                rows.append(dict(base, kind="team", subject_id=team, name=team, listed="", games=result["games"],
                                 minutes="", average_minutes="", **_numbers(result["means"], own)))
            for person in roster(known, team):
                history = projector.players.get(person["player_id"], [])
                average = mean(f["seconds"] for f in history) / 60 if history else 0
                result = projector.player(person["player_id"], opponent)
                if not result["available"] or average < MIN_LISTED_MINUTES:
                    continue
                listed = reports[team].get(person["player_id"], "") if team in reports else "UNKNOWN"
                rows.append(dict(base, kind="player", subject_id=person["player_id"], name=person["player_name"],
                                 listed=listed, games=result["games"], minutes=round(result["minutes"], 2),
                                 average_minutes=round(average, 2),
                                 **_numbers(result["means"], [f["stats"] for f in history])))
    return rows


def _numbers(means, history):
    out = {name: round(means[name], 3) for name in TARGETS}
    for name in TARGETS:
        values = [box[name] for box in history if box[name] is not None]
        out[f"average_{name}"] = round(mean(values), 3) if values else ""
    return out


def _file(folder, tipoff):
    return folder / f"forecasts_{tipoff[:7]}.csv"


def load(folder):
    rows = []
    for file in sorted(folder.glob("forecasts_*.csv")):
        with file.open(encoding="utf-8", newline="") as handle:
            rows += csv.DictReader(handle)
    return rows


def record(folder, rows, now):
    """Append the forecasts whose content is new. Returns how many were written."""
    seen = {tuple(row[k] for k in SUBJECT): tuple(row[k] for k in COLUMNS) for row in load(folder)}
    files = defaultdict(list)
    for row in rows:
        if parse_time(row["tipoff"]) <= now:
            raise ValueError("a forecast cannot be recorded after tip-off")
        content = tuple(str(row[k]) for k in COLUMNS)
        if seen.get(tuple(str(row[k]) for k in SUBJECT)) != content:
            files[_file(folder, row["tipoff"])].append(content + (now.isoformat(),))
    for file, lines in files.items():
        folder.mkdir(parents=True, exist_ok=True)
        fresh = not file.exists()
        with file.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            if fresh:
                writer.writerow(COLUMNS + ("recorded_at",))
            writer.writerows(lines)
    return sum(map(len, files.values()))


def official(rows, tipoffs):
    """Last forecast recorded before the real tip-off, for finished games."""
    out = {}
    for row in rows:
        tipoff = tipoffs.get(row["game_id"])
        if not tipoff or parse_time(row["recorded_at"]) >= parse_time(tipoff):
            continue
        key = tuple(row[k] for k in SUBJECT)
        if key not in out or parse_time(row["recorded_at"]) >= parse_time(out[key]["recorded_at"]):
            out[key] = row
    return out


def _errors(chosen, players, teams):
    """Errors per statistic and game, for players who played and for teams."""
    people, sides, void = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list)), []
    for (game, kind, subject), row in chosen.items():
        if kind == "team":
            actual, target = teams[game, subject]["totals"], sides
        else:
            fact = players.get((game, subject))
            if not fact or fact["status"] != "PLAYED":
                void.append(row)  # Like a cancelled bet: no result, no error.
                continue
            if float(row["average_minutes"]) < MIN_SCORED_MINUTES:
                continue
            actual, target, played = fact["stats"], people, fact["seconds"] / 60
            target["minutes"][game].append((abs(float(row["minutes"]) - played), abs(float(row["average_minutes"]) - played)))
        for name in TARGETS:
            if actual[name] is not None and row[f"average_{name}"] != "":
                target[name][game].append((abs(float(row[name]) - actual[name]),
                                           abs(float(row[f"average_{name}"]) - actual[name])))
    return {"players": summarize(people), "teams": summarize(sides)}, void


def evaluation(rows, players, teams, now):
    """Prospective result of the current model version, regular season only."""
    players, teams = latest("players", players), latest("teams", teams)
    tipoffs = {game: row["tipoff"] for (game, _), row in teams.items() if row["stage"] == "REGULAR"}
    current = [row for row in rows if row["model_version"] == MODEL_VERSION]
    chosen = official(current, tipoffs)
    order = sorted({key[0] for key in chosen}, key=lambda game: (tipoffs[game], game))
    scores, void = _errors(chosen, players, teams)
    checkpoints = {}
    for size in CHECKPOINTS:
        if len(order) < size:
            checkpoints[str(size)] = {"status": "WAITING", "games_left": size - len(order)}
            continue
        first = set(order[:size])
        part = _errors({k: v for k, v in chosen.items() if k[0] in first}, players, teams)[0]
        passed = {f"{group}.{name}": part[group][name]["difference_95"][1] < 0
                  for group in ("players", "teams") for name in GATE}
        checkpoints[str(size)] = {"status": "SHOWN" if all(passed.values()) else "NOT_SHOWN", "tests": passed}
    return {"generated_at": now.isoformat(), "model_version": MODEL_VERSION, "games_settled": len(order),
            "games_waiting": len({r["game_id"] for r in current if parse_time(r["tipoff"]) > now}),
            "void_player_forecasts": {"total": len(void), "listed_out": sum(r["listed"] == "Out" for r in void)},
            "checkpoints": checkpoints, **scores}
