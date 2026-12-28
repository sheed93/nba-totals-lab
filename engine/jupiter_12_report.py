"""Unified JUPITER 1.2 operational report over the append-only archive."""
from __future__ import annotations
from typing import Any

from engine.jupiter_activation import build_data_readiness_report

def build_operational_report(archive: Any, *, as_of_utc: str,
                            schedule_provider: str | None = None,
                            season_id: str | None = None,
                            evidence_conflict_count: int | None = None) -> dict[str, Any]:
    """Read the archive at a cutoff and return observed data + explicit blockers."""
    archive_integrity = archive.audit()
    source_coverage = archive.source_coverage_report(as_of_utc=as_of_utc)
    archive_coverage = archive.coverage_audit(as_of_utc=as_of_utc)
    snapshot = archive.read_snapshot(as_of_utc=as_of_utc)
    scorecards = archive.read_scorecards(as_of_utc=as_of_utc)
    schedule_coverage = None
    if schedule_provider:
        schedule_coverage = archive.schedule_coverage_report(as_of_utc=as_of_utc,
            schedule_provider=schedule_provider, season_id=season_id)
    readiness = build_data_readiness_report(archive_audit=archive_integrity,
        source_coverage=source_coverage, schedule_coverage=schedule_coverage,
        conflict_count=evidence_conflict_count)
    facts = snapshot.get("facts", [])
    distinct_players = {str(row.get("player_id")) for row in facts if row.get("player_id") is not None}
    distinct_player_games = {(str(row.get("player_id")), str(row.get("game_id"))) for row in facts
        if row.get("player_id") is not None and row.get("game_id") is not None}
    return {
        "report_version": "jupiter-operational-report-1.2",
        "as_of_utc": as_of_utc,
        "readiness": readiness,
        "archive_integrity": archive_integrity,
        "archive_coverage": archive_coverage,
        "source_coverage": source_coverage,
        "schedule_coverage": schedule_coverage,
        "observed_entities": {
            "player_game_facts": len(facts),
            "distinct_players": len(distinct_players),
            "distinct_player_game_pairs": len(distinct_player_games),
            "team_score_observations": archive_coverage.get("team_score_observations", 0),
            "reconstructed_scorecard_games": scorecards.get("game_count", 0),
            "schedule_observations_stored_all_cutoffs": len(archive.read_schedule_observations()),
        },
        "calculation_status": "DESCRIPTIVE_ONLY_NO_FORECAST_RELEASE",
        "forecast_release_gate": readiness["prediction_release_gate"],
        "completeness_statement": "OBSERVED_COUNTS_ONLY_EXPECTED_LEAGUE_COVERAGE_NOT_ASSUMED",
    }
