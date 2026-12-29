from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).resolve().parent
LUNA_07 = HERE.parent
sys.path.insert(0, str(LUNA_07))

import validate_handoff as vh  # noqa: E402


SCHEMA_PATH = LUNA_07.parent / "LUNA-0.6" / "handoff-schema.json"
PACKAGE_PATH = LUNA_07.parent / "LUNA-0.6" / "example-game-context-package.json"


def load_fixture():
    return vh.load_strict_json(PACKAGE_PATH)


def schema_errors(package):
    schema = vh.load_strict_json(SCHEMA_PATH)
    validator = Draft202012Validator(
        schema, format_checker=FormatChecker()
    )
    return list(validator.iter_errors(package))


class StrictJsonTests(unittest.TestCase):
    def test_reject_duplicate_object_keys(self):
        with self.assertRaises(vh.DuplicateKeyError):
            json.loads(
                '{"status":"ready","status":"not_ready"}',
                object_pairs_hook=vh.reject_duplicate_keys,
            )

    def test_reject_non_standard_nan(self):
        with self.assertRaises(ValueError):
            json.loads(
                '{"estimate":NaN}',
                parse_constant=vh.reject_non_json_constant,
            )


class SchemaContractTests(unittest.TestCase):
    def test_reference_example_passes_schema(self):
        self.assertEqual(schema_errors(load_fixture()), [])

    def test_missing_required_package_field_fails(self):
        package = load_fixture()
        del package["information_cutoff_utc"]
        self.assertTrue(schema_errors(package))

    def test_unknown_top_level_field_fails(self):
        package = load_fixture()
        package["unapproved_field"] = True
        self.assertTrue(schema_errors(package))

    def test_invalid_confidence_range_fails(self):
        package = load_fixture()
        package["signals"][0]["confidence"] = 1.5
        self.assertTrue(schema_errors(package))


class SemanticContractTests(unittest.TestCase):
    def setUp(self):
        self.package = load_fixture()

    def errors(self, package=None):
        return vh.validate_semantics(
            package if package is not None else self.package
        )

    def test_reference_example_passes_semantics(self):
        self.assertEqual(self.errors(), [])

    def test_same_home_and_away_team_is_rejected(self):
        package = copy.deepcopy(self.package)
        package["game"]["away_team_id"] = package["game"]["home_team_id"]
        self.assertTrue(any("must be different" in e for e in self.errors(package)))

    def test_cutoff_after_tipoff_is_rejected(self):
        package = copy.deepcopy(self.package)
        package["information_cutoff_utc"] = "2026-12-29T00:00:00Z"
        self.assertTrue(any("scheduled_start_utc" in e for e in self.errors(package)))

    def test_observation_after_cutoff_is_rejected(self):
        package = copy.deepcopy(self.package)
        package["signals"][0]["observed_at_utc"] = "2026-12-28T18:01:00Z"
        self.assertTrue(any("after the package information cutoff" in e for e in self.errors(package)))

    def test_expired_signal_is_rejected(self):
        package = copy.deepcopy(self.package)
        package["signals"][0]["valid_until_utc"] = "2026-12-28T17:54:59Z"
        self.assertTrue(any("has expired" in e for e in self.errors(package)))

    def test_unknown_linked_signal_is_rejected(self):
        package = copy.deepcopy(self.package)
        package["influences"][0]["linked_signal_ids"] = ["DOES-NOT-EXIST"]
        self.assertTrue(any("unknown signal IDs" in e for e in self.errors(package)))

    def test_provisional_signal_cannot_support_influence(self):
        package = copy.deepcopy(self.package)
        package["signals"][0]["qualification_status"] = "provisional"
        self.assertTrue(any("provisional signals" in e for e in self.errors(package)))

    def test_not_estimable_cannot_contain_numeric_estimate(self):
        package = copy.deepcopy(self.package)
        package["influences"][0]["estimate"] = 0.0
        self.assertTrue(any("not_estimable requires" in e for e in self.errors(package)))

    def test_not_estimable_requires_reason(self):
        package = copy.deepcopy(self.package)
        package["influences"][0]["not_estimable_reason"] = "   "
        self.assertTrue(any("requires a non-empty" in e for e in self.errors(package)))

    def test_estimable_requires_value_or_distribution(self):
        package = copy.deepcopy(self.package)
        influence = package["influences"][0]
        influence["status"] = "estimable"
        influence["not_estimable_reason"] = None
        self.assertTrue(any("estimable requires" in e for e in self.errors(package)))

    def test_estimate_must_be_inside_interval(self):
        package = copy.deepcopy(self.package)
        influence = package["influences"][0]
        influence["status"] = "estimable"
        influence["estimate"] = 0.8
        influence["lower_bound"] = 0.1
        influence["upper_bound"] = 0.5
        influence["not_estimable_reason"] = None
        self.assertTrue(any("within" in e for e in self.errors(package)))

    def test_duplicate_signal_ids_are_rejected(self):
        package = copy.deepcopy(self.package)
        package["signals"].append(copy.deepcopy(package["signals"][0]))
        self.assertTrue(any("duplicate signal_id" in e for e in self.errors(package)))

    def test_usable_coverage_must_be_subset_of_assessed(self):
        package = copy.deepcopy(self.package)
        package["coverage"]["modules_with_usable_evidence"].append("Unknown Module")
        self.assertTrue(any("subset" in e for e in self.errors(package)))

    def test_not_ready_package_is_blocked(self):
        package = copy.deepcopy(self.package)
        package["status"] = "not_ready"
        self.assertTrue(any("not_ready" in e for e in self.errors(package)))

    def test_provisional_signal_can_be_kept_for_review_without_influence(self):
        package = copy.deepcopy(self.package)
        package["signals"][0]["qualification_status"] = "provisional"
        package["influences"] = []
        package["coverage"]["modules_with_usable_evidence"] = [
            "Physical Rhythm"
        ]
        self.assertEqual(self.errors(package), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
