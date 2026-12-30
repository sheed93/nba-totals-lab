from __future__ import annotations

import copy
import csv
import sys
import unittest
from pathlib import Path

LUNA_08 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LUNA_08))

import build_shadow_handoff as adapter  # noqa: E402


def estimable_package():
    package = copy.deepcopy(adapter.read_json(adapter.DEFAULT_PACKAGE))
    package["influences"][0].update(
        status="estimable", target_variable="rolling_pace", unit="possessions_per_48",
        estimate=99.0, lower_bound=97.0, upper_bound=101.0, method="rolling mean",
        baseline_window="10 games", uncertainty="moderate",
        validation_maturity="retrospective_tested", not_estimable_reason=None,
    )
    return package


class ShadowHardeningTests(unittest.TestCase):
    def reason_codes(self, package):
        envelope = adapter.build_shadow_envelope(package)
        self.assertEqual(envelope["feature_candidates"], [])
        return [item["reason_code"] for item in envelope["excluded_influences"]]

    def test_missing_evidence_confidence_is_excluded_without_crashing(self):
        package = estimable_package()
        del package["influences"][0]["evidence_confidence"]
        self.assertEqual(self.reason_codes(package), ["MISSING_EVIDENCE_CONFIDENCE"])

    def test_hypothesis_never_becomes_a_numeric_candidate(self):
        package = estimable_package()
        package["signals"][0]["information_class"] = "hypothesis"
        self.assertEqual(self.reason_codes(package), ["HYPOTHESIS_SIGNAL"])

    def test_every_catalog_target_is_covered_by_the_policy(self):
        with (adapter.LUNA_06 / "translation-catalog.csv").open(newline="", encoding="utf-8") as handle:
            catalog = {row["target_variable"]: row["unit"] for row in csv.DictReader(handle)}
        policy = adapter.read_json(adapter.POLICY_PATH)
        allowed = set(policy["allowed_numeric_targets"])
        excluded = set(policy["non_numeric_or_excluded_targets"])
        self.assertEqual(set(catalog) - allowed - excluded, set())
        self.assertFalse(allowed & excluded)
        for target in allowed:
            self.assertEqual(policy["target_units"][target], catalog[target], target)


if __name__ == "__main__":
    unittest.main()
