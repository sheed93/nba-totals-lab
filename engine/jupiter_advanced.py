"""JUPITER 1.0 advanced basketball metrics with explicit context requirements.

This module computes only transparent, denominator-complete boxscore-derived
metrics. It does not estimate missing lineups, possessions or team context.
"""
from __future__ import annotations
from typing import Any, Mapping

def _n(obj: Mapping[str, Any], key: str) -> float | None:
    value=obj.get(key)
    if value is None or isinstance(value,bool): return None
    try:
        x=float(value)
        return x if x==x and abs(x)!=float("inf") else None
    except (TypeError,ValueError): return None

def _ratio(a: float | None,b: float | None) -> float | None:
    return a/b if a is not None and b is not None and b>0 else None

def build_advanced_player_metrics(player: Mapping[str, Any], team: Mapping[str, Any],
                                  opponent: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Inputs are aggregate totals for the same time scope and team stint.

    team context requires team_minutes_total (all five-player minutes summed),
    FGA, FTA, TOV, FGM, OREB, DREB, REB and game_minutes. Opponent context
    requires opponent DREB/OREB/REB and optionally points.
    """
    pstats=player.get("totals") or player.get("stats") or {}
    tstats=team.get("totals") or team
    ostats=(opponent or {}).get("totals") or (opponent or {})
    pm=_n(player,"minutes") if "minutes" in player else _n(player,"minutes_seconds")
    if pm is not None and "minutes_seconds" in player: pm/=60
    p_fga=_n(pstats,"field_goals_attempted"); p_fta=_n(pstats,"free_throws_attempted")
    p_tov=_n(pstats,"turnovers"); p_fgm=_n(pstats,"field_goals_made")
    p_ast=_n(pstats,"assists"); p_orb=_n(pstats,"offensive_rebounds")
    p_drb=_n(pstats,"defensive_rebounds"); p_reb=_n(pstats,"rebounds")
    p_pts=_n(pstats,"points")
    tm_minutes=_n(team,"team_minutes_total")
    if tm_minutes is None: tm_minutes=_n(team,"team_minutes")
    game_minutes=_n(team,"game_minutes")
    team_fga=_n(tstats,"field_goals_attempted"); team_fta=_n(tstats,"free_throws_attempted")
    team_tov=_n(tstats,"turnovers"); team_fgm=_n(tstats,"field_goals_made")
    team_orb=_n(tstats,"offensive_rebounds"); team_drb=_n(tstats,"defensive_rebounds")
    team_reb=_n(tstats,"rebounds")
    opp_orb=_n(ostats,"offensive_rebounds"); opp_drb=_n(ostats,"defensive_rebounds")
    opp_reb=_n(ostats,"rebounds"); opp_pts=_n(ostats,"points")
    minutes_scale=(tm_minutes/5) if tm_minutes is not None and tm_minutes>0 else None
    usage_num=(p_fga+.44*p_fta+p_tov) if all(x is not None for x in (p_fga,p_fta,p_tov)) else None
    team_usage_term=(team_fga+.44*team_fta+team_tov) if all(x is not None for x in (team_fga,team_fta,team_tov)) else None
    usage_den=(pm*team_usage_term if pm is not None and team_usage_term is not None and pm>0 else None)
    usage_ratio=_ratio(usage_num*minutes_scale if usage_num is not None and minutes_scale is not None else None,usage_den)
    usage=usage_ratio*100 if usage_ratio is not None else None
    ast_den=((pm/minutes_scale)*team_fgm-p_fgm
             if all(x is not None for x in (pm,minutes_scale,team_fgm,p_fgm)) and minutes_scale>0 else None)
    ast_ratio=_ratio(p_ast,ast_den)\n    ast_pct=ast_ratio*100 if ast_ratio is not None else None
    rebound_den=(pm*(team_reb+opp_reb)/minutes_scale
                 if all(x is not None for x in (pm,team_reb,opp_reb,minutes_scale)) and minutes_scale>0 else None)
    trb_ratio=_ratio(p_reb,rebound_den)\n    trb_pct=trb_ratio*100 if trb_ratio is not None else None
    orb_den=(pm*(team_orb+opp_drb)/minutes_scale
             if all(x is not None for x in (pm,team_orb,opp_drb,minutes_scale)) and minutes_scale>0 else None)
    orb_ratio=_ratio(p_orb,orb_den)\n    orb_pct=orb_ratio*100 if orb_ratio is not None else None
    drb_den=(pm*(team_drb+opp_orb)/minutes_scale
             if all(x is not None for x in (pm,team_drb,opp_orb,minutes_scale)) and minutes_scale>0 else None)
    drb_ratio=_ratio(p_drb,drb_den)\n    drb_pct=drb_ratio*100 if drb_ratio is not None else None
    poss=(team_fga+.44*team_fta-team_orb+team_tov
          if all(x is not None for x in (team_fga,team_fta,team_orb,team_tov)) else None)
    pace=(poss*48/game_minutes if poss is not None and game_minutes is not None and game_minutes>0 else None)
    team_pts=_n(tstats,"points")
    ortg=(team_pts/poss*100 if team_pts is not None and poss is not None and poss>0 else None)
    drtg=(opp_pts/poss*100 if opp_pts is not None and poss is not None and poss>0 else None)
    return {
      "usage_percentage":usage,"assist_percentage":ast_pct,
      "total_rebound_percentage":trb_pct,"offensive_rebound_percentage":orb_pct,
      "defensive_rebound_percentage":drb_pct,
      "team_estimated_possessions":poss,"team_pace_per_48":pace,
      "team_offensive_rating_estimate":ortg,"team_defensive_rating_estimate":drtg,
      "definitions":{
        "usage_percentage":"100 * player (FGA + 0.44*FTA + TOV) / (team (FGA + 0.44*FTA + TOV) * player_minutes / (team_minutes_total/5))",
        "assist_percentage":"AST / (((player_minutes/(team_minutes_total/5))*team_FGM)-player_FGM) * 100",
        "total_rebound_percentage":"player_REB / (player_minutes*(team_REB+opponent_REB)/(team_minutes_total/5)) * 100",
        "team_pace_per_48":"estimated_team_possessions * 48 / game_minutes",
      },
      "quality":{
        "scope":"SAME_TEAM_STINT_AND_TIME_WINDOW_REQUIRED",
        "usage":"AVAILABLE" if usage is not None else "MISSING_REQUIRED_INPUTS",
        "assist":"AVAILABLE" if ast_pct is not None else "MISSING_REQUIRED_INPUTS",
        "rebounding":"AVAILABLE" if trb_pct is not None else "MISSING_REQUIRED_INPUTS",
        "pace":"ESTIMATE" if pace is not None else "MISSING_REQUIRED_INPUTS",
        "ratings":"ESTIMATES_NOT_OFFICIAL_NBA_ADVANCED_STATS",
      },
    }
