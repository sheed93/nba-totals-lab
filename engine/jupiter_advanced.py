"""JUPITER 1.0 context-dependent advanced basketball metrics."""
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

def build_advanced_player_metrics(player: Mapping[str,Any], team: Mapping[str,Any],
                                  opponent: Mapping[str,Any] | None=None) -> dict[str,Any]:
    """All inputs must describe the same sample and team stint."""
    pstats=dict(player.get("totals") or player.get("stats") or {})
    observations=player.get("observations") or {}
    games=player.get("games")
    if games is not None:
        for stat,count in observations.items():
            if count != games: pstats[stat]=None
    tstats=dict(team.get("totals") or team)
    for stat,coverage in (team.get("stat_coverage") or {}).items():
        if coverage.get("known_player_rows") != coverage.get("played_player_rows"):
            tstats[stat]=None
    ostats=(opponent or {}).get("totals") or (opponent or {})
    pm=_n(player,"minutes")
    if pm is None: pm=_n(player,"total_minutes")
    if pm is None:
        pm=_n(player,"minutes_seconds")
        if pm is not None: pm/=60
    tm=_n(team,"team_minutes_total")
    if tm is None: tm=_n(team,"team_minutes")
    game_minutes=_n(team,"game_minutes")
    scale=tm/5 if tm is not None and tm>0 else None
    pfga=_n(pstats,"field_goals_attempted"); pfta=_n(pstats,"free_throws_attempted")
    ptov=_n(pstats,"turnovers"); pfgm=_n(pstats,"field_goals_made")
    past=_n(pstats,"assists"); porb=_n(pstats,"offensive_rebounds")
    pdrb=_n(pstats,"defensive_rebounds"); preb=_n(pstats,"rebounds")
    tfga=_n(tstats,"field_goals_attempted"); tfta=_n(tstats,"free_throws_attempted")
    ttov=_n(tstats,"turnovers"); tfgm=_n(tstats,"field_goals_made")
    torb=_n(tstats,"offensive_rebounds"); tdrb=_n(tstats,"defensive_rebounds")
    treb=_n(tstats,"rebounds")
    oreb=_n(ostats,"rebounds"); oorb=_n(ostats,"offensive_rebounds")
    odrb=_n(ostats,"defensive_rebounds"); opts=_n(ostats,"points")
    player_usage=(pfga+.44*pfta+ptov) if all(v is not None for v in (pfga,pfta,ptov)) else None
    team_usage=(tfga+.44*tfta+ttov) if all(v is not None for v in (tfga,tfta,ttov)) else None
    usage_den=pm*team_usage if pm is not None and pm>0 and team_usage is not None else None
    usage_ratio=_ratio(player_usage*scale if player_usage is not None and scale is not None else None,usage_den)
    usage=usage_ratio*100 if usage_ratio is not None else None
    ast_den=(pm/scale*tfgm-pfgm if all(v is not None for v in (pm,scale,tfgm,pfgm)) and scale>0 else None)
    ast_ratio=_ratio(past,ast_den); ast_pct=ast_ratio*100 if ast_ratio is not None else None
    reb_den=(pm*(treb+oreb)/scale if all(v is not None for v in (pm,treb,oreb,scale)) and scale>0 else None)
    reb_ratio=_ratio(preb,reb_den); reb_pct=reb_ratio*100 if reb_ratio is not None else None
    orb_den=(pm*(torb+odrb)/scale if all(v is not None for v in (pm,torb,odrb,scale)) and scale>0 else None)
    orb_ratio=_ratio(porb,orb_den); orb_pct=orb_ratio*100 if orb_ratio is not None else None
    drb_den=(pm*(tdrb+oorb)/scale if all(v is not None for v in (pm,tdrb,oorb,scale)) and scale>0 else None)
    drb_ratio=_ratio(pdrb,drb_den); drb_pct=drb_ratio*100 if drb_ratio is not None else None
    poss=(tfga+.44*tfta-torb+ttov if all(v is not None for v in (tfga,tfta,torb,ttov)) else None)
    pace=poss*48/game_minutes if poss is not None and game_minutes is not None and game_minutes>0 else None
    tpts=_n(tstats,"points")
    ortg=tpts/poss*100 if tpts is not None and poss is not None and poss>0 else None
    drtg=opts/poss*100 if opts is not None and poss is not None and poss>0 else None
    return {"usage_percentage":usage,"assist_percentage":ast_pct,
      "total_rebound_percentage":reb_pct,"offensive_rebound_percentage":orb_pct,
      "defensive_rebound_percentage":drb_pct,"team_estimated_possessions":poss,
      "team_pace_per_48":pace,"team_offensive_rating_estimate":ortg,
      "team_defensive_rating_estimate":drtg,
      "quality":{"scope":"SAME_TEAM_STINT_AND_TIME_WINDOW_REQUIRED",
        "usage":"AVAILABLE" if usage is not None else "MISSING_REQUIRED_INPUTS",
        "assist":"AVAILABLE" if ast_pct is not None else "MISSING_REQUIRED_INPUTS",
        "rebounding":"AVAILABLE" if reb_pct is not None else "MISSING_REQUIRED_INPUTS",
        "pace":"ESTIMATE" if pace is not None else "MISSING_REQUIRED_INPUTS",
        "ratings":"ESTIMATES_NOT_OFFICIAL_NBA_ADVANCED_STATS"}}
