"""JUPITER 1.0 append-only, point-in-time memory primitives.

This module composes validated facts and sourced timeline events into immutable,
reproducible as-of snapshots. It never resolves identities or invents events.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime, timezone
import hashlib, json
from typing import Any, Iterable, Mapping

EVENT_REQUIRED=("event_id","event_type","effective_at","published_at",
                "source_provider","source_record_id")
ALLOWED_EVENT_TYPES={"roster_join","roster_exit","trade","waiver","signing",
 "role_change","starter_change","injury_report","availability_change",
 "return_from_absence","minutes_restriction","suspension","retirement",
 "coach_change","system_change","other"}

def _dt(value: Any):
    if not isinstance(value,str) or not value: return None
    try:
        d=datetime.fromisoformat(value.replace("Z","+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError: return None

def _canonical(value: Any) -> bytes:
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                      default=str).encode("utf-8")

def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()

def validate_timeline_event(event: Mapping[str,Any]) -> dict[str,Any]:
    missing=[k for k in EVENT_REQUIRED if event.get(k) in (None,"")]
    if missing: raise ValueError("missing_event_fields:"+",".join(missing))
    if event["event_type"] not in ALLOWED_EVENT_TYPES: raise ValueError("unknown_event_type")
    for key in ("effective_at","published_at"):
        if _dt(event.get(key)) is None: raise ValueError("invalid_event_timestamp:"+key)
    if event.get("ingested_at") is not None and _dt(event["ingested_at"]) is None:
        raise ValueError("invalid_event_timestamp:ingested_at")
    if event.get("valid_to") is not None:
        end=_dt(event["valid_to"]); start=_dt(event["effective_at"])
        if end is None or end<=start: raise ValueError("invalid_event_validity_interval")
    if event.get("confidence") is not None:
        c=event["confidence"]
        if isinstance(c,bool) or not isinstance(c,(int,float)) or not 0<=c<=1:
            raise ValueError("invalid_event_confidence")
    out=dict(event)
    out["event_hash"]=_hash({k:v for k,v in event.items() if k not in {"event_hash","batch_id"}})
    return out

def point_in_time_events(events: Iterable[Mapping[str,Any]], *, as_of_utc: str,
                         entity_id: str | None=None) -> dict[str,Any]:
    cutoff=_dt(as_of_utc)
    if cutoff is None: raise ValueError("invalid_as_of_utc")
    valid=[]; rejected=[]; seen={}
    for i,raw in enumerate(events):
        try: e=validate_timeline_event(raw)
        except (ValueError,TypeError) as exc:
            rejected.append({"index":i,"reason":str(exc)}); continue
        if entity_id is not None and str(e.get("player_id") or e.get("team_id"))!=str(entity_id):
            continue
        effective=_dt(e["effective_at"]); published=_dt(e["published_at"])
        ingested=_dt(e.get("ingested_at")) if e.get("ingested_at") else published
        if effective>cutoff or published>cutoff or ingested>cutoff: continue
        key=(str(e["source_provider"]),str(e["source_record_id"]),e["event_hash"])
        seen.setdefault(key,e)
    selected=list(seen.values())
    selected.sort(key=lambda e:(_dt(e["effective_at"]),str(e["event_id"]),e["event_hash"]))
    by_entity=defaultdict(list)
    for e in selected:
        for kind,key in (("player",e.get("player_id")),("team",e.get("team_id"))):
            if key is not None: by_entity[(kind,str(key))].append(e)
    conflicts=[]
    by_event_id=defaultdict(list)
    for e in selected: by_event_id[str(e["event_id"])].append(e)
    for eid,versions in by_event_id.items():
        if len({v["event_hash"] for v in versions})>1:
            conflicts.append({"event_id":eid,"versions":len(versions),
                              "resolution":"REQUIRES_SOURCE_RECONCILIATION"})
    return {"events":selected,"event_count":len(selected),"rejected":rejected,
      "conflicts":conflicts,"by_entity":{f"{k[0]}:{k[1]}":v for k,v in by_entity.items()},
      "cutoff_policy":"EFFECTIVE_PUBLISHED_AND_INGESTED_NO_LATER_THAN_CUTOFF"}

def build_memory_snapshot(facts: Iterable[Mapping[str,Any]], *,
    events: Iterable[Mapping[str,Any]]=(), as_of_utc: str,
    source_manifest_ids: Iterable[str]=(), feature_set_version: str="jupiter-1.0.0-candidate") -> dict[str,Any]:
    from engine.historical_store import point_in_time_facts
    cutoff=_dt(as_of_utc)
    if cutoff is None: raise ValueError("invalid_as_of_utc")
    eligible=point_in_time_facts(facts,as_of_utc=as_of_utc)
    event_view=point_in_time_events(events,as_of_utc=as_of_utc)
    fact_hashes=sorted({_hash({k:v for k,v in row.items() if k!="snapshot_hash"}) for row in eligible})
    event_hashes=sorted(e["event_hash"] for e in event_view["events"])
    manifest_ids=sorted(set(map(str,source_manifest_ids)))
    fingerprint=_hash({"as_of_utc":cutoff.isoformat(),"fact_hashes":fact_hashes,
       "event_hashes":event_hashes,"source_manifest_ids":manifest_ids,
       "feature_set_version":feature_set_version})
    return {"memory_version":"jupiter-memory-1.0","as_of_utc":cutoff.isoformat(),
      "facts":eligible,"events":event_view["events"],
      "fact_count":len(eligible),"event_count":event_view["event_count"],
      "fact_hashes":fact_hashes,"event_hashes":event_hashes,
      "source_manifest_ids":manifest_ids,"feature_set_version":feature_set_version,
      "snapshot_fingerprint":fingerprint,
      "quality":{"scope":"ONLY_SUPPLIED_VALIDATED_FACTS_AND_EVENTS",
        "league_completeness":"NOT_ESTABLISHED",
        "event_conflicts":len(event_view["conflicts"]),
        "rejected_events":len(event_view["rejected"])},
      "immutability_policy":"REBUILDING_SAME_INPUTS_AND_CUTOFF_MUST_REPRODUCE_FINGERPRINT"}
