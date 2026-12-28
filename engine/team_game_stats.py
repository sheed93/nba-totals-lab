"""JUPITER 1.0 team-game aggregation from normalized player-game facts.

Totals are only emitted when every PLAYED row has that statistic. This avoids
mistaking partial player coverage for a complete team boxscore.
"""
from __future__ import annotations
from collections import defaultdict
from typing import Any, Iterable, Mapping

TEAM_SUM_STATS = ("points", "field_goals_made", "field_goals_attempted",
                 "three_pointers_made", "three_pointers_attempted",
                 "free_throws_made", "free_throws_attempted",
                 "offensive_rebounds", "defensive_rebounds", "rebounds",
                 "assists", "steals", "blocks", "turnovers", "personal_fouls")

def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        n=float(value)
        return n if n == n and abs(n) != float("inf") else None
    except (TypeError,ValueError):
        return None

def build_team_game_boxscores(facts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    groups=defaultdict(list)
    rejected=[]
    for i,row in enumerate(facts):
        if not row.get("game_id") or not row.get("team_id") or not row.get("player_id"):
            rejected.append({"row_index":i,"reason":"missing_team_game_player_identity"})
            continue
        groups[(str(row["game_id"]),str(row["team_id"]))].append(row)
    output=[]
    for (game_id,team_id),rows in sorted(groups.items()):
        unique={}
        duplicate=False
        for row in rows:
            pid=str(row["player_id"])
            if pid in unique:
                duplicate=True
            unique.setdefault(pid,row)
        played=[r for r in unique.values() if r.get("participation_status","PLAYED")=="PLAYED"]
        if not played:
            output.append({"game_id":game_id,"team_id":team_id,"played_players":0,
                "team_totals":{s:None for s in TEAM_SUM_STATS},
                "status":"NO_PLAYED_PLAYER_ROWS","warnings":["NO_PLAYED_PLAYER_ROWS"]})
            continue
        totals,coverage={},{}
        for stat in TEAM_SUM_STATS:
            vals=[_num((r.get("stats") or {}).get(stat)) for r in played]
            known=[v for v in vals if v is not None]
            coverage[stat]={"known_player_rows":len(known),"played_player_rows":len(played)}
            totals[stat]=sum(known) if len(known)==len(played) else None
        fga,fta,orb,tov=(totals["field_goals_attempted"],totals["free_throws_attempted"],
                         totals["offensive_rebounds"],totals["turnovers"])
        poss=(fga + .44*fta - orb + tov) if all(v is not None for v in (fga,fta,orb,tov)) else None
        pts=totals["points"]
        ortg=pts/poss*100 if pts is not None and poss is not None and poss>0 else None
        warnings=[]
        if duplicate: warnings.append("DUPLICATE_PLAYER_ROWS")
        if any(v["known_player_rows"]<v["played_player_rows"] for v in coverage.values()):
            warnings.append("INCOMPLETE_PLAYER_STAT_COVERAGE")
        output.append({
            "game_id":game_id,"team_id":team_id,"played_players":len(played),
            "team_totals":totals,"stat_coverage":coverage,
            "estimated_possessions":poss,"estimated_offensive_rating":ortg,
            "rating_definition":"PTS / estimated_possessions * 100",
            "status":"COMPLETE_FOR_LISTED_STATS" if not warnings else "PARTIAL_OR_REVIEW",
            "warnings":warnings,
        })
    return {"team_game_rows":output,"rejected_rows":rejected,
            "status":"EMPTY" if not output else "AGGREGATED_WITH_COVERAGE_CHECKS",
            "possession_method":"FGA + 0.44*FTA - OREB + TOV",
            "warning":"Possessions and offensive rating are estimates; they require complete player rows and source-validated boxscore fields."}
