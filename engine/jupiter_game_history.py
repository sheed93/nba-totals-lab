"""JUPITER 1.0 reconstructed game history from validated team/player facts."""
from __future__ import annotations
from collections import defaultdict
from typing import Any, Iterable, Mapping
from engine.team_game_stats import build_team_game_boxscores

def reconstruct_game_history(facts: Iterable[Mapping[str,Any]]) -> dict[str,Any]:
    rows=list(facts)
    team_boxes=build_team_game_boxscores(rows)["team_game_rows"]
    by_game=defaultdict(list)
    for box in team_boxes: by_game[str(box["game_id"])].append(box)
    source_by_game=defaultdict(list)
    for row in rows: source_by_game[str(row.get("game_id"))].append(row)
    games=[]
    for game_id,boxes in sorted(by_game.items()):
        source=source_by_game[game_id]
        dates=sorted({str(r.get("game_date_utc")) for r in source if r.get("game_date_utc")})
        seasons=sorted({str(r.get("season_id")) for r in source if r.get("season_id")})
        home_teams={str(r.get("team_id")) for r in source if r.get("is_home") is True}
        away_teams={str(r.get("team_id")) for r in source if r.get("is_home") is False}
        participants=[{"team_id":b["team_id"],"points":b["team_totals"].get("points"),
            "estimated_possessions":b.get("estimated_possessions"),
            "estimated_offensive_rating":b.get("estimated_offensive_rating"),
            "status":b["status"],"warnings":b["warnings"]} for b in boxes]
        warnings=[]
        if len(boxes)!=2: warnings.append("GAME_DOES_NOT_HAVE_EXACTLY_TWO_TEAM_ROWS")
        if len(dates)>1: warnings.append("CONFLICTING_GAME_DATES")
        if len(seasons)>1: warnings.append("CONFLICTING_SEASON_IDS")
        if len(home_teams)>1 or len(away_teams)>1: warnings.append("CONFLICTING_HOME_AWAY_FLAGS")
        points=[p["points"] for p in participants]
        total=sum(points) if len(boxes)==2 and all(v is not None for v in points) else None
        margin=(points[0]-points[1]) if len(boxes)==2 and all(v is not None for v in points) else None
        games.append({"game_id":game_id,"game_date_utc":dates[0] if len(dates)==1 else None,
            "season_id":seasons[0] if len(seasons)==1 else None,
            "home_team_id":next(iter(home_teams)) if len(home_teams)==1 else None,
            "away_team_id":next(iter(away_teams)) if len(away_teams)==1 else None,
            "participants":participants,"combined_points":total,
            "team_order_point_margin":margin,
            "status":"RECONSTRUCTED" if not warnings else "REVIEW_REQUIRED",
            "warnings":warnings,
            "coverage":"ONLY_SUPPLIED_PLAYER_GAME_FACTS"})
    return {"games":games,"game_count":len(games),
        "league_completeness":"NOT_ESTABLISHED",
        "status":"EMPTY" if not games else "RECONSTRUCTED_WITH_COVERAGE_CHECKS"}
