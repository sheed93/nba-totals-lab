from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).resolve().parent
LUNA_08 = HERE.parent
sys.path.insert(0, str(LUNA_08))

import build_shadow_handoff as adapter  # noqa: E402

PACKAGE_PATH = LUNA_08.parent / "LUNA-0.6" / "example-game-context-package.json"
OUTPUT_SCHEMA_PATH = LUNA_08 / "jupiter-shadow-envelope.schema.json"


def fixture():
    return adapter.read_json(PACKAGE_PATH)


def add_estimable(package, *, target="rolling_pace", maturity="retrospective_tested", group=None):
    item = copy.deepcopy(package["influences"][0])
    item.update({
        "influence_id": "INF-TEST-" + str(len(package["influences"]) + 1),
        "mechanism": "Synthetic test only; not an observed NBA effect.",
        "target_variable": target,
        "unit": "possessions_per_48",
        "status": "estimable",
        "direction": "increase",
        "estimate": 100.0,
        "lower_bound": 98.0,
        "upper_bound": 102.0,
        "distribution_ref": None,
        "method": "Synthetic unit-test fixture.",
        "baseline_window": "synthetic_test_window",
        "uncertainty": "moderate",
        "evidence_confidence": 0.9,
        "validation_maturity": maturity,
        "overlap_group_id": group,
        "not_estimable_reason": None,
    })
    package["influences"].append(item)
    return item


class ShadowAdapterTests(unittest.TestCase):
    def test_reference_package_builds_valid_envelope(self):
        envelope = adapter.build_shadow_envelope(fixture())
        schema = adapter.read_json(OUTPUT_SCHEMA_PATH)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        self.assertEqual(list(validator.iter_errors(envelope)), [])

    def test_reference_package_keeps_not_estimable_null(self):
        envelope = adapter.build_shadow_envelope(fixture())
        self.assertEqual(envelope["feature_candidates"], [])
        self.assertEqual(len(envelope["unresolved_influences"]), 1)
        self.assertIsNone(envelope["unresolved_influences"][0]["numeric_value"])
        self.assertEqual(envelope["unresolved_influences"][0]["consumer_rule"], "DO_NOT_IMPUTE_ZERO")

    def test_retrospective_feature_is_research_only(self):
        package = fixture()
        add_estimable(package)
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(len(envelope["feature_candidates"]), 1)
        self.assertEqual(envelope["feature_candidates"][0]["consumption_tier"], "research_only")
        self.assertFalse(envelope["feature_candidates"][0]["numeric_value_is_prediction_adjustment"])

    def test_prospective_feature_is_shadow_only(self):
        package = fixture()
        add_estimable(package, maturity="prospective_shadow_tested")
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(envelope["feature_candidates"][0]["consumption_tier"], "shadow_only")

    def test_integration_design_feature_still_not_production(self):
        package = fixture()
        add_estimable(package, maturity="eligible_for_integration_design")
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(envelope["feature_candidates"][0]["consumption_tier"], "integration_design_only")
        self.assertFalse(envelope["transport"]["production_authorized"])
        self.assertFalse(envelope["consumer_instructions"]["apply_to_prediction"])

    def test_exploratory_estimate_is_quarantined(self):
        package = fixture()
        add_estimable(package, maturity="exploratory")
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(envelope["feature_candidates"], [])
        self.assertEqual(envelope["excluded_influences"][0]["reason_code"], "VALIDATION_MATURITY_TOO_LOW")

    def test_social_attention_is_never_numeric_feature(self):
        package = fixture()
        add_estimable(package, target="social_attention_metrics")
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(envelope["feature_candidates"], [])
        self.assertEqual(envelope["excluded_influences"][0]["reason_code"], "NON_NUMERIC_OR_EXCLUDED_TARGET")

    def test_usage_rate_is_quarantined_until_mapping_versioned(self):
        package = fixture()
        add_estimable(package, target="usage_rate")
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(envelope["feature_candidates"], [])
        self.assertEqual(envelope["excluded_influences"][0]["reason_code"], "NON_NUMERIC_OR_EXCLUDED_TARGET")

    def test_vector_shot_profile_is_not_treated_as_scalar(self):
        package = fixture()
        add_estimable(package, target="shot_profile_vector")
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(envelope["feature_candidates"], [])
        self.assertEqual(envelope["excluded_influences"][0]["reason_code"], "NON_NUMERIC_OR_EXCLUDED_TARGET")

    def test_overlapping_features_are_not_summed(self):
        package = fixture()
        add_estimable(package, group="OVERLAP-1")
        add_estimable(package, group="OVERLAP-1")
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(len(envelope["feature_candidates"]), 2)
        self.assertEqual(len(envelope["overlap_warnings"]), 1)
        self.assertEqual(envelope["overlap_warnings"][0]["rule"], "DO_NOT_SUM_WITHOUT_VALIDATED_CONSUMER_MODEL")

    def test_warning_package_remains_shadow_review_required(self):
        envelope = adapter.build_shadow_envelope(fixture())
        self.assertEqual(envelope["transport"]["delivery_state"], "shadow_review_required")

    def test_envelope_is_deterministic_for_same_package(self):
        package = fixture()
        first = adapter.build_shadow_envelope(package)
        second = adapter.build_shadow_envelope(package)
        self.assertEqual(first, second)
        self.assertEqual(first["payload_sha256"], second["payload_sha256"])

    def test_not_ready_package_is_blocked(self):
        package = fixture()
        package["status"] = "not_ready"
        with self.assertRaises(ValueError):
            adapter.build_shadow_envelope(package)

    def test_unsupported_mapping_version_is_blocked(self):
        package = fixture()
        package["mapping_version"] = "99.0"
        with self.assertRaises(ValueError):
            adapter.build_shadow_envelope(package)

    def test_network_delivery_is_never_enabled(self):
        envelope = adapter.build_shadow_envelope(fixture())
        self.assertFalse(envelope["transport"]["network_delivery"])
        self.assertFalse(envelope["transport"]["production_authorized"])
        self.assertFalse(envelope["transport"]["model_mutation"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
