"""Run the exact-ID ESPN cross-check for NBA Stats M:60 minute anomalies."""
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
from engine.jupiter_espn_crosscheck import (
    audit_m60_minute_crosscheck,
    audit_team_steals_for_m60_games,
)
from engine.jupiter_espn_full_season import audit_full_season_player_boxscores
from engine.jupiter_file_ingest import parse_local_payload

NBA_DIR = ROOT / "data" / "raw" / "sportsdataverse" / "pilot_2024_25"
ESPN_DIR = ROOT / "data" / "raw" / "sportsdataverse" / "espn_crosscheck_2024_25"
ARCHIVE = ROOT / "data" / "archive" / "jupiter_sportsdataverse_pilot_2024_25.sqlite3"
REPORT = ROOT / "data" / "reports" / "jupiter_espn_m60_crosscheck_2024_25.json"


def _rows(path: Path) -> list[dict[str, Any]]:
    return pq.read_table(path).to_pylist()


def _is_m60(row: dict[str, Any]) -> bool:
    return re.fullmatch(r"\d+:60", str(row.get("minutes") or "").strip()) is not None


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
    for target, source in (
        ("source_url", "url"),
        ("source_git_blob_sha1", "git_blob_sha1"),
        ("source_last_modified", "last_modified"),
        ("source_etag", "etag"),
    ):
        parsed["manifest"][target] = source_asset.get(source)
    batch_id = parsed["manifest"]["batch_id"]
    with sqlite3.connect(archive.path) as db:
        existing = db.execute(
            "SELECT payload_sha256 FROM ingestion_batches WHERE batch_id=?",
            (batch_id,),
        ).fetchone()
    if existing:
        if existing[0] != parsed["manifest"]["raw_payload_sha256"]:
            raise ValueError("existing_batch_payload_hash_mismatch:" + path.name)
        return {
            "batch_id": batch_id,
            "status": "ALREADY_ARCHIVED_VERIFIED",
            "record_count": parsed["manifest"]["record_count"],
            "raw_payload_sha256": parsed["manifest"]["raw_payload_sha256"],
            "source_file": path.name,
        }
    receipt = archive.ingest_batch(
        manifest=parsed["manifest"],
        raw_payload=raw,
        facts=(),
        source_record_count=parsed["manifest"]["record_count"],
    )
    return {
        **receipt,
        "record_count": parsed["manifest"]["record_count"],
        "raw_payload_sha256": parsed["manifest"]["raw_payload_sha256"],
        "source_file": path.name,
    }


def _schedule_window(rows: list[dict[str, Any]], start: str, end: str) -> list[dict[str, Any]]:
    start_date, end_date = datetime.fromisoformat(start).date(), datetime.fromisoformat(end).date()
    result = []
    for row in rows:
        if str(row.get("season")) != "2025" or str(row.get("season_type_id")) != "2":
            continue
        stamp = str(row.get("game_date_time_utc") or "")
        try:
            day = datetime.fromisoformat(stamp.replace("Z", "+00:00")).date()
        except ValueError:
            continue
        if start_date <= day <= end_date:
            result.append(row)
    return result


def run(*, ingested_at_utc: str, start_date: str, end_date: str) -> dict[str, Any]:
    nba_manifest_path = NBA_DIR / "download_manifest.json"
    espn_manifest_path = ESPN_DIR / "download_manifest.json"
    nba_manifest = json.loads(nba_manifest_path.read_text(encoding="utf-8"))
    espn_manifest = json.loads(espn_manifest_path.read_text(encoding="utf-8"))
    nba_assets = {a["name"]: a for a in nba_manifest["assets"]}
    espn_assets = {a["name"]: a for a in espn_manifest["assets"]}

    nba_schedule_path = NBA_DIR / "nba_stats_schedule_master.parquet"
    nba_player_path = NBA_DIR / "player_boxscores_2025.parquet"
    nba_team_path = NBA_DIR / "team_boxscores_2025.parquet"
    espn_player_path = ESPN_DIR / "player_box_2025.parquet"
    espn_team_path = ESPN_DIR / "team_box_2025.parquet"
    schedule_crosswalk_path = ESPN_DIR / "nba_schedule_crosswalk_2025.parquet"
    player_crosswalk_path = ESPN_DIR / "nba_player_crosswalk_2025.parquet"
    team_crosswalk_path = ESPN_DIR / "nba_team_crosswalk_2025.parquet"

    archive = JupiterArchive(ARCHIVE)
    receipts = {}
    for path, provider, resource, manifest_assets in (
        (espn_player_path, "sportsdataverse_espn_nba", "espn_player_boxscore", espn_assets),
        (espn_team_path, "sportsdataverse_espn_nba", "espn_team_boxscore", espn_assets),
        (schedule_crosswalk_path, "sportsdataverse_espn_nba", "espn_schedule_crosswalk", espn_assets),
        (player_crosswalk_path, "sportsdataverse_espn_nba", "espn_player_crosswalk", espn_assets),
        (team_crosswalk_path, "sportsdataverse_espn_nba", "espn_team_crosswalk", espn_assets),
    ):
        receipts[resource] = _archive_raw(archive, path, provider, resource, ingested_at_utc, manifest_assets)

    nba_schedule = _rows(nba_schedule_path)
    selected_schedule = _schedule_window(nba_schedule, start_date, end_date)
    season_schedule = [
        row for row in nba_schedule
        if str(row.get("season")) == "2025" and str(row.get("season_type_id")) == "2"
    ]
    window_game_ids = {str(row["game_id"]) for row in selected_schedule
                       if row.get("game_id") not in (None, "")}
    season_game_ids = {str(row["game_id"]) for row in season_schedule
                       if row.get("game_id") not in (None, "")}
    nba_player_rows = _rows(nba_player_path)
    nba_team_rows = _rows(nba_team_path)
    nba_players_window = [
        row for row in nba_player_rows
        if str(row.get("game_id")) in window_game_ids
        and _is_m60(row)
    ]
    nba_players_full_season = [
        row for row in nba_player_rows
        if str(row.get("game_id")) in season_game_ids
        and str(row.get("minutes") or "").strip().endswith(":60")
    ]

    espn_players = _rows(espn_player_path)
    espn_team_rows = _rows(espn_team_path)
    schedule_crosswalk = _rows(schedule_crosswalk_path)
    player_crosswalk = _rows(player_crosswalk_path)
    team_crosswalk = _rows(team_crosswalk_path)
    selected_game_crosswalk = [
        row for row in schedule_crosswalk
        if str(row.get("nba_game_id")) in season_game_ids and str(row.get("season")) == "2025"
    ]
    espn_game_ids = {str(row.get("espn_game_id")) for row in selected_game_crosswalk
                     if row.get("espn_game_id") not in (None, "")}
    espn_players_season = [
        row for row in espn_players if str(row.get("game_id")) in espn_game_ids
    ]

    full_season_reconciliation = audit_full_season_player_boxscores(
        [row for row in nba_player_rows if str(row.get("game_id")) in season_game_ids],
        espn_players_window,
        selected_game_crosswalk,
        player_crosswalk,
        team_crosswalk,
        season=2025,
    )
    comparison = audit_m60_minute_crosscheck(
        nba_players_full_season,
        espn_players_season,
        selected_game_crosswalk,
        player_crosswalk,
        team_crosswalk,
        season=2025,
    )
    team_steals_audit = audit_team_steals_for_m60_games(
        nba_players_full_season,
        [row for row in nba_player_rows if str(row.get("game_id")) in season_game_ids],
        espn_players_season,
        nba_team_rows,
        espn_team_rows,
        selected_game_crosswalk,
        team_crosswalk,
        nba_schedule_rows=nba_schedule,
        player_crosswalk=player_crosswalk,
        season=2025,
    )
    report = {
        "report_version": "jupiter-espn-m60-crosscheck-1.0",
        "provider": "sportsdataverse_espn_nba",
        "ingested_at_utc": ingested_at_utc,
        "date_window_utc": {"start": start_date, "end": end_date},
        "raw_archive_receipts": receipts,
        "nba_stats_schedule_games_in_window": len(selected_schedule),
        "nba_stats_schedule_games_full_season": len(season_schedule),
        "nba_stats_m60_rows_in_window": len(nba_players_window),
        "nba_stats_m60_rows_full_season": len(nba_players_full_season),
        "crosscheck_scope": "ALL_2024_25_REGULAR_SEASON_M60_ROWS",
        "espn_game_ids_selected": len(espn_game_ids),
        "full_season_player_reconciliation": full_season_reconciliation,
        "comparison": comparison,
        "team_steals_audit": team_steals_audit,
        "decision": "NO_NORMALIZATION_NO_SOURCE_WINNER_PENDING_REVIEW",
        "persistence": "RAW_ESPN_ASSETS_APPENDED_TO_LOCAL_JUPITER_SQLITE_ARCHIVE",
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ingested-at-utc", required=True)
    parser.add_argument("--start-date", default="2024-10-22")
    parser.add_argument("--end-date", default="2024-11-30")
    args = parser.parse_args()
    report = run(ingested_at_utc=args.ingested_at_utc,
                 start_date=args.start_date, end_date=args.end_date)
    print(json.dumps({
        "report_path": str(REPORT),
        "nba_stats_m60_rows_in_window": report["nba_stats_m60_rows_in_window"],
        "nba_stats_m60_rows_full_season": report["nba_stats_m60_rows_full_season"],
        "outcome_counts": report["comparison"]["outcome_counts"],
        "player_stat_conflict_counts": report["comparison"]["player_stat_conflict_counts"],
        "team_steals_status_counts": report["team_steals_audit"]["status_counts"],
        "team_steals_comparisons": report["team_steals_audit"]["comparisons"],
        "full_season_player_reconciliation": {
            "nba_player_game_rows": report["full_season_player_reconciliation"]["nba_player_game_rows"],
            "espn_player_game_rows": report["full_season_player_reconciliation"]["espn_player_game_rows"],
            "matched_exact_id_and_team_rows": report["full_season_player_reconciliation"]["matched_exact_id_and_team_rows"],
            "unmatched_or_ambiguous_counts": report["full_season_player_reconciliation"]["unmatched_or_ambiguous_counts"],
            "field_comparison_counts": report["full_season_player_reconciliation"]["field_comparison_counts"],
            "minutes_format_counts": report["full_season_player_reconciliation"]["minutes_format_counts"],
            "m60_rows": report["full_season_player_reconciliation"]["m60_rows"],
            "m60_round_up_matches": report["full_season_player_reconciliation"]["m60_round_up_matches"],
            "m60_round_up_mismatches": report["full_season_player_reconciliation"]["m60_round_up_mismatches"],
            "player_stat_conflict_sample": report["full_season_player_reconciliation"]["player_stat_conflict_sample"][:10],
        },
        "comparisons": report["comparison"]["comparisons"],
        "decision": report["decision"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
