"""Provider-neutral schedule adapter with explicit, auditable field mappings.

No vendor endpoint, response shape, team ID or status semantic is assumed.
A provider profile must be verified against its licensed API documentation and
sample payload before it can be enabled.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping
import hashlib, json

from engine.jupiter_schedule import validate_schedule_observation
from engine.team_identity import resolve_team_id_as_of

STATUSES={"SCHEDULED","IN_PROGRESS","FINAL","POSTPONED","CANCELLED"}

def _path(payload: Any, path: str) -> Any:
    value=payload
    if not path: return value
    for part in path.split("."):
        if isinstance(value,Mapping) and part in value: value=value[part]
        elif isinstance(value,list) and part.isdigit() and int(part)<len(value): value=value[int(part)]
        else: return None
    return value

def _iso(value: Any, *, assume_timezone: str | None=None) -> str | None:
    if value is None or value=="": return None
    if isinstance(value,(int,float)) and not isinstance(value,bool):
        # Numeric epochs require an explicit unit in the provider profile.
        return None
    if not isinstance(value,str): return None
    try: dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError: return None
    if dt.tzinfo is None:
        if assume_timezone!="UTC": return None
        dt=dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00","Z")

def _payload_hash(payload: Any) -> str:
    raw=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False,default=str).encode()
    return hashlib.sha256(raw).hexdigest()

def validate_schedule_adapter_profile(profile: Mapping[str,Any]) -> dict[str,Any]:
    provider=str(profile.get("provider") or "").strip()
    version=str(profile.get("profile_version") or "").strip()
    paths=profile.get("fields")
    status_map=profile.get("status_map")
    required={"game_id","season_id","competition","game_date_utc","home_team_id",
        "away_team_id","status","source_record_id"}
    if not provider: raise ValueError("profile_provider_required")
    if not version: raise ValueError("profile_version_required")
    if not isinstance(paths,Mapping): raise ValueError("profile_fields_must_be_mapping")
    missing=sorted(k for k in required if not isinstance(paths.get(k),str) or not paths.get(k).strip())
    if missing: raise ValueError("profile_missing_field_paths:"+",".join(missing))
    if not isinstance(status_map,Mapping) or not status_map: raise ValueError("profile_status_map_required")
    invalid=sorted(str(k) for k,v in status_map.items() if v not in STATUSES)
    if invalid: raise ValueError("profile_has_invalid_status_targets:"+",".join(invalid))
    timezone_name=profile.get("naive_datetime_timezone")
    if timezone_name not in (None,"UTC"): raise ValueError("unsupported_naive_datetime_timezone")
    out=dict(profile); out["provider"]=provider; out["profile_version"]=version
    return out

def normalize_schedule_records(records: Iterable[Mapping[str,Any]], *, profile: Mapping[str,Any],
                               team_identity_registry: Mapping[str,Any],
                               ingested_at_utc: str, raw_payload_hash: str) -> dict[str,Any]:
    """Normalize records only through explicit profile paths and value maps."""
    profile=validate_schedule_adapter_profile(profile)
    provider=profile["provider"]
    paths=profile["fields"]
    status_map=profile["status_map"]
    ingested=_iso(ingested_at_utc)
    if not ingested: raise ValueError("invalid_ingested_at_utc")
    if len(raw_payload_hash)!=64: raise ValueError("invalid_raw_payload_hash")
    records=list(records)
    normalized=[]; quarantined=[]
    required=("game_id","season_id","competition","game_date_utc","home_team_id","away_team_id","status","source_record_id")
    for index,record in enumerate(records):
        raw={key:_path(record,str(path)) for key,path in paths.items() if path}
        missing=[key for key in required if raw.get(key) in (None,"")]
        if missing:
            quarantined.append({"row_index":index,"reason":"MISSING_MAPPED_FIELDS","fields":missing})
            continue
        game_date=_iso(raw.get("game_date_utc"),assume_timezone=profile.get("naive_datetime_timezone"))
        published=_iso(raw.get("source_published_at"),assume_timezone=profile.get("naive_datetime_timezone"))
        updated=_iso(raw.get("source_updated_at"),assume_timezone=profile.get("naive_datetime_timezone"))
        if not game_date:
            quarantined.append({"row_index":index,"reason":"INVALID_GAME_DATE"})
            continue
        status_key=str(raw["status"]).strip().upper()
        status=status_map.get(status_key)
        if status not in STATUSES:
            quarantined.append({"row_index":index,"reason":"UNMAPPED_PROVIDER_STATUS","provider_status":status_key})
            continue
        event_date=game_date[:10]
        try:
            home_id=resolve_team_id_as_of(team_identity_registry,provider=provider,
                external_id=str(raw["home_team_id"]),effective_date=event_date)
            away_id=resolve_team_id_as_of(team_identity_registry,provider=provider,
                external_id=str(raw["away_team_id"]),effective_date=event_date)
        except ValueError as exc:
            quarantined.append({"row_index":index,"reason":"TEAM_CROSSWALK_ERROR","detail":str(exc)})
            continue
        if not home_id or not away_id:
            quarantined.append({"row_index":index,"reason":"UNRESOLVED_TEAM_CROSSWALK",
                "home_provider_team_id":str(raw["home_team_id"]),"away_provider_team_id":str(raw["away_team_id"]),
                "home_resolved":bool(home_id),"away_resolved":bool(away_id)})
            continue
        row={"game_id":str(raw["game_id"]),"season_id":str(raw["season_id"]),
            "competition":str(raw["competition"]),"game_date_utc":game_date,
            "home_team_id":home_id,"away_team_id":away_id,
            "source_home_team_id":str(raw["home_team_id"]),"source_away_team_id":str(raw["away_team_id"]),
            "status":status,"source_provider":provider,"source_record_id":str(raw["source_record_id"]),
            "source_published_at":published,"source_updated_at":updated,
            "ingested_at_utc":ingested,"raw_payload_hash":raw_payload_hash.lower(),
            "schema_version":"jupiter-schedule-observation-1.1",
            "adapter_profile_version":str(profile.get("profile_version") or "UNVERSIONED")}
        try: normalized.append(validate_schedule_observation(row))
        except ValueError as exc:
            quarantined.append({"row_index":index,"reason":"NORMALIZED_ROW_INVALID","detail":str(exc)})
    return {"provider":provider,"normalized":normalized,"quarantined":quarantined,
        "input_record_count":len(records),
        "accepted_count":len(normalized),"quarantined_count":len(quarantined),
        "raw_payload_hash":raw_payload_hash.lower(),"status":"NORMALIZED" if normalized else "NO_VALID_RECORDS"}

def payload_sha256(payload: Any) -> str:
    """Canonical hash helper for JSON-compatible provider payloads."""
    return _payload_hash(payload)
