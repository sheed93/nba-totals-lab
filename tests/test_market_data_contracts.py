"""Unit tests for the isolated NEPTUNE market-data v1 contract validators."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from market_data_contracts import (
    validate_candidate_set, validate_contract, validate_decision,
    fixture_identity_key, validate_fixture, validate_snapshot,
)

T = "2026-12-29T18:00:00Z"


def fixture():
    return {
        "schema_version": "market-data.v1", "record_type": "fixture",
        "fixture_id": "fx-1", "sport": "NBA", "season": "2026-27",
        "home_team": "BOS", "away_team": "CLE", "scheduled_start_utc": "2026-12-30T00:30:00Z",
        "identity_status": "verified",
        "provider_event_refs": [{"provider": "espn", "provider_event_id": "123"}],
        "identity_evidence": ["teams_match", "scheduled_time_match"],
    }


def contract():
    return {
        "schema_version": "market-data.v1", "record_type": "contract",
        "canonical_contract_id": "ct-1", "fixture_id": "fx-1", "provider": "polymarket",
        "provider_market_id": "pm-1", "market_type": "full_game_total", "market_line": 219.5,
        "period_scope": "full_game_including_overtime", "contract_opened_at_utc": None,
        "contract_closed_at_utc": None, "first_seen_at_utc": T, "last_seen_at_utc": T,
        "identity_status": "verified", "identity_evidence": ["fixture_slug_match"],
    }


def candidate_set():
    return {
        "schema_version": "market-data.v1", "record_type": "candidate_set",
        "candidate_set_id": "cs-1", "fixture_id": "fx-1", "scanned_at_utc": T,
        "resolver_version": "shadow-resolver.v0.1",
        "candidates": [
            {"provider_market_id": "pm-1", "market_type": "full_game_total", "market_line": 219.5,
             "volume_24h": 125.0, "eligible": True, "rejection_reasons": []},
            {"provider_market_id": "pm-2", "market_type": "full_game_total", "market_line": 220.5,
             "volume_24h": 100.0, "eligible": True, "rejection_reasons": []},
        ],
        "selected_provider_market_id": "pm-1", "selection_method": "unique_highest_24h_volume",
        "selection_status": "selected",
    }


def snapshot():
    return {
        "schema_version": "market-data.v1", "record_type": "market_snapshot",
        "snapshot_id": "sn-1", "fixture_id": "fx-1", "canonical_contract_id": "ct-1",
        "candidate_set_id": "cs-1", "provider_market_id": "pm-1",
        "observed_at_utc": None, "captured_at_utc": T, "source_timestamp_status": "unavailable",
        "market_line": 219.5, "over_price": 0.51, "under_price": None, "volume_24h": 125.0,
        "resolver_version": "shadow-resolver.v0.1", "raw_payload_hash": "sha256:abc",
    }


def decision():
    return {
        "schema_version": "market-data.v1", "record_type": "decision_price",
        "decision_id": "dc-1", "prediction_id": "pr-1", "fixture_id": "fx-1",
        "canonical_contract_id": "ct-1", "snapshot_id": "sn-1", "decision_at_utc": "2026-12-29T18:01:00Z",
        "side": "OVER", "market_line": 219.5, "execution_price": 0.51, "price_status": "observed",
        "model_probability": None, "model_version": "venus-1.0", "selection_policy_version": "market-selection.v0.1",
    }


class FixtureContractTests(unittest.TestCase):
    def test_verified_fixture_passes(self):
        self.assertEqual(validate_fixture(fixture()), [])

    def test_home_away_reversal_has_distinct_ordered_identity(self):
        original = fixture()
        reversed_fixture = dict(original, home_team="CLE", away_team="BOS")
        self.assertNotEqual(fixture_identity_key(original), fixture_identity_key(reversed_fixture))

    def test_verified_fixture_requires_provider_reference(self):
        row = fixture()
        row["provider_event_refs"] = []
        self.assertIn("VERIFIED_FIXTURE_WITHOUT_PROVIDER_REF", validate_fixture(row))

    def test_same_teams_on_different_scheduled_dates_are_distinct_fixtures(self):
        first = fixture()
        second = dict(first, scheduled_start_utc="2027-01-02T00:30:00Z")
        self.assertNotEqual(fixture_identity_key(first), fixture_identity_key(second))

    def test_unknown_fixture_reference_rejected_for_contract(self):
        self.assertIn("FIXTURE_REFERENCE_UNKNOWN", validate_contract(contract(), set()))

    def test_non_full_game_market_rejected(self):
        row = contract()
        row["market_type"] = "team_total"
        self.assertIn("MARKET_SCOPE_NOT_FULL_GAME_TOTAL", validate_contract(row, {"fx-1"}))

    def test_non_finite_line_rejected(self):
        row = contract()
        row["market_line"] = float("nan")
        self.assertIn("MARKET_LINE_INVALID", validate_contract(row, {"fx-1"}))


class CandidateSelectionTests(unittest.TestCase):
    def test_unique_highest_volume_candidate_passes(self):
        self.assertEqual(validate_candidate_set(candidate_set()), [])

    def test_equal_volume_candidates_fail_closed(self):
        row = candidate_set()
        row["candidates"][1]["volume_24h"] = 125.0
        row["selection_status"] = "ambiguous"
        row["selected_provider_market_id"] = None
        self.assertEqual(validate_candidate_set(row), [])

    def test_selected_candidate_with_missing_volume_fails_closed(self):
        row = candidate_set()
        row["candidates"][1]["volume_24h"] = None
        self.assertIn("SELECTION_VOLUME_INCOMPLETE", validate_candidate_set(row))

    def test_tied_candidate_cannot_be_selected(self):
        row = candidate_set()
        row["candidates"][1]["volume_24h"] = 125.0
        self.assertIn("SELECTION_NOT_UNIQUE_HIGHEST_VOLUME", validate_candidate_set(row))

    def test_ineligible_candidate_cannot_be_selected(self):
        row = candidate_set()
        row["candidates"][0]["eligible"] = False
        self.assertIn("SELECTED_CANDIDATE_NOT_ELIGIBLE", validate_candidate_set(row))

    def test_duplicate_provider_market_id_is_flagged(self):
        row = candidate_set()
        row["candidates"][1]["provider_market_id"] = "pm-1"
        self.assertIn("CANDIDATE_MARKET_ID_DUPLICATE", validate_candidate_set(row))


class SnapshotAndDecisionTests(unittest.TestCase):
    def test_missing_source_timestamp_stays_null(self):
        self.assertEqual(validate_snapshot(snapshot(), {"fx-1"}, {"ct-1"}), [])

    def test_unavailable_source_timestamp_cannot_have_value(self):
        row = snapshot()
        row["observed_at_utc"] = T
        self.assertIn("SOURCE_TIMESTAMP_MUST_BE_NULL", validate_snapshot(row))

    def test_source_timestamp_after_capture_rejected(self):
        row = snapshot()
        row["source_timestamp_status"] = "provided"
        row["observed_at_utc"] = "2026-12-29T18:00:03Z"
        self.assertIn("SOURCE_TIME_AFTER_CAPTURE", validate_snapshot(row))

    def test_under_price_is_not_inferred(self):
        row = snapshot()
        row["under_price"] = None
        self.assertEqual(validate_snapshot(row), [])

    def test_snapshot_after_decision_rejected(self):
        row = snapshot()
        row["captured_at_utc"] = "2026-12-29T18:02:00Z"
        errors = validate_decision(decision(), {"sn-1": row}, {"ct-1": contract()})
        self.assertIn("SNAPSHOT_AFTER_DECISION", errors)

    def test_unknown_snapshot_reference_rejected(self):
        self.assertIn("SNAPSHOT_REFERENCE_UNKNOWN", validate_decision(decision(), {}, {"ct-1": contract()}))

    def test_unverified_contract_cannot_support_decision(self):
        row = contract()
        row["identity_status"] = "ambiguous"
        errors = validate_decision(decision(), {"sn-1": snapshot()}, {"ct-1": row})
        self.assertIn("CONTRACT_IDENTITY_NOT_VERIFIED", errors)

    def test_contract_fixture_mismatch_rejected(self):
        row = contract()
        row["fixture_id"] = "fx-other"
        self.assertIn("CONTRACT_FIXTURE_MISMATCH", validate_decision(decision(), {"sn-1": snapshot()}, {"ct-1": row}))

    def test_under_decision_without_under_price_is_rejected(self):
        row = decision()
        row["side"] = "UNDER"
        errors = validate_decision(row, {"sn-1": snapshot()}, {"ct-1": contract()})
        self.assertIn("DECISION_PRICE_DIFFERS_FROM_SNAPSHOT", errors)

    def test_observed_decision_price_must_match_exact_snapshot_side(self):
        row = decision()
        row["execution_price"] = 0.52
        errors = validate_decision(row, {"sn-1": snapshot()}, {"ct-1": contract()})
        self.assertIn("DECISION_PRICE_DIFFERS_FROM_SNAPSHOT", errors)


if __name__ == "__main__":
    unittest.main()
