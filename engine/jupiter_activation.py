"""JUPITER 1.2 source activation and data-readiness gates."""
from __future__ import annotations
from typing import Any, Mapping

REQUIRED_HISTORICAL_RESOURCES = ("schedule", "team_game_score", "period_scores", "player_game_boxscore")

def source_activation_audit(source_registry: Mapping[str, Any], adapter_profiles: Mapping[str, Any]) -> dict[str, Any]:
    profile_by_provider = {str(p.get("provider", "")).lower(): p for p in adapter_profiles.get("profiles", []) if isinstance(p, Mapping)}
    audits = []
    for source in source_registry.get("sources", []):
        provider = str(source.get("provider", "")).lower()
        profile = profile_by_provider.get(provider, {})
        blockers = []
        if source.get("status") != "CONNECTED": blockers.append("PROVIDER_NOT_CONNECTED")
        if profile.get("status") != "ENABLED": blockers.append("ADAPTER_PROFILE_NOT_ENABLED")
        if not source.get("license_reference"): blockers.append("LICENSE_REFERENCE_MISSING")
        if not profile.get("profile_version"): blockers.append("ADAPTER_VERSION_MISSING")
        if not profile.get("verified_sample_payload_sha256"): blockers.append("VERIFIED_SAMPLE_PAYLOAD_MISSING")
        audits.append({"provider": provider, "role": source.get("role"), "source_status": source.get("status"),
            "adapter_status": profile.get("status", "MISSING"), "enabled_for_ingestion": not blockers,
            "blockers": sorted(set(blockers))})
    return {"provider_count": len(audits), "enabled_provider_count": sum(x["enabled_for_ingestion"] for x in audits),
        "providers": audits, "network_access_performed": False}

def build_data_readiness_report(*, archive_audit: Mapping[str, Any], source_coverage: Mapping[str, Any],
                                schedule_coverage: Mapping[str, Any] | None = None,
                                conflict_count: int | None = None) -> dict[str, Any]:
    counts = archive_audit.get("counts", {})
    raw_count, batch_count = int(counts.get("raw_payloads", 0)), int(counts.get("ingestion_batches", 0))
    player_count, score_count = int(counts.get("player_game_facts", 0)), int(counts.get("team_game_scores", 0))
    schedule_count = int(counts.get("schedule_observations", 0))
    resource_rows = source_coverage.get("provider_resources", [])
    observed_resources = {str(row.get("resource")) for row in resource_rows}
    requirements = {
        "immutable_raw_payloads_present": raw_count > 0, "ingestion_batches_present": batch_count > 0,
        "player_game_facts_present": player_count > 0, "team_game_scores_present": score_count > 0,
        "schedule_observations_present": schedule_count > 0,
        "schedule_denominator_verified": bool(schedule_coverage and schedule_coverage.get("expected_games") is not None
            and schedule_coverage.get("denominator_basis") == "LATEST_POINT_IN_TIME_OBSERVATION_FROM_EXPLICIT_SCHEDULE_PROVIDER"
            and schedule_coverage.get("status") == "MEASURED"),
        "required_resources_observed": all(r in observed_resources for r in REQUIRED_HISTORICAL_RESOURCES),
        "archive_integrity_ok": archive_audit.get("integrity") == "OK",
        "provider_conflicts_resolved": conflict_count == 0 if conflict_count is not None else False}
    blockers = [key for key, passed in requirements.items() if not passed]
    status = "NO_HISTORICAL_DATA_LOADED" if not raw_count and not batch_count else (
        "DATA_INGESTED_BUT_NOT_MODEL_READY" if blockers else "HISTORICAL_DATA_READY_FOR_BACKTEST")
    return {"version": "jupiter-data-readiness-1.2", "status": status, "requirements": requirements,
        "blockers": blockers, "observed_counts": {"raw_payloads": raw_count, "batches": batch_count,
        "player_game_facts": player_count, "team_game_scores": score_count, "schedule_observations": schedule_count},
        "observed_resources": sorted(observed_resources),
        "prediction_release_gate": "CLOSED_UNTIL_CHRONOLOGICAL_BACKTEST_AND_CALIBRATION",
        "coverage_claim": "OBSERVED_ONLY_NO_COMPLETENESS_CLAIM_WITHOUT_VERIFIED_DENOMINATOR"}
