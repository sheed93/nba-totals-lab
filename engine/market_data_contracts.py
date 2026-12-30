"""Pure, fail-closed validators for the NEPTUNE market-data shadow contract.

This module is deliberately not imported by the production pipeline. It validates
proposed v1 records in tests and research tooling without mutating historical data.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any

SCHEMA_VERSION = "market-data.v1"
IDENTITY_STATES = {"verified", "ambiguous", "unresolved"}
PRICE_STATES = {"observed", "missing", "stale", "invalid", "rejected"}
SIDES = {"OVER", "UNDER"}
NBA_CODES = {
    "ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW",
    "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK",
    "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SAS", "TOR", "UTA", "WAS",
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _utc(value: Any) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() == timezone.utc.utcoffset(parsed)


def _base(record: dict, record_type: str) -> list[str]:
    errors = []
    if not isinstance(record, dict):
        return ["RECORD_NOT_OBJECT"]
    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append("SCHEMA_VERSION_INVALID")
    if record.get("record_type") != record_type:
        errors.append("RECORD_TYPE_INVALID")
    return errors


def fixture_identity_key(record: dict) -> tuple[str, str, str, str, str] | None:
    """Ordered fixture identity; home/away reversal is intentionally distinct."""
    if not isinstance(record, dict):
        return None
    fields = (record.get("sport"), record.get("season"), record.get("home_team"), record.get("away_team"), record.get("scheduled_start_utc"))
    return tuple(fields) if all(isinstance(x, str) and x for x in fields) else None


def validate_fixture(record: dict) -> list[str]:
    errors = _base(record, "fixture")
    if errors and not isinstance(record, dict):
        return errors
    for field in ("fixture_id", "season"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            errors.append(f"{field.upper()}_MISSING")
    if record.get("sport") != "NBA":
        errors.append("SPORT_NOT_NBA")
    home, away = record.get("home_team"), record.get("away_team")
    if home not in NBA_CODES or away not in NBA_CODES or home == away:
        errors.append("TEAM_IDENTITY_INVALID")
    if not _utc(record.get("scheduled_start_utc")):
        errors.append("SCHEDULED_START_INVALID")
    if record.get("identity_status") not in IDENTITY_STATES:
        errors.append("IDENTITY_STATUS_INVALID")
    refs = record.get("provider_event_refs")
    if not isinstance(refs, list):
        errors.append("PROVIDER_REFS_INVALID")
    elif record.get("identity_status") == "verified":
        if not refs or not any(isinstance(x, dict) and x.get("provider") and x.get("provider_event_id") for x in refs):
            errors.append("VERIFIED_FIXTURE_WITHOUT_PROVIDER_REF")
        if not record.get("identity_evidence"):
            errors.append("VERIFIED_FIXTURE_WITHOUT_EVIDENCE")
    return errors


def validate_contract(record: dict, known_fixture_ids: set[str] | None = None) -> list[str]:
    errors = _base(record, "contract")
    if errors and not isinstance(record, dict):
        return errors
    for field in ("canonical_contract_id", "fixture_id", "provider", "provider_market_id"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            errors.append(f"{field.upper()}_MISSING")
    if known_fixture_ids is not None and record.get("fixture_id") not in known_fixture_ids:
        errors.append("FIXTURE_REFERENCE_UNKNOWN")
    if record.get("market_type") != "full_game_total":
        errors.append("MARKET_SCOPE_NOT_FULL_GAME_TOTAL")
    if not _is_number(record.get("market_line")):
        errors.append("MARKET_LINE_INVALID")
    if record.get("period_scope") not in (None, "full_game_including_overtime"):
        errors.append("PERIOD_SCOPE_INVALID")
    if record.get("identity_status") not in IDENTITY_STATES:
        errors.append("IDENTITY_STATUS_INVALID")
    for field in ("first_seen_at_utc", "last_seen_at_utc"):
        if not _utc(record.get(field)):
            errors.append(f"{field.upper()}_INVALID")
    for field in ("contract_opened_at_utc", "contract_closed_at_utc"):
        if record.get(field) is not None and not _utc(record[field]):
            errors.append(f"{field.upper()}_INVALID")
    return errors


def validate_candidate_set(record: dict) -> list[str]:
    errors = _base(record, "candidate_set")
    if errors and not isinstance(record, dict):
        return errors
    for field in ("candidate_set_id", "fixture_id", "resolver_version"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            errors.append(f"{field.upper()}_MISSING")
    if not _utc(record.get("scanned_at_utc")):
        errors.append("SCANNED_AT_INVALID")
    candidates = record.get("candidates")
    if not isinstance(candidates, list):
        errors.append("CANDIDATES_INVALID")
        candidates = []
    eligible = []
    ids = set()
    for candidate in candidates:
        if not isinstance(candidate, dict):
            errors.append("CANDIDATE_NOT_OBJECT")
            continue
        market_id = candidate.get("provider_market_id")
        if not isinstance(market_id, str) or not market_id:
            errors.append("CANDIDATE_MARKET_ID_MISSING")
        elif market_id in ids:
            errors.append("CANDIDATE_MARKET_ID_DUPLICATE")
        else:
            ids.add(market_id)
        if candidate.get("eligible") is True:
            eligible.append(candidate)
        if not isinstance(candidate.get("rejection_reasons"), list):
            errors.append("CANDIDATE_REJECTION_REASONS_INVALID")
        if candidate.get("eligible") is True and (
            candidate.get("market_type") != "full_game_total" or not _is_number(candidate.get("market_line"))
        ):
            errors.append("ELIGIBLE_CANDIDATE_SCOPE_OR_LINE_INVALID")
    status = record.get("selection_status")
    selected = record.get("selected_provider_market_id")
    if status not in {"selected", "no_selection", "ambiguous"}:
        errors.append("SELECTION_STATUS_INVALID")
    if status == "selected":
        if not selected or selected not in ids:
            errors.append("SELECTED_CANDIDATE_UNKNOWN")
        elif not any(c.get("provider_market_id") == selected and c.get("eligible") is True for c in eligible):
            errors.append("SELECTED_CANDIDATE_NOT_ELIGIBLE")
        if len(eligible) < 1:
            errors.append("SELECTED_WITHOUT_ELIGIBLE_CANDIDATE")
        volumes = [c.get("volume_24h") for c in eligible]
        if not all(_is_number(v) for v in volumes):
            errors.append("SELECTION_VOLUME_INCOMPLETE")
        else:
            maximum = max(volumes)
            winners = [c for c in eligible if c["volume_24h"] == maximum]
            if len(winners) != 1 or winners[0].get("provider_market_id") != selected:
                errors.append("SELECTION_NOT_UNIQUE_HIGHEST_VOLUME")
    elif selected is not None:
        errors.append("UNSELECTED_SET_HAS_SELECTED_ID")
    if status == "ambiguous" and len(eligible) < 2:
        errors.append("AMBIGUOUS_WITHOUT_MULTIPLE_ELIGIBLE_CANDIDATES")
    return errors


def validate_snapshot(record: dict, known_fixture_ids: set[str] | None = None,
                      known_contract_ids: set[str] | None = None) -> list[str]:
    errors = _base(record, "market_snapshot")
    if errors and not isinstance(record, dict):
        return errors
    for field in ("snapshot_id", "fixture_id", "provider_market_id", "resolver_version", "raw_payload_hash"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            errors.append(f"{field.upper()}_MISSING")
    if known_fixture_ids is not None and record.get("fixture_id") not in known_fixture_ids:
        errors.append("FIXTURE_REFERENCE_UNKNOWN")
    contract_id = record.get("canonical_contract_id")
    if contract_id is not None and known_contract_ids is not None and contract_id not in known_contract_ids:
        errors.append("CONTRACT_REFERENCE_UNKNOWN")
    if not _utc(record.get("captured_at_utc")):
        errors.append("CAPTURED_AT_INVALID")
    observed = record.get("observed_at_utc")
    status = record.get("source_timestamp_status")
    if status not in {"provided", "unavailable", "invalid"}:
        errors.append("SOURCE_TIMESTAMP_STATUS_INVALID")
    if status == "provided" and not _utc(observed):
        errors.append("SOURCE_TIMESTAMP_REQUIRED")
    if status in {"unavailable", "invalid"} and observed is not None:
        errors.append("SOURCE_TIMESTAMP_MUST_BE_NULL")
    if status == "provided" and _utc(observed) and _utc(record.get("captured_at_utc")):
        if datetime.fromisoformat(observed.replace("Z", "+00:00")) > datetime.fromisoformat(record["captured_at_utc"].replace("Z", "+00:00")):
            errors.append("SOURCE_TIME_AFTER_CAPTURE")
    if not _is_number(record.get("market_line")):
        errors.append("MARKET_LINE_INVALID")
    for field in ("over_price", "under_price"):
        value = record.get(field)
        if value is not None and (not _is_number(value) or not 0 <= value <= 1):
            errors.append(f"{field.upper()}_INVALID")
    volume = record.get("volume_24h")
    if volume is not None and (not _is_number(volume) or volume < 0):
        errors.append("VOLUME_INVALID")
    return errors


def validate_decision(record: dict, snapshots: dict[str, dict] | None = None,
                      contracts: dict[str, dict] | None = None) -> list[str]:
    errors = _base(record, "decision_price")
    if errors and not isinstance(record, dict):
        return errors
    for field in ("decision_id", "prediction_id", "fixture_id", "canonical_contract_id", "snapshot_id", "model_version", "selection_policy_version"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            errors.append(f"{field.upper()}_MISSING")
    if not _utc(record.get("decision_at_utc")):
        errors.append("DECISION_AT_INVALID")
    if record.get("side") not in SIDES:
        errors.append("SIDE_INVALID")
    if not _is_number(record.get("market_line")):
        errors.append("MARKET_LINE_INVALID")
    status = record.get("price_status")
    if status not in PRICE_STATES:
        errors.append("PRICE_STATUS_INVALID")
    price = record.get("execution_price")
    if status == "observed" and (not _is_number(price) or not 0 < price < 1):
        errors.append("OBSERVED_PRICE_INVALID")
    if status != "observed" and price is not None:
        errors.append("NON_OBSERVED_PRICE_MUST_BE_NULL")
    probability = record.get("model_probability")
    if probability is not None and (not _is_number(probability) or not 0 <= probability <= 1):
        errors.append("MODEL_PROBABILITY_INVALID")
    if snapshots is not None:
        snapshot = snapshots.get(record.get("snapshot_id"))
        if snapshot is None:
            errors.append("SNAPSHOT_REFERENCE_UNKNOWN")
        else:
            if snapshot.get("fixture_id") != record.get("fixture_id"):
                errors.append("SNAPSHOT_FIXTURE_MISMATCH")
            if snapshot.get("canonical_contract_id") != record.get("canonical_contract_id"):
                errors.append("SNAPSHOT_CONTRACT_MISMATCH")
            if _utc(snapshot.get("captured_at_utc")) and _utc(record.get("decision_at_utc")):
                if datetime.fromisoformat(snapshot["captured_at_utc"].replace("Z", "+00:00")) > datetime.fromisoformat(record["decision_at_utc"].replace("Z", "+00:00")):
                    errors.append("SNAPSHOT_AFTER_DECISION")
            price_field = "over_price" if record.get("side") == "OVER" else "under_price"
            if status == "observed" and snapshot.get(price_field) != price:
                errors.append("DECISION_PRICE_DIFFERS_FROM_SNAPSHOT")
    if contracts is not None:
        contract = contracts.get(record.get("canonical_contract_id"))
        if contract is None:
            errors.append("CONTRACT_REFERENCE_UNKNOWN")
        elif contract.get("fixture_id") != record.get("fixture_id"):
            errors.append("CONTRACT_FIXTURE_MISMATCH")
        elif contract.get("identity_status") != "verified":
            errors.append("CONTRACT_IDENTITY_NOT_VERIFIED")
    return errors
