"""Provider-neutral ingestion contracts for JUPITER.

Raw payloads stay immutable and provider-specific. This module validates manifests;
it does not fetch data, resolve identities, or merge provider records.
"""
from __future__ import annotations
from datetime import datetime
from typing import Any, Mapping
import re

HASH_RE = re.compile(r"^[a-f0-9]{64}$")

def _iso(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("missing_or_invalid:" + field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid_timestamp:" + field) from exc
    if parsed.tzinfo is None:
        raise ValueError("timezone_required:" + field)
    return value

def validate_ingestion_manifest(record: Mapping[str, Any]) -> dict[str, Any]:
    required = ("batch_id", "provider", "resource", "request_fingerprint",
                "fetched_at_utc", "raw_payload_sha256", "record_count",
                "schema_version", "adapter_version", "status")
    for field in required:
        if record.get(field) in (None, ""):
            raise ValueError("missing_required_field:" + field)
    for field in ("fetched_at_utc",):
        _iso(record[field], field)
    for field in ("source_updated_at_utc", "source_published_at_utc"):
        if record.get(field) is not None:
            _iso(record[field], field)
    for field in ("raw_payload_sha256", "request_fingerprint"):
        if not isinstance(record[field], str) or not HASH_RE.fullmatch(record[field].lower()):
            raise ValueError("invalid_sha256:" + field)
    count = record["record_count"]
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("invalid_record_count")
    allowed = {"FETCHED", "EMPTY", "FAILED", "QUARANTINED"}
    if record["status"] not in allowed:
        raise ValueError("invalid_batch_status")
    if record["status"] == "FAILED" and count != 0:
        raise ValueError("failed_batch_cannot_claim_records")
    return dict(record)

def compare_provider_observations(observations: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Group same canonical entity observations; never choose a winning provider."""
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for item in observations:
        for key in ("entity_type", "canonical_entity_id", "fact_key", "value_hash", "provider"):
            if item.get(key) in (None, ""):
                raise ValueError("missing_observation_field:" + key)
        key = (item["entity_type"], item["canonical_entity_id"], item["fact_key"])
        groups.setdefault(key, []).append(dict(item))
    output = []
    for key, rows in sorted(groups.items(), key=lambda pair: tuple(map(str, pair[0]))):
        values = {row["value_hash"] for row in rows}
        output.append({
            "entity_type": key[0], "canonical_entity_id": key[1], "fact_key": key[2],
            "observations": rows,
            "providers": sorted({row["provider"] for row in rows}),
            "status": "AGREEMENT" if len(values) == 1 else "CONFLICT",
            "resolution": "NO_AUTOMATIC_WINNER" if len(values) > 1 else "CONSISTENT_OBSERVATIONS",
        })
    return {"groups": output, "conflict_count": sum(g["status"] == "CONFLICT" for g in output)}
