"""Probe NBA Stats and ESPN play-by-play schemas for one open steals conflict.

This is a schema/evidence probe only. It preserves source rows and does not
assign steal credit, reconcile events, or choose a provider.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pyarrow.parquet as pq

from engine.jupiter_archive import JupiterArchive
from engine.jupiter_file_ingest import parse_local_payload

NBA_DIR = ROOT / "data" / "raw" / "sportsdataverse" / "pilot_2024_25"
ESPN_DIR = ROOT / "data" / "raw" / "sportsdataverse" / "espn_crosscheck_2024_25"
ARCHIVE = ROOT / "data" / "archive" / "jupiter_sportsdataverse_pilot_2024_25.sqlite3"
REPORT = ROOT / "data" / "reports" / "jupiter_pbp_conflict_probe_2024_25.json"

TARGET = {
    "nba_game_id": "0022400802",
    "nba_player_id": "1630572",
    "espn_game_id": "401705368",
    "espn_athlete_id": "4278580",
}


def _archive_raw(archive: JupiterArchive, path: Path, provider: str,
                 resource: str, ingested_at_utc: str, manifest_assets: dict) -> dict:
    raw = path.read_bytes()
    parsed = parse_local_payload(
        raw,
        file_format="parquet",
        ingested_at_utc=ingested_at_utc,
        provider_label=provider,
        resource=resource,
        file_name=path.name,
    )
    source_asset = manifest_assets.get(path.name, {})
    for target_field, source_field in (
        ("source_url", "url"),
        ("source_git_blob_sha1", "git_blob_sha1"),
        ("source_last_modified", "last_modified"),
        ("source_etag", "etag"),
    ):
        parsed["manifest"][target_field] = source_asset.get(source_field)
    batch_id = parsed["manifest"]["batch_id"]
    with sqlite3.connect(archive.path) as db:
        existing = db.execute(
            "SELECT payload_sha256 FROM ingestion_batches WHERE batch_id=?",
            (batch_id,),
        ).fetchone()
    if existing:
        if existing[0] != parsed["manifest"]["raw_payload_sha256"]:
            raise ValueError("existing_batch_payload_hash_mismatch:" + path.name)
        return {"batch_id": batch_id, "status": "ALREADY_ARCHIVED_VERIFIED"}
    return archive.ingest_batch(
        manifest=parsed["manifest"],
        raw_payload=raw,
        facts=(),
        source_record_count=parsed["manifest"]["record_count"],
    )


def _clock_seconds(value: Any) -> int | None:
    if value in (None, ""):
        return None
    raw = str(value).strip()
    simple = re.fullmatch(r"(\d{1,2}):(\d{2})", raw)
    if simple:
        minutes, seconds = int(simple.group(1)), int(simple.group(2))
        return minutes * 60 + seconds if seconds < 60 else None
    iso = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", raw.upper())
    if iso and any(iso.groups()):
        return int(round(
            int(iso.group(1) or 0) * 3600
            + int(iso.group(2) or 0) * 60
            + float(iso.group(3) or 0)
        ))
    return None


def _probe(path: Path, game_id: str, player_id: str) -> dict[str, Any]:
    parquet = pq.ParquetFile(path)
    schema = parquet.schema_arrow
    names = schema.names
    game_candidates = [name for name in names if name.lower() in {"game_id", "gameid"}]
    game_field = game_candidates[0] if game_candidates else None
    player_fields = [
        name for name in names
        if (
            name.lower() in {"person_id", "player_id", "athlete_id"}
            or (
                ("player" in name.lower() or "athlete" in name.lower() or "person" in name.lower())
                and "id" in name.lower()
            )
        )
    ]
    steal_flag_fields = [name for name in names if name.lower() in {"is_steal", "steal"}]
    steal_credit_fields = [
        name for name in names
        if "steal" in name.lower() and "player" in name.lower() and "id" in name.lower()
    ]
    text_fields = [
        name for name in names
        if any(token in name.lower() for token in ("description", "text", "action", "type"))
    ]
    period_fields = [name for name in names if name.lower() in {"period", "period_number", "qtr"}]
    clock_fields = [name for name in names if name.lower() in {"clock", "clock_display_value", "time"}]
    period_field = period_fields[0] if period_fields else None
    scan_columns = list(dict.fromkeys(
        [field for field in (
            [game_field] + player_fields + steal_flag_fields + steal_credit_fields
            + text_fields + period_fields + clock_fields
        ) if field is not None]
    ))
    game_rows = []
    if game_field is not None:
        for batch in parquet.iter_batches(batch_size=65536, columns=scan_columns):
            for row in batch.to_pylist():
                if str(row.get(game_field)) == str(game_id):
                    game_rows.append(row)

    player_event_rows = []
    steal_text_rows = []
    steal_flag_rows = []
    target_steal_credit_rows = []
    clock_context_rows = []
    clock_targets = {"9:50": 590, "3:29": 209}
    clock_context_tolerance_seconds = 5
    for row in game_rows:
        player_hit = any(str(row.get(field)) == str(player_id) for field in player_fields)
        steal_flag = any(row.get(field) is True for field in steal_flag_fields)
        explicit_credit_hit = any(
            str(row.get(field)) == str(player_id) for field in steal_credit_fields
        )
        person_id_steal_candidate = (
            "person_id" in names
            and str(row.get("person_id")) == str(player_id)
            and steal_flag
        )
        text_blob = " | ".join(
            str(row.get(field) or "") for field in text_fields
        ).lower()
        if player_hit:
            player_event_rows.append(row)
        if steal_flag:
            steal_flag_rows.append(row)
        if explicit_credit_hit or person_id_steal_candidate:
            target_steal_credit_rows.append(row)
        if "steal" in text_blob:
            steal_text_rows.append(row)
        period_value = row.get(period_field) if period_field else None
        try:
            period_number = int(period_value) if period_value is not None else None
        except (TypeError, ValueError):
            period_number = None
        row_clock_seconds = {
            seconds for field in clock_fields
            if (seconds := _clock_seconds(row.get(field))) is not None
        }
        matched_clock_targets = [
            label for label, target_seconds in clock_targets.items()
            if any(abs(seconds - target_seconds) <= clock_context_tolerance_seconds
                   for seconds in row_clock_seconds)
        ]
        if period_number == 4 and matched_clock_targets:
            clock_context_rows.append({
                **row,
                "_matched_target_clocks": matched_clock_targets,
            })

    def compact(rows: list[dict[str, Any]], limit: int = 100) -> list[dict[str, Any]]:
        return [{key: value for key, value in row.items()
                 if value is not None and value != ""}
                for row in rows[:limit]]

    return {
        "file_name": path.name,
        "byte_count": path.stat().st_size,
        "row_count_total": parquet.metadata.num_rows,
        "schema": [{"name": field.name, "type": str(field.type)}
                   for field in schema],
        "game_id_field": game_field,
        "player_id_candidate_fields": player_fields,
        "steal_flag_fields": steal_flag_fields,
        "steal_credit_candidate_fields": steal_credit_fields,
        "text_candidate_fields": text_fields,
        "period_field": period_field,
        "clock_fields": clock_fields,
        "clock_context_targets_period_4": sorted(clock_targets),
        "clock_context_tolerance_seconds": clock_context_tolerance_seconds,
        "clock_context_row_count": len(clock_context_rows),
        "clock_context_samples": compact(clock_context_rows, limit=100), 
        "target_game_row_count": len(game_rows),
        "target_player_event_row_count": len(player_event_rows),
        "steal_flag_event_row_count": len(steal_flag_rows),
        "target_player_steal_credit_candidate_row_count": len(target_steal_credit_rows),
        "steal_text_event_row_count": len(steal_text_rows),
        "target_player_event_samples": compact(player_event_rows),
        "target_player_steal_credit_candidate_samples": compact(target_steal_credit_rows),
        "steal_flag_event_samples": compact(steal_flag_rows),
        "steal_text_event_samples": compact(steal_text_rows),
        "steal_credit_interpretation": (
            "EXPLICIT_STEAL_PLAYER_ID" if steal_credit_fields
            else "PERSON_ID_WITH_IS_STEAL_FLAG_CANDIDATE_NOT_CONFIRMED"
            if "person_id" in names and steal_flag_fields
            else "NO_EXPLICIT_STEAL_CREDIT_FIELD_FOUND"
        ),
        "interpretation": "RAW_EVENT_EVIDENCE_ONLY_NO_STEAL_ATTRIBUTION_DECISION",
    }


def run(ingested_at_utc: str) -> dict[str, Any]:
    nba_manifest = json.loads((NBA_DIR / "download_manifest.json").read_text(encoding="utf-8"))
    espn_manifest = json.loads((ESPN_DIR / "download_manifest.json").read_text(encoding="utf-8"))
    nba_assets = {item["name"]: item for item in nba_manifest.get("assets", [])}
    espn_assets = {item["name"]: item for item in espn_manifest.get("assets", [])}

    nba_path = NBA_DIR / "nba_play_by_play_2025.parquet"
    espn_path = ESPN_DIR / "play_by_play_2025.parquet"
    archive = JupiterArchive(ARCHIVE)
    receipts = {
        "nba_stats_pbp": _archive_raw(
            archive, nba_path, "sportsdataverse_nba_stats", "nba_stats_play_by_play",
            ingested_at_utc, nba_assets
        ),
        "espn_pbp": _archive_raw(
            archive, espn_path, "sportsdataverse_espn_nba", "espn_play_by_play",
            ingested_at_utc, espn_assets
        ),
    }
    report = {
        "report_version": "jupiter-pbp-conflict-probe-1.0",
        "ingested_at_utc": ingested_at_utc,
        "target": TARGET,
        "raw_archive_receipts": receipts,
        "nba_stats": _probe(nba_path, TARGET["nba_game_id"], TARGET["nba_player_id"]),
        "espn": _probe(espn_path, TARGET["espn_game_id"], TARGET["espn_athlete_id"]),
        "decision": "SCHEMA_AND_EVENT_PROBE_ONLY_NO_SOURCE_WINNER",
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ingested-at-utc", required=True)
    args = parser.parse_args()
    report = run(args.ingested_at_utc)
    print(json.dumps({
        "report_path": str(REPORT),
        "target": TARGET,
        "nba_stats": {
            "total_rows": report["nba_stats"]["row_count_total"],
            "game_rows": report["nba_stats"]["target_game_row_count"],
            "player_event_rows": report["nba_stats"]["target_player_event_row_count"],
            "steal_text_rows": report["nba_stats"]["steal_text_event_row_count"],
            "steal_flag_rows": report["nba_stats"]["steal_flag_event_row_count"],
            "target_player_steal_credit_candidates": report["nba_stats"]["target_player_steal_credit_candidate_row_count"],
            "steal_credit_interpretation": report["nba_stats"]["steal_credit_interpretation"],
            "clock_context_rows": report["nba_stats"]["clock_context_row_count"],
            "clock_context_samples": report["nba_stats"]["clock_context_samples"],
            "schema": report["nba_stats"]["schema"],
            "player_id_fields": report["nba_stats"]["player_id_candidate_fields"],
            "text_fields": report["nba_stats"]["text_candidate_fields"],
            "target_player_event_samples": report["nba_stats"]["target_player_event_samples"],
            "target_player_steal_credit_candidate_samples": report["nba_stats"]["target_player_steal_credit_candidate_samples"],
            "clock_context_samples": report["nba_stats"]["clock_context_samples"],
            "steal_text_event_samples": report["nba_stats"]["steal_text_event_samples"],
        },
        "espn": {
            "total_rows": report["espn"]["row_count_total"],
            "game_rows": report["espn"]["target_game_row_count"],
            "player_event_rows": report["espn"]["target_player_event_row_count"],
            "steal_text_rows": report["espn"]["steal_text_event_row_count"],
            "steal_flag_rows": report["espn"]["steal_flag_event_row_count"],
            "target_player_steal_credit_candidates": report["espn"]["target_player_steal_credit_candidate_row_count"],
            "steal_credit_interpretation": report["espn"]["steal_credit_interpretation"],
            "clock_context_rows": report["espn"]["clock_context_row_count"],
            "clock_context_samples": report["espn"]["clock_context_samples"],
            "schema": report["espn"]["schema"],
            "player_id_fields": report["espn"]["player_id_candidate_fields"],
            "text_fields": report["espn"]["text_candidate_fields"],
            "target_player_event_samples": report["espn"]["target_player_event_samples"],
            "target_player_steal_credit_candidate_samples": report["espn"]["target_player_steal_credit_candidate_samples"],
            "clock_context_samples": report["espn"]["clock_context_samples"],
            "steal_text_event_samples": report["espn"]["steal_text_event_samples"],
        },
        "decision": report["decision"],
    }, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
