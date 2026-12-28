"""JUPITER 1.1 multi-source evidence comparison.

Observations are compared at canonical entity + fact + point-in-time scope.
The layer preserves every source observation and never elects a winner.
Source reliability must be measured per field and time period before it can
influence a forecast; provider names are not hard-coded into scoring weights.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping
import hashlib, json

def _dt(value: Any):
    if not isinstance(value,str) or not value: return None
    try:
        out=datetime.fromisoformat(value.replace("Z","+00:00"))
        return out if out.tzinfo else None
    except ValueError: return None

def _canonical(value: Any) -> str:
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode()).hexdigest()

def compare_evidence(observations: Iterable[Mapping[str,Any]], *, as_of_utc: str) -> dict[str,Any]:
    """Group eligible source observations without collapsing disagreements."""
    cutoff=_dt(as_of_utc)
    if cutoff is None: raise ValueError("invalid_as_of_utc")
    groups={}; excluded=[]
    required=("entity_type","canonical_entity_id","fact_key","provider","value")
    for index,raw in enumerate(observations):
        missing=[k for k in required if raw.get(k) is None or raw.get(k)==""]
        if missing:
            excluded.append({"index":index,"reason":"missing:"+",".join(missing)}); continue
        published=_dt(raw.get("source_published_at"))
        ingested=_dt(raw.get("ingested_at_utc"))
        effective=_dt(raw.get("effective_at") or raw.get("game_date_utc"))
        if not published or not ingested or not effective:
            excluded.append({"index":index,"reason":"missing_or_invalid_temporal_provenance"}); continue
        if published>cutoff or ingested>cutoff or effective>cutoff:
            excluded.append({"index":index,"reason":"NOT_KNOWN_AS_OF_CUTOFF"}); continue
        row=dict(raw); row["value_hash"]=_hash(raw["value"])
        key=(str(raw["entity_type"]),str(raw["canonical_entity_id"]),str(raw["fact_key"]))
        groups.setdefault(key,[]).append(row)
    result=[]
    for key,rows in sorted(groups.items()):
        values={}
        for row in rows: values.setdefault(row["value_hash"],[]).append(row)
        providers=sorted({r["provider"] for r in rows})
        if len(values)==1: status="AGREEMENT" if len(providers)>1 else "SINGLE_SOURCE"
        else: status="CONFLICT"
        result.append({"entity_type":key[0],"canonical_entity_id":key[1],"fact_key":key[2],
            "observations":rows,"providers":providers,"distinct_value_count":len(values),
            "status":status,"resolution":"NO_AUTOMATIC_WINNER",
            "source_count":len(providers)})
    return {"as_of_utc":cutoff.isoformat(),"groups":result,
        "agreement_count":sum(g["status"]=="AGREEMENT" for g in result),
        "conflict_count":sum(g["status"]=="CONFLICT" for g in result),
        "single_source_count":sum(g["status"]=="SINGLE_SOURCE" for g in result),
        "excluded_observation_count":len(excluded),"excluded_observations":excluded,
        "policy":"PRESERVE_SOURCE_OBSERVATIONS_NO_AUTOMATIC_WINNER"}

def source_quality_profile(observations: Iterable[Mapping[str,Any]]) -> dict[str,Any]:
    """Descriptive provider coverage; not a reliability score or prediction weight."""
    stats={}
    for row in observations:
        provider=str(row.get("provider") or "UNKNOWN")
        s=stats.setdefault(provider,{"observations":0,"fields":set(),"entities":set(),"missing_value_count":0})
        s["observations"]+=1
        s["fields"].add(str(row.get("fact_key") or "UNKNOWN"))
        s["entities"].add(str(row.get("canonical_entity_id") or "UNKNOWN"))
        if row.get("value") is None: s["missing_value_count"]+=1
    return {"providers":[{"provider":p,"observations":v["observations"],
        "distinct_fields":len(v["fields"]),"distinct_entities":len(v["entities"]),
        "missing_value_count":v["missing_value_count"],
        "reliability_weight":None,"status":"COVERAGE_ONLY_NOT_RELIABILITY"} for p,v in sorted(stats.items())],
        "policy":"DO_NOT_INFER_RELIABILITY_FROM_VOLUME"}
