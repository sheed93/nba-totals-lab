"""Run a raw-only JUPITER pilot audit on the pinned SportsDataverse files.

The script archives exact raw Parquet bytes and emits coverage/quality reports.
It does not normalize identities, create player facts, calculate predictions,
or claim complete season coverage.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.jupiter_archive import JupiterArchive
from engine.jupiter_dataset_audit import (
    audit_sportsdataverse_player_boxscores,
    audit_sportsdataverse_schedule,
    audit_sportsdataverse_team_boxscores,
)
from engine.jupiter_file_ingest import parse_local_payload

DEFAULT_INPUT = ROOT / "data" / "raw" / "sportsdataverse" / "pilot_2024_25"


def _season_matches(row: dict[str, Any], season: int) -> bool:
    return str(row.get("season")) == str(season) and str(row.get("season_type_id")) == "2"


def _archive_raw_once(archive: JupiterArchive, parsed: dict[str, Any]) -> dict[str, Any]:
    manifest = parsed["manifest"]
    with sqlite3.connect(archive.path) as db:
        existing = db.execute(
            "SELECT payload_sha256 FROM ingestion_batches WHERE batch_id=?",
            (manifest["batch_id"],),
        ).fetchone()
    if existing:
        if existing[0] != manifest["raw_payload_sha256"]:
            raise ValueError("existing_batch_payload_hash_mismatch")
        return {"batch_id": manifest["batch_id"], "status": "ALREADY_ARCHIVED_VERIFIED"}
    return archive.ingest_batch(
        manifest=manifest,
        raw_payload=parsed["raw_payload_bytes"],
        facts=(),
        source_record_count=manifest["record_count"],
    )


def run_pilot(*, input_dir: Path, archive_path: Path, ingested_at_utc: str,
              season: int, start_date: str, end_date: str) -> dict[str, Any]:
    start = datetime.fromisoformat(start_date).date()
    end = datetime.fromisoformat(end_date).date()
    if end < start:
        raise ValueError("end_date_before_start_date")

    definitions = (
        ("nba_stats_schedule_master.parquet", "schedule_master"),
        ("player_boxscores_2025.parquet", "player_game_boxscore"),
        ("team_boxscores_2025.parquet", "team_game_boxscore"),
    )
    source_manifest_path = input_dir / "download_manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8")) if source_manifest_path.exists() else None
    source_assets = {item["name"]: item for item in (source_manifest or {}).get("assets", [])}
    parsed_assets: dict[str, dict[str, Any]] = {}
    for file_name, resource in definitions:
        raw = (input_dir / file_name).read_bytes()
        parsed = parse_local_payload(
            raw,
            file_format="parquet",
            ingested_at_utc=ingested_at_utc,
            provider_label="sportsdataverse_nba_stats",
            resource=resource,
            file_name=file_name,
        )
        source_asset = source_assets.get(file_name)
        if source_asset:
            parsed["manifest"]["source_url"] = source_asset.get("url")
            parsed["manifest"]["source_git_blob_sha1"] = source_asset.get("git_blob_sha1")
            parsed["manifest"]["source_last_modified"] = source_asset.get("last_modified")
            parsed["manifest"]["source_etag"] = source_asset.get("etag")
        parsed_assets[resource] = parsed

    archive_path.parent.mkdir(parents=True, exist_ok=True)
    archive = JupiterArchive(archive_path)
    archive_receipts = {
        resource: _archive_raw_once(archive, parsed)
        for resource, parsed in parsed_assets.items()
    }

    schedule_all = parsed_assets["schedule_master"]["rows"]
    schedule_window = []
    for row in schedule_all:
        if not _season_matches(row, season):
            continue
        game_time = str(row.get("game_date_time_utc") or "")
        if len(game_time) < 10:
            continue
        try:
            game_day = datetime.fromisoformat(game_time.replace("Z", "+00:00")).date()
        except ValueError:
            continue
        if start <= game_day <= end:
            schedule_window.append(row)

    if not schedule_window:
        raise ValueError("no_schedule_games_in_selected_window")
    game_ids = {str(row["game_id"]) for row in schedule_window if row.get("game_id") not in (None, "")}

    player_all = parsed_assets["player_game_boxscore"]["rows"]
    player_window = [row for row in player_all if str(row.get("game_id")) in game_ids]
    team_all = parsed_assets["team_game_boxscore"]["rows"]
    team_window = [row for row in team_all if str(row.get("game_id")) in game_ids]

    schedule_audit = audit_sportsdataverse_schedule(schedule_window)
    player_audit = audit_sportsdataverse_player_boxscores(player_window)
    team_audit = audit_sportsdataverse_team_boxscores(team_window)

    schedule_ids = {str(row["game_id"]) for row in schedule_window}
    player_game_ids = {str(row["game_id"]) for row in player_window if row.get("game_id") not in (None, "")}
    team_game_ids = {str(row["game_id"]) for row in team_window if row.get("game_id") not in (None, "")}
    player_flag_expected = {str(row["game_id"]) for row in schedule_window if row.get("in_player_boxscores") is True}
    team_flag_expected = {str(row["game_id"]) for row in schedule_window if row.get("in_team_boxscores") is True}

    presence_check = {
        "schedule_game_count": len(schedule_ids),
        "player_game_ids_observed": len(player_game_ids),
        "team_game_ids_observed": len(team_game_ids),
        "schedule_flags_player_true": len(player_flag_expected),
        "schedule_flags_team_true": len(team_flag_expected),
        "player_flag_true_but_no_player_rows": sorted(player_flag_expected - player_game_ids),
        "team_flag_true_but_no_team_rows": sorted(team_flag_expected - team_game_ids),
        "player_rows_where_schedule_flag_false": sorted(player_game_ids - player_flag_expected),
        "team_rows_where_schedule_flag_false": sorted(team_game_ids - team_flag_expected),
        "schedule_games_without_player_boxscore_flag": len(schedule_ids - player_flag_expected),
        "schedule_games_without_team_boxscore_flag": len(schedule_ids - team_flag_expected),
    }

    audit_statuses = [schedule_audit["status"], player_audit["status"], team_audit["status"]]
    consistency_problems = any(
        presence_check[key]
        for key in (
            "player_flag_true_but_no_player_rows",
            "team_flag_true_but_no_team_rows",
            "player_rows_where_schedule_flag_false",
            "team_rows_where_schedule_flag_false",
        )
    )
    if consistency_problems or any(status != "RAW_SCHEMA_AUDIT_PASSED" for status in audit_statuses):
        overall = "RAW_PILOT_REVIEW_REQUIRED"
    elif any(presence_check[key] for key in ("schedule_games_without_player_boxscore_flag", "schedule_games_without_team_boxscore_flag")):
        overall = "RAW_PILOT_AUDITED_WITH_MEASURED_SOURCE_GAPS"
    else:
        overall = "RAW_PILOT_AUDIT_PASSED_NO_NORMALIZATION"

    return {
        "report_version": "jupiter-sportsdataverse-raw-pilot-1.0",
        "provider": "sportsdataverse_nba_stats",
        "season_ending_year": season,
        "date_window_utc": {"start": start.isoformat(), "end": end.isoformat()},
        "overall_status": overall,
        "raw_only": True,
        "normalization_performed": False,
        "prediction_or_model_calculation_performed": False,
        "source_download_manifest": source_manifest,
        "archive_receipts": archive_receipts,
        "assets": {
            resource: {
                "file_name": parsed["manifest"]["source_file_name"],
                "raw_payload_sha256": parsed["manifest"]["raw_payload_sha256"],
                "raw_byte_count": parsed["parse_audit"]["raw_byte_count"],
                "source_record_count": parsed["manifest"]["record_count"],
                "columns": parsed["parse_audit"].get("columns", []),
            }
            for resource, parsed in parsed_assets.items()
        },
        "window_counts": {
            "schedule_rows": len(schedule_window),
            "player_boxscore_rows": len(player_window),
            "team_boxscore_rows": len(team_window),
        },
        "schedule_audit": schedule_audit,
        "player_boxscore_audit": player_audit,
        "team_boxscore_audit": team_audit,
        "presence_consistency": presence_check,
        "interpretation": "Observed rows and source-published presence flags only. No expected league coverage is inferred beyond the selected schedule master window.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--archive", type=Path, default=ROOT / "data" / "archive" / "jupiter_sportsdataverse_pilot_2024_25.sqlite3")
    parser.add_argument("--report", type=Path, default=ROOT / "data" / "reports" / "jupiter_sportsdataverse_pilot_2024_25.json")
    parser.add_argument("--ingested-at-utc", required=True, help="timezone-aware ISO-8601 ingestion timestamp")
    parser.add_argument("--season-ending-year", type=int, default=2025)
    parser.add_argument("--start-date", default="2024-10-22")
    parser.add_argument("--end-date", default="2024-11-30")
    args = parser.parse_args()

    result = run_pilot(
        input_dir=args.input_dir,
        archive_path=args.archive,
        ingested_at_utc=args.ingested_at_utc,
        season=args.season_ending_year,
        start_date=args.start_date,
        end_date=args.end_date,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"overall_status": result["overall_status"], "report": str(args.report),
                      "window_counts": result["window_counts"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
