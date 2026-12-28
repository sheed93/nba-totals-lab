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

def normalize_schedule_records(records: Iterable[Mapping[str,Any]], *, profile: Mapping[str,Any],
                               ingested_at_utc: str, raw_payload_hash: str) -> dict[str,Any]:
    """Normalize records only through explicit profile paths and value maps."""
    provider=str(profile.get("provider") or "")
    paths=profile.get("fields")
    status_map=profile.get("status_map")
    if not provider or not isinstance(paths,Mapping) or not isinstance(status_map,Mapping):
        raise ValueError("invalid_schedule_adapter_profile")
    ingested=_iso(ingested_at_utc)
    if not ingested: raise ValueError("invalid_ingested_at_utc")
    if len(raw_payload_hash)!=64: raise ValueError("invalid_raw_payload_hash")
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
        row={"game_id":str(raw["game_id"]),"season_id":str(raw["season_id"]),
            "competition":str(raw["competition"]),"game_date_utc":game_date,
            "home_team_id":str(raw["home_team_id"]),"away_team_id":str(raw["away_team_id"]),
            "status":status,"source_provider":provider,"source_record_id":str(raw["source_record_id"]),
            "source_published_at":published,"source_updated_at":updated,
            "ingested_at_utc":ingested,"raw_payload_hash":raw_payload_hash.lower(),
            "schema_version":"jupiter-schedule-observation-1.1",
            "adapter_profile_version":str(profile.get("profile_version") or "UNVERSIONED")}
        try: normalized.append(validate_schedule_observation(row))
        except ValueError as exc:
            quarantined.append({"row_index":index,"reason":"NORMALIZED_ROW_INVALID","detail":str(exc)})
    return {"provider":provider,"normalized":normalized,"quarantined":quarantined,
        "input_record_count":len(list(records)) if not isinstance(records,(list,tuple)) else len(records),
        "accepted_count":len(normalized),"quarantined_count":len(quarantined),
        "raw_payload_hash":raw_payload_hash.lower(),"status":"NORMALIZED" if normalized else "NO_VALID_RECORDS"}

def payload_sha256(payload: Any) -> str:
    """Canonical hash helper for JSON-compatible provider payloads."""
    return _payload_hash(payload)
