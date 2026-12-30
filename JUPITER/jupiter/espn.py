"""Turn ESPN box-score rows (SportsDataverse files) into JUPITER facts."""
from __future__ import annotations

from .facts import make_fact

COLUMNS = {"three_pointers_made": "three_point_field_goals_made",
           "three_pointers_attempted": "three_point_field_goals_attempted"}
SAME = ("points", "rebounds", "assists", "steals", "blocks", "turnovers", "offensive_rebounds",
        "defensive_rebounds", "field_goals_made", "field_goals_attempted", "free_throws_made",
        "free_throws_attempted", "fouls")


def read_rows(rows, *, ingested_at, source="sportsdataverse_espn"):
    """Return (facts, rejected). A bad row is reported, never repaired."""
    facts, rejected = [], []
    for index, row in enumerate(rows):
        try:
            stats = {name: row.get(name) for name in SAME}
            stats.update({name: row.get(column) for name, column in COLUMNS.items()})
            facts.append(make_fact(
                player_id=row["athlete_id"], player_name=row.get("athlete_display_name"), game_id=row["game_id"],
                tipoff=row["game_date_time"], team=row["team_abbreviation"],
                opponent=row["opponent_team_abbreviation"], is_home=row["home_away"] == "home",
                started=row.get("starter"), minutes=row.get("minutes"), did_not_play=bool(row.get("did_not_play")),
                stats=stats, source=source, ingested_at=ingested_at))
        except (KeyError, TypeError, ValueError) as error:
            rejected.append({"row": index, "game_id": str(row.get("game_id")),
                             "player_id": str(row.get("athlete_id")), "reason": f"{type(error).__name__}: {error}"})
    return facts, rejected
