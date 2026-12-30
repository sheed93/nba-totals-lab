"""Read ESPN box scores: season files (SportsDataverse) and live game summaries.

Both give the same two things: player facts and official team totals.
"""
from __future__ import annotations

import re

from .facts import STAGES, STATS, espn_id, make_fact, parse_time, season_of, team_code

FILE_NAMES = {"three_pointers_made": "three_point_field_goals_made",
              "three_pointers_attempted": "three_point_field_goals_attempted"}
TEAM_FILE_NAMES = dict(FILE_NAMES, points="team_score", rebounds="total_rebounds")
# Columns of the live player table, and names of the live team statistics.
LABELS = {"PTS": "points", "REB": "rebounds", "AST": "assists", "TO": "turnovers", "STL": "steals", "BLK": "blocks",
          "OREB": "offensive_rebounds", "DREB": "defensive_rebounds", "PF": "fouls"}
PAIRS = {"FG": "field_goals", "3PT": "three_pointers", "FT": "free_throws"}
TEAM_LABELS = {"totalRebounds": "rebounds", "assists": "assists", "turnovers": "turnovers", "steals": "steals",
               "blocks": "blocks", "offensiveRebounds": "offensive_rebounds",
               "defensiveRebounds": "defensive_rebounds", "fouls": "fouls"}
TEAM_PAIRS = {"fieldGoalsMade-fieldGoalsAttempted": "field_goals",
              "threePointFieldGoalsMade-threePointFieldGoalsAttempted": "three_pointers",
              "freeThrowsMade-freeThrowsAttempted": "free_throws"}


def make_team(*, game_id, tipoff, stage, team, opponent, is_home, totals, source, ingested_at):
    """Official totals of one team in one game. Points are the final score."""
    start = parse_time(tipoff)
    if totals.get("points") is None:
        raise ValueError("missing score")
    return {"game_id": espn_id(game_id), "tipoff": start.isoformat(), "season": season_of(start), "stage": stage,
            "team": team_code(team), "opponent": team_code(opponent), "is_home": bool(is_home),
            "totals": {name: None if totals.get(name) is None else float(totals[name]) for name in STATS},
            "source": source, "ingested_at": parse_time(ingested_at).isoformat()}


def read_rows(rows, *, ingested_at, source="sportsdataverse_espn"):
    """Season file -> (facts, rejected). A bad row is reported, never repaired."""
    facts, rejected = [], []
    for index, row in enumerate(rows):
        try:
            facts.append(make_fact(
                player_id=row["athlete_id"], player_name=row.get("athlete_display_name"), game_id=row["game_id"],
                tipoff=row["game_date_time"], team=row["team_abbreviation"],
                opponent=row["opponent_team_abbreviation"], is_home=row["home_away"] == "home",
                started=row.get("starter"), minutes=row.get("minutes"), did_not_play=bool(row.get("did_not_play")),
                stats={name: row.get(FILE_NAMES.get(name, name)) for name in STATS}, source=source,
                ingested_at=ingested_at, stage=STAGES.get(row["season_type"])))
        except (KeyError, TypeError, ValueError) as error:
            rejected.append({"row": index, "game_id": str(row.get("game_id")),
                             "player_id": str(row.get("athlete_id")), "reason": f"{type(error).__name__}: {error}"})
    return facts, rejected


def read_team_rows(rows, *, ingested_at, source="sportsdataverse_espn"):
    """Season file -> official team totals, games between two NBA teams only."""
    teams = []
    for row in rows:
        try:
            team_code(row["team_abbreviation"]), team_code(row["opponent_team_abbreviation"])
        except ValueError:
            continue  # All-Star game
        teams.append(make_team(
            game_id=row["game_id"], tipoff=row["game_date_time"], stage=STAGES[row["season_type"]],
            team=row["team_abbreviation"], opponent=row["opponent_team_abbreviation"],
            is_home=row["team_home_away"] == "home", source=source, ingested_at=ingested_at,
            totals={name: row.get(TEAM_FILE_NAMES.get(name, name)) for name in STATS}))
    return teams


def finished_games(scoreboard):
    """Ids of the finished games between two NBA teams, preseason excluded."""
    games = []
    for event in scoreboard["events"]:
        if (event.get("season") or {}).get("type") not in STAGES or not event["status"]["type"].get("completed"):
            continue
        try:
            for side in event["competitions"][0]["competitors"]:
                team_code(side["team"].get("abbreviation"))
        except ValueError:
            continue
        games.append(espn_id(event["id"]))
    return games


def upcoming_games(scoreboard):
    """Official games not started yet, between two known NBA teams, with a confirmed time."""
    games = []
    for event in scoreboard["events"]:
        stage, game = STAGES.get((event.get("season") or {}).get("type")), event["competitions"][0]
        if not stage or event["status"]["type"].get("state") != "pre" or game.get("timeValid") is False:
            continue
        try:
            sides = {side["homeAway"]: team_code(side["team"].get("abbreviation")) for side in game["competitors"]}
        except ValueError:
            continue
        games.append({"game_id": espn_id(event["id"]), "tipoff": parse_time(event["date"]).isoformat(), "stage": stage,
                      "home": sides["home"], "away": sides["away"]})
    return games


def read_injuries(payload):
    """{player_id: {"status", "return_date"}} from ESPN's league report."""
    blocks, players = payload.get("injuries") or [], {}
    if len(blocks) < 10:
        raise ValueError(f"injury report covers only {len(blocks)} teams")
    for block in blocks:
        for item in block.get("injuries") or []:
            athlete = item.get("athlete") or {}
            links = " ".join(str(link.get("href")) for link in athlete.get("links") or [])
            found = re.search(r"/id/(\d+)", links)  # ESPN gives the id in the links only.
            player = str(athlete.get("id") or (found.group(1) if found else ""))
            if player and item.get("status"):
                players[player] = {"status": item["status"], "return_date": (item.get("details") or {}).get("returnDate")}
    if not players:
        raise ValueError("no readable player in the injury report")
    return players


def _pair(text):
    match = re.fullmatch(r"(\d+)-(\d+)", str(text).strip())
    if not match:
        raise ValueError(f"unreadable made-attempted value: {text}")
    return float(match.group(1)), float(match.group(2))


def _stats(cells, singles, pairs):
    stats = {}
    for label, value in cells:
        if label in singles:
            stats[singles[label]] = float(value)
        elif label in pairs:
            stats[pairs[label] + "_made"], stats[pairs[label] + "_attempted"] = _pair(value)
    return stats


def read_summary(summary, *, ingested_at, source="espn"):
    """Live game summary -> (facts, teams, rejected).

    Raises ValueError when the game is not finished, not an official NBA game,
    or when its box score is not complete yet: the caller tries again later.
    """
    header = summary["header"]
    game = header["competitions"][0]
    stage = STAGES.get((header.get("season") or {}).get("type"))
    if not stage:
        raise ValueError("not an official game")
    if not game["status"]["type"].get("completed"):
        raise ValueError("game not finished")
    sides = {team_code(side["team"]["abbreviation"]): side for side in game["competitors"]}
    if len(sides) != 2:
        raise ValueError("two teams expected")
    common = {"game_id": header["id"], "tipoff": game["date"], "stage": stage, "source": source,
              "ingested_at": ingested_at}
    rivals = dict(zip(sides, reversed(list(sides))))
    facts, teams, rejected = [], [], []
    for block in summary["boxscore"]["teams"]:
        code = team_code(block["team"]["abbreviation"])
        cells = [(item.get("name"), item.get("displayValue")) for item in block["statistics"]]
        totals = dict(_stats(cells, TEAM_LABELS, TEAM_PAIRS), points=float(sides[code]["score"]))
        teams.append(make_team(**common, team=code, opponent=rivals[code], is_home=sides[code]["homeAway"] == "home",
                               totals=totals))
    for block in summary["boxscore"]["players"]:
        code = team_code(block["team"]["abbreviation"])
        for group in block["statistics"]:
            labels = [str(label).upper() for label in group.get("names") or group["labels"]]
            for row in group["athletes"]:
                athlete, values = row["athlete"], row.get("stats") or []
                try:
                    absent = bool(row.get("didNotPlay"))
                    if not absent and values and len(values) != len(labels):
                        raise ValueError("columns do not match")
                    cells = [] if absent else list(zip(labels, values))
                    facts.append(make_fact(
                        **common, player_id=athlete.get("id"), player_name=athlete.get("displayName"), team=code,
                        opponent=rivals[code], is_home=sides[code]["homeAway"] == "home", started=row.get("starter"),
                        minutes=dict(cells).get("MIN"), did_not_play=absent, stats=_stats(cells, LABELS, PAIRS)))
                except (KeyError, TypeError, ValueError) as error:
                    rejected.append({"game_id": header["id"], "player_id": str(athlete.get("id")),
                                     "reason": f"{type(error).__name__}: {error}"})
    for code in sides:
        if sum(f["team"] == code and f["status"] == "PLAYED" for f in facts) < 5:
            raise ValueError("box score not complete yet")
    if len(teams) != 2:
        raise ValueError("team totals not complete yet")
    return facts, teams, rejected
