"""JUPITER 1.0 orchestration: captured batch -> reader -> historical facts.

No HTTP, credentials, fuzzy identity resolution, or automatic conflict winner.
The caller must provide exact raw payload bytes and a reviewed provider field map.
"""
from __future__ import annotations
import hashlib
from typing import Any, Mapping, Sequence

from engine.source_contracts import validate_ingestion_manifest
from engine.player_game_reader import normalize_player_game_rows
from engine.historical_store import deduplicate_facts, coverage_report

def ingest_player_game_batch(
    *, manifest: Mapping[str, Any], raw_payload_bytes: bytes,
    rows: Sequence[Mapping[str, Any]], field_map: Mapping[str, Any],
    player_registry: Mapping[str, Any], team_registry: Mapping[str, Any],
    archive: Any | None=None, timeline_events: Sequence[Mapping[str,Any]]=(),
    schedule_observations: Sequence[Mapping[str,Any]]=(), team_game_scores: Sequence[Mapping[str,Any]]=(),
) -> dict[str, Any]:
    checked = validate_ingestion_manifest(manifest)
    if not isinstance(raw_payload_bytes, bytes):
        raise TypeError("raw_payload_bytes_must_be_bytes")
    actual_hash = hashlib.sha256(raw_payload_bytes).hexdigest()
    if actual_hash != checked["raw_payload_sha256"].lower():
        raise ValueError("raw_payload_hash_mismatch")
    if checked["record_count"] != len(rows):
        raise ValueError("manifest_record_count_mismatch")
    if checked["status"] not in {"FETCHED", "EMPTY"}:
        raise ValueError("batch_status_not_ingestable")
    parsed = normalize_player_game_rows(
        rows, provider=checked["provider"], field_map=field_map,
        player_registry=player_registry, team_registry=team_registry,
        ingested_at_utc=checked["fetched_at_utc"],
        raw_payload_hash=actual_hash,
    )
    deduped = deduplicate_facts(parsed["facts"])
    audit = coverage_report(deduped["facts"])
    archive_receipt = None
    if archive is not None:
        archive_receipt = archive.ingest_batch(manifest=checked, raw_payload=raw_payload_bytes,
            facts=deduped["facts"], events=timeline_events, schedule_observations=schedule_observations, team_game_scores=team_game_scores,
            quarantine_rows=parsed["rejected_rows"]+deduped["rejected"], source_record_count=len(rows))
    return {
        "batch_id": checked["batch_id"],
        "ingestion_status": "ACCEPTED" if not parsed["rejected_rows"] and not deduped["conflicts"] else "REVIEW_REQUIRED",
        "facts": deduped["facts"],
        "accepted_rows": parsed["accepted_rows"],
        "quarantined_rows": parsed["rejected_rows"]+deduped["rejected"],
        "duplicate_conflicts": deduped["conflicts"],
        "coverage_audit": audit,
        "archive_receipt": archive_receipt,
        "stages": {
            "manifest": "VALIDATED", "raw_hash": "VERIFIED",
            "reader": parsed["status"], "identity": parsed["identity_policy"],
            "deduplication": deduped["status"], "coverage": audit["status"],
        },
    }
