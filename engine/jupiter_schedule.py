"""JUPITER 1.1 schedule observations and point-in-time expected-game denominator."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

STATUSES={"SCHEDULED","IN_PROGRESS","FINAL","POSTPONED","CANCELLED"}

def _time(value: Any, field: str) -> datetime:
    if not isinstance(value,str) or not value: raise ValueError("missing_timestamp:"+field)
    try: parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError: raise ValueError("invalid_timestamp:"+field)
    if parsed.tzinfo is None: raise ValueError("timezone_required:"+field)
    return parsed.astimezone(timezone.utc)

def validate_schedule_observation(row: Mapping[str,Any]) -> dict[str,Any]:
    required=("game_id","season_id","competition","game_date_utc","home_team_id",
              "away_team_id","status","source_provider","source_record_id",
              "ingested_at_utc","raw_payload_hash")
    missing=[key for key in required if row.get(key) in (None,"")]
    if missing: raise ValueError("missing_required_fields:"+",".join(missing))
    if str(row["home_team_id"])==str(row["away_team_id"]): raise ValueError("home_away_team_collision")
    if str(row["status"]).upper() not in STATUSES: raise ValueError("invalid_schedule_status")
    for key in ("game_date_utc","ingested_at_utc"):
        _time(row[key],key)
    for key in ("source_published_at","source_updated_at"):
        if row.get(key) is not None: _time(row[key],key)
    digest=str(row["raw_payload_hash"])
    if len(digest)!=64 or any(c not in "0123456789abcdefABCDEF" for c in digest):
        raise ValueError("invalid_raw_payload_hash")
    out=dict(row); out["status"]=str(row["status"]).upper()
    out["raw_payload_hash"]=digest.lower()
    out["schema_version"]=str(row.get("schema_version") or "jupiter-schedule-observation-1.1")
    return out

def point_in_time_schedule(records: Iterable[Mapping[str,Any]], *, as_of_utc: str,
                           provider: str, season_id: str | None=None) -> list[dict[str,Any]]:
    cutoff=_time(as_of_utc,"as_of_utc")
    latest={}
    for raw in records:
        row=validate_schedule_observation(raw)
        if row["source_provider"]!=provider: continue
        if season_id is not None and str(row["season_id"])!=str(season_id): continue
        game=_time(row["game_date_utc"],"game_date_utc")
        ingested=_time(row["ingested_at_utc"],"ingested_at_utc")
        published=_time(row.get("source_published_at") or row.get("source_updated_at") or row["ingested_at_utc"],"source_published_at")
        updated=_time(row.get("source_updated_at") or row.get("source_published_at") or row["ingested_at_utc"],"source_updated_at")
        if ingested>cutoff or published>cutoff or updated>cutoff: continue
        key=(row["source_provider"],row["game_id"])
        rank=(updated,published,ingested,str(row["source_record_id"]))
        if key not in latest or rank>latest[key][0]: latest[key]=(rank,row)
    return [item[1] for item in sorted(latest.values(),key=lambda item:(str(item[1]["game_date_utc"]),str(item[1]["game_id"])))]

def schedule_coverage(records: Iterable[Mapping[str,Any]], score_observations: Iterable[Mapping[str,Any]],
                      *, as_of_utc: str, provider: str, season_id: str | None=None) -> dict[str,Any]:
    cutoff=_time(as_of_utc,"as_of_utc")
    schedule=point_in_time_schedule(records,as_of_utc=as_of_utc,provider=provider,season_id=season_id)
    due=[r for r in schedule if _time(r["game_date_utc"],"game_date_utc")<=cutoff]
    expected={r["game_id"]:r for r in due if r["status"] not in {"CANCELLED","POSTPONED"}}
    observed={}
    for raw in score_observations:
        game_id=str(raw.get("game_id") or "")
        if game_id not in expected: continue
        try:
            row_ingested=_time(raw.get("ingested_at_utc"),"ingested_at_utc")
            row_published=_time(raw.get("source_published_at") or raw.get("ingested_at_utc"),"source_published_at")
        except ValueError: continue
        if row_ingested>cutoff or row_published>cutoff: continue
        observed.setdefault(game_id,set()).add(str(raw.get("team_id") or ""))
    covered={game_id for game_id,teams in observed.items() if len(teams)==2 and "" not in teams}
    partial=set(observed)-covered
    missing=set(expected)-set(observed)
    return {"as_of_utc":cutoff.isoformat(),"schedule_provider":provider,
        "season_id":season_id,"expected_games":len(expected),
        "cancelled_games_excluded":sum(1 for r in due if r["status"]=="CANCELLED"),\n        "postponed_games_excluded":sum(1 for r in due if r["status"]=="POSTPONED"),
        "covered_games_with_two_team_scores":len(covered),
        "partial_score_games":len(partial),"missing_score_games":len(missing),
        "coverage_rate":(len(covered)/len(expected)) if expected else None,
        "missing_game_ids":sorted(missing),"partial_game_ids":sorted(partial),
        "expected_game_ids":sorted(expected),
        "denominator_basis":"LATEST_POINT_IN_TIME_OBSERVATION_FROM_EXPLICIT_SCHEDULE_PROVIDER",
        "status":"MEASURED" if expected else "NO_ELIGIBLE_SCHEDULE_GAMES"}
