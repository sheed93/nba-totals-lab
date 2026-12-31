"""Forecast ledger: written before tip-off, never modified, settled from the collected facts.

A forecast is recorded again only when it really moves (see MOVE). The official
one is the last recorded before the real tip-off. Season averages are stored beside it,
so the comparison uses exactly what was known at that moment.

Models run side by side: 2.0, whose evaluation must not be disturbed, 3.0 for the
players and 4.0 for the teams, which both take the announced absences into account.
5.0 also looks at who takes the place of the absent; it is recorded and judged, not shown.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

from . import absences, odds, teams
from .facts import known_facts, parse_time
from .projection import MODEL_VERSION, TARGETS, Projector
from .scoring import mean, summarize
from .stats import team_games
from .store import latest

HORIZON, MARGIN = timedelta(hours=36), timedelta(minutes=10)
MIN_LISTED_MINUTES = 10      # season average needed to be forecast at all
MIN_SCORED_MINUTES = 20      # season average needed to count in the evaluation
# Games. The verdict is read there only, not every day. Chosen before the first real forecast:
# in replay, 200 games were too few to show a gain that 347 games did show.
CHECKPOINTS = (400, 700)
GATE = tuple((group, name) for group in ("players", "teams") for name in ("points", "rebounds", "assists"))
TEAM_GATE = (("teams", "points"),)  # 4.0 against 2.0, fixed on 31.12.2026 before its first forecast
CANDIDATE_GATE = (("players", "minutes"), ("players", "points"))  # 3.0 against 2.0, and 5.0 against 3.0 (fixed on 31.12.2026)
SUBJECT = ("game_id", "kind", "subject_id")
VERSION = SUBJECT + ("model_version",)
MOVE = 0.02                  # 2 %, or 0.02 for values under one
EASTERN = ZoneInfo("America/New_York")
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
    """Rows for the games starting within HORIZON.

    `reports`: {player_id: {"status", "return_date"}}, or None when no report could be read.
    """
    known, projector, rows = known_facts(facts, now), Projector(facts, now), []
    rotation = absences.Rotation(projector.league)
    engine = None
    if reports is not None:
        before = [f for f in known if f["season"] == projector.season - 1 and f["stage"] == "REGULAR"]
        engine = teams.TeamEngine(projector.boxes, list(team_games(before).values()), rotation, now)
    until = max((f["tipoff"] for f in known), default="")
    for game in games:
        if not now + MARGIN < parse_time(game["tipoff"]) <= now + HORIZON:
            continue
        day = parse_time(game["tipoff"]).astimezone(EASTERN).date().isoformat()
        chances = {player: absences.chance_to_play(report, day) for player, report in (reports or {}).items()}
        for team, opponent, is_home in ((game["home"], game["away"], True), (game["away"], game["home"], False)):
            base = {"game_id": game["game_id"], "tipoff": game["tipoff"], "stage": game["stage"], "team": team,
                    "opponent": opponent, "is_home": int(is_home), "facts_until": until, "model_version": MODEL_VERSION}
            result = projector.team(team, opponent)
            if result["available"]:
                own = [box["totals"] for box in projector.boxes if box["team"] == team]
                rows.append(dict(base, kind="team", subject_id=team, name=team, listed="", games=result["games"],
                                 minutes="", average_minutes="", **numbers(result["means"], own)))
                other = engine.team(team, opponent, is_home, game["tipoff"], chances) if engine else {"available": False}
                if other["available"]:
                    rows.append(dict(base, kind="team", subject_id=team, name=team, listed="", games=result["games"], minutes="",
                                     average_minutes="", **numbers(other["means"], own), model_version=other["model_version"]))
            for person in roster(known, team):
                history = projector.players.get(person["player_id"], [])
                average = mean(f["seconds"] for f in history) / 60 if history else 0
                result = projector.player(person["player_id"], opponent)
                if not result["available"] or average < MIN_LISTED_MINUTES:
                    continue
                player = person["player_id"]
                listed = "UNKNOWN" if reports is None else reports.get(player, {}).get("status", "")
                stats = [f["stats"] for f in history]
                line = dict(base, kind="player", subject_id=player, name=person["player_name"], listed=listed,
                            games=result["games"], average_minutes=round(average, 2))
                rows.append(dict(line, minutes=round(result["minutes"], 2), **numbers(result["means"], stats)))
                if reports is not None:  # Without a report, 3.0 has nothing to say.
                    shift, freed = rotation.shift(player, team, chances)
                    missed = rotation.missed(player, team)
                    for other in (absences.adjust(result, average, shift, freed, missed),
                                  absences.replace(result, average, shift, freed, missed, rotation.details(player, team, chances))):
                        rows.append(dict(line, model_version=other["model_version"], minutes=round(other["minutes"], 2),
                                         **numbers(other["means"], stats)))
    return rows


def numbers(means, history):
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


def _moved(old, new):
    """Has the forecast changed enough to be written again?"""
    if any(old[k] != str(new[k]) for k in ("tipoff", "team", "opponent", "listed", "games")):
        return True
    return any(abs(float(old[k]) - float(new[k])) > MOVE * max(1.0, abs(float(old[k])))
               for k in ("minutes",) + TARGETS if new[k] != "")


def record(folder, rows, now):
    """Append the new forecasts and those that moved. Returns how many were written."""
    seen = {tuple(row[k] for k in VERSION): row for row in load(folder)}
    files = defaultdict(list)
    for row in rows:
        if parse_time(row["tipoff"]) <= now:
            raise ValueError("a forecast cannot be recorded after tip-off")
        old = seen.get(tuple(str(row[k]) for k in VERSION))
        if not old or _moved(old, row):
            files[_file(folder, row["tipoff"])].append([row[k] for k in COLUMNS] + [now.isoformat()])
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
    """Last forecast of one model recorded before the real tip-off, for finished games."""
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


def _calibration(chosen, players, teams):
    """Do announced chances come true? Read at the season average + 1/2, a line that owes nothing to the model."""
    pairs, reference = defaultdict(list), defaultdict(list)
    for (game, kind, subject), row in chosen.items():
        if kind == "team":
            actual = teams[game, subject]["totals"]
        else:
            fact = players.get((game, subject))
            if not fact or fact["status"] != "PLAYED" or float(row["average_minutes"]) < MIN_SCORED_MINUTES:
                continue
            actual = fact["stats"]
        for stat in odds.STATS:
            average, forecast = odds.value(row, stat, "average_"), odds.value(row, stat)
            parts = ("points", "rebounds", "assists") if stat == odds.SUM else (stat,)
            if average is None or any(actual[name] is None for name in parts):
                continue
            line, model = int(average) + 0.5, row["model_version"]
            chance = odds.over(kind, stat, forecast, line, model)
            if chance is not None:
                happened = sum(actual[name] for name in parts) > line
                pairs[f"{kind}.{stat}"].append((chance, happened))
                reference[f"{kind}.{stat}"].append((odds.over(kind, stat, average, line, model), happened))
    return {name: {"cases": len(rows), "brier": odds.brier(rows), "season_average_brier": odds.brier(reference[name]),
                   "announced_observed_cases": odds.reliability(rows)} for name, rows in sorted(pairs.items())}


def _duel(candidate, base, players, least=MIN_SCORED_MINUTES):
    """Errors of two models on exactly the same players and games. `least`: season average in minutes."""
    errors = defaultdict(lambda: defaultdict(list))
    for key in candidate.keys() & base.keys():
        fact = players.get((key[0], key[2]))
        if key[1] != "player" or not fact or fact["status"] != "PLAYED" \
                or float(base[key]["average_minutes"]) < least:
            continue
        actual = dict(fact["stats"], minutes=fact["seconds"] / 60)
        for name in ("minutes",) + TARGETS:
            if actual[name] is not None:
                errors[name][key[0]].append(tuple(abs(float(rows[key][name]) - actual[name]) for rows in (candidate, base)))
    return {"players": summarize({name: dict(sorted(games.items())) for name, games in errors.items()},
                                 names=("candidate_mae", "base_mae"))}


def _team_duel(candidate, base, teams_seen):
    errors = defaultdict(lambda: defaultdict(list))
    for key in candidate.keys() & base.keys():
        if key[1] == "team":
            actual = teams_seen[key[0], key[2]]["totals"]
            for name in TARGETS:
                if actual[name] is not None:
                    errors[name][key[0]].append(tuple(abs(float(rows[key][name]) - actual[name]) for rows in (candidate, base)))
    return {"teams": summarize({name: dict(sorted(games.items())) for name, games in errors.items()},
                               names=("candidate_mae", "base_mae"))}


def _checkpoints(order, gate, score):
    """Verdict on the first games only, once there are enough of them."""
    out = {}
    for size in CHECKPOINTS:
        if len(order) < size:
            out[str(size)] = {"status": "WAITING", "games_left": size - len(order)}
            continue
        part = score(set(order[:size]))
        tests = {f"{group}.{name}": part[group][name]["difference_95"][1] < 0 for group, name in gate}
        out[str(size)] = {"status": "SHOWN" if all(tests.values()) else "NOT_SHOWN", "tests": tests}
    return out


def evaluation(rows, players, team_rows, now):
    """Prospective results, regular season only: each model against season averages, then 3.0 against 2.0."""
    players, seen = latest("players", players), latest("teams", team_rows)
    tipoffs = {game: row["tipoff"] for (game, _), row in seen.items() if row["stage"] == "REGULAR"}
    chosen = {version: official([r for r in rows if r["model_version"] == version], tipoffs)
              for version in (MODEL_VERSION, absences.MODEL_VERSION, teams.MODEL_VERSION)}

    def keep(version, games):
        return {key: row for key, row in chosen[version].items() if key[0] in games}

    def played_order(*versions):
        games = set.intersection(*({key[0] for key in chosen[version]} for version in versions))
        return sorted(games, key=lambda game: (tipoffs[game], game))

    models = {}
    for version, picked in chosen.items():
        order = played_order(version)
        scores, void = _errors(picked, players, seen)
        models[version] = {
            "games_settled": len(order),
            "void_player_forecasts": {"total": len(void), "listed_out": sum(r["listed"] == "Out" for r in void)}, **scores,
            "chances": _calibration(picked, players, seen)}
        if version == MODEL_VERSION:
            models[version]["checkpoints"] = _checkpoints(
                order, GATE, lambda games: _errors(keep(MODEL_VERSION, games), players, seen)[0])
    base, candidate = MODEL_VERSION, absences.MODEL_VERSION
    order = played_order(base, candidate)
    shared = played_order(base, teams.MODEL_VERSION)
    # 5.0 is only compared: its chances are not calibrated, so it never prices a market. Substitutes count
    # too (10 minutes): they are the ones it changes. Fixed on 31.12.2026, before its first forecast.
    chosen[absences.NEXT_VERSION] = official([r for r in rows if r["model_version"] == absences.NEXT_VERSION], tipoffs)
    after = played_order(candidate, absences.NEXT_VERSION)
    listed = defaultdict(lambda: {"forecasts": 0, "played": 0})
    for (game, kind, subject), row in chosen[base].items():
        if kind == "player":
            fact = players.get((game, subject))
            listed[row["listed"] or "NOT_LISTED"]["forecasts"] += 1
            listed[row["listed"] or "NOT_LISTED"]["played"] += bool(fact and fact["status"] == "PLAYED")
    return {"generated_at": now.isoformat(),
            "games_waiting": len({r["game_id"] for r in rows if parse_time(r["tipoff"]) > now}),
            "models": models, "announced_status": dict(listed),
            "comparison": {"candidate": candidate, "base": base, "games": len(order),
                           "checkpoints": _checkpoints(order, CANDIDATE_GATE, lambda games: _duel(
                               keep(candidate, games), keep(base, games), players)),
                           **_duel(chosen[candidate], chosen[base], players)},
            "next_comparison": {"candidate": absences.NEXT_VERSION, "base": candidate, "games": len(after),
                                "checkpoints": _checkpoints(after, CANDIDATE_GATE, lambda games: _duel(
                                    keep(absences.NEXT_VERSION, games), keep(candidate, games), players, MIN_LISTED_MINUTES)),
                                **_duel(chosen[absences.NEXT_VERSION], chosen[candidate], players, MIN_LISTED_MINUTES)},
            "team_comparison": {"candidate": teams.MODEL_VERSION, "base": base, "games": len(shared),
                                "checkpoints": _checkpoints(shared, TEAM_GATE, lambda games: _team_duel(
                                    keep(teams.MODEL_VERSION, games), keep(base, games), seen)),
                                **_team_duel(chosen[teams.MODEL_VERSION], chosen[base], seen)}}
