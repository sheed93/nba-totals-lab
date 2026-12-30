from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path

LUNA_07 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LUNA_07))

import validate_handoff as vh  # noqa: E402

PACKAGE_PATH = LUNA_07.parent / "LUNA-0.6" / "example-game-context-package.json"


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.package = copy.deepcopy(vh.load_strict_json(PACKAGE_PATH))

    def assert_rejected(self, fragment):
        errors = vh.validate_semantics(self.package)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_overflowing_number_is_rejected_when_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            path.write_text('{"upper_bound": 1e999}', encoding="utf-8")
            with self.assertRaises(ValueError):
                vh.load_strict_json(path)

    def test_infinite_bounds_are_rejected(self):
        self.package["influences"][0].update(lower_bound=float("-inf"), upper_bound=float("inf"))
        self.assert_rejected("finite")

    def test_blank_identifiers_are_rejected(self):
        self.package["game"]["game_id"] = " "
        self.assert_rejected("game.game_id")

    def test_publication_after_observation_is_rejected(self):
        self.package["signals"][0]["published_at_utc"] = "2026-12-28T17:50:00Z"
        self.assert_rejected("published_at_utc is after observed_at_utc")

    def test_withheld_signal_cannot_also_be_included(self):
        self.package["exclusions"].append({"item_ref": "SIG-DEMO-001", "reason_code": "STALE_SIGNAL"})
        self.assert_rejected("listed in exclusions")


if __name__ == "__main__":
    unittest.main()
