"""JUPITER 1.0 prediction-ready feature snapshots with explicit availability.

The builder emits a transparent feature dictionary and metadata, not a prediction.
Every feature has provenance/status; missing inputs are not imputed.
"""
from __future__ import annotations
from datetime import datetime,timezone
from typing import Any,Mapping,Iterable

def _dt(v):
    if not isinstance(v,str) or not v:return None
    try:
        d=datetime.fromisoformat(v.replace("Z","+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:return None

def build_player_prediction_features(*,player_profile:Mapping[str,Any],
    advanced_metrics:Mapping[str,Any]|None=None,
    career_history:Mapping[str,Any]|None=None,
    availability:Mapping[str,Any]|None=None,
    team_context:Mapping[str,Any]|None=None,
    as_of_utc:str) -> dict[str,Any]:
    cutoff=_dt(as_of_utc)
    if cutoff is None: raise ValueError("invalid_as_of_utc")
    advanced_metrics=advanced_metrics or {}; career_history=career_history or {}
    availability=availability or {}; team_context=team_context or {}
    if player_profile.get("as_of_utc") and _dt(player_profile["as_of_utc"]) and _dt(player_profile["as_of_utc"])>cutoff:
        raise ValueError("player_profile_after_prediction_cutoff")
    features={}; status={}
    scope=player_profile.get("scope_total") or {}
    recent=(player_profile.get("windows") or {}).get("10") or {}
    for name,value in {
      "points_per_game":(scope.get("per_game") or {}).get("points"),
      "points_per36":(scope.get("per36") or {}).get("points"),
      "rebounds_per_game":(scope.get("per_game") or {}).get("rebounds"),
      "assists_per_game":(scope.get("per_game") or {}).get("assists"),
      "minutes_per_game":scope.get("minutes_per_game"),
      "recent_10_points_per_game":(recent.get("per_game") or {}).get("points"),
      "recent_10_minutes_per_game":recent.get("minutes_per_game"),
      "points_volatility":(scope.get("volatility") or {}).get("points"),
      "usage_percentage":advanced_metrics.get("usage_percentage"),
      "assist_percentage":advanced_metrics.get("assist_percentage"),
      "rebound_percentage":advanced_metrics.get("total_rebound_percentage"),
      "team_pace_per_48":advanced_metrics.get("team_pace_per_48"),
      "team_offensive_rating":advanced_metrics.get("team_offensive_rating_estimate"),
      "career_games":career_history.get("career_games"),
      "availability_status":availability.get("status"),
      "team_continuity":team_context.get("continuity"),
    }.items():
        features[name]=value
        status[name]="AVAILABLE" if value is not None else "MISSING_NOT_IMPUTED"
    sample=player_profile.get("quality",{}).get("sample_games",player_profile.get("games_in_scope",0))
    return {"feature_set_version":"jupiter-1.0.0-candidate",
      "player_id":player_profile.get("player_id"),"as_of_utc":cutoff.isoformat(),
      "features":features,"feature_status":status,
      "sample_quality":{"player_games":sample,
        "status":"LOW_SAMPLE" if not isinstance(sample,int) or sample<10 else "DESCRIPTIVE_SAMPLE"},
      "prediction_eligibility":"RESEARCH_FEATURES_ONLY",
      "prohibited_interpretation":"No probability, betting edge or calibrated forecast is produced."}
