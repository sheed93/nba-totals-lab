"""JUPITER 1.0 unified point-in-time history and analytics orchestration."""
from __future__ import annotations
from collections import defaultdict
from typing import Any, Iterable, Mapping, Sequence
from engine.historical_store import point_in_time_facts
from engine.jupiter_stats import build_player_stat_profile
from engine.team_game_stats import build_team_game_boxscores
from engine.jupiter_longitudinal import reconstruct_player_career, reconstruct_team_history
from engine.jupiter_advanced import build_advanced_player_metrics
from engine.jupiter_features import build_player_prediction_features
from engine.jupiter_game_history import reconstruct_game_history\nfrom engine.jupiter_memory import build_memory_snapshot

def build_analytics_snapshot(
    facts: Iterable[Mapping[str,Any]], *, as_of_utc: str,
    season_id: str | None=None, player_windows: Sequence[int]=(5,10,20,30),
    roster_events: Iterable[Mapping[str,Any]]=(),
    role_events: Iterable[Mapping[str,Any]]=(),
    team_events: Iterable[Mapping[str,Any]]=(),
    advanced_context_by_player: Mapping[str,Mapping[str,Any]] | None=None,
    availability_by_player: Mapping[str,Mapping[str,Any]] | None=None,
    team_context_by_player: Mapping[str,Mapping[str,Any]] | None=None,
) -> dict[str,Any]:
    """Build season-scoped profiles alongside full as-of career memory.

    A season filter narrows current-season player/team/game outputs but never
    truncates the career reconstruction used as historical context.
    """
    facts=list(facts)\n    events=list(roster_events)+list(role_events)+list(team_events)\n    memory=build_memory_snapshot(facts,events=events,as_of_utc=as_of_utc)\n    all_eligible=memory["facts"]
    scoped=([r for r in all_eligible if str(r.get("season_id"))==str(season_id)]
            if season_id is not None else list(all_eligible))
    by_player=defaultdict(list); by_team=defaultdict(list)
    all_players=sorted({str(r["player_id"]) for r in all_eligible})
    all_teams=sorted({str(r["team_id"]) for r in all_eligible})
    for row in scoped:
        by_player[str(row["player_id"])].append(row)
        by_team[str(row["team_id"])].append(row)
    roster_events=list(roster_events); role_events=list(role_events); team_events=list(team_events)
    advanced_context_by_player=advanced_context_by_player or {}
    availability_by_player=availability_by_player or {}
    team_context_by_player=team_context_by_player or {}
    players={}; careers={}; features={}
    for pid,rows in sorted(by_player.items()):
        profile=build_player_stat_profile(rows,player_id=pid,as_of_utc=as_of_utc,
            season_id=season_id,windows=player_windows)
        career=reconstruct_player_career(all_eligible,player_id=pid,as_of_utc=as_of_utc,
            roster_events=roster_events,role_events=role_events)
        ctx=advanced_context_by_player.get(pid,{})
        advanced=build_advanced_player_metrics(profile.get("scope_total",{}),
            ctx.get("team",{}),ctx.get("opponent"))
        feature=build_player_prediction_features(player_profile=profile,
            advanced_metrics=advanced,career_history=career,
            availability=availability_by_player.get(pid),
            team_context=team_context_by_player.get(pid),as_of_utc=as_of_utc)
        players[pid]=profile; careers[pid]=career; features[pid]=feature
    teams=build_team_game_boxscores(scoped)
    games=reconstruct_game_history(scoped)
    team_histories={
        tid:reconstruct_team_history(all_eligible,team_id=tid,as_of_utc=as_of_utc,team_events=team_events)
        for tid in all_teams
    }
    return {
        "snapshot_version":"jupiter-1.0.0-candidate","as_of_utc":as_of_utc,
        "season_filter":season_id,"source_fact_count":len(scoped),
        "history_fact_count":len(all_eligible),"player_count":len(players),
        "team_count":len(team_histories),"player_profiles":players,
        "player_careers":careers,"team_game_statistics":teams,
        "game_histories":games,"team_histories":team_histories,\n        "memory_snapshot":{k:v for k,v in memory.items() if k not in {"facts","events"}},\n        "timeline_events":memory["events"],
        "prediction_feature_candidates":features,
        "data_quality":{
            "historical_coverage":"ONLY_SUPPLIED_VALIDATED_FACTS",
            "league_completeness":"NOT_ESTABLISHED",
            "advanced_metrics":"ONLY_WHEN_CONTEXT_DENOMINATORS_SUPPLIED",
            "career_history":"FULL_AS_OF_HISTORY_NOT_SEASON_FILTERED",
            "predictive_status":"DESCRIPTIVE_FEATURES_ONLY_NOT_CALIBRATED"}}
