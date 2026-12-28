import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from player_form import build_form_snapshot


def make_logs():
    rows = []
    for i in range(24):
        rows.append({
            "player_id": "p1", "game_date": f"2026-12-{24-i:02d}",
            "minutes": 30, "points": 15 if i >= 5 else 24,
            "rebounds": 5 if i >= 5 else 8, "assists": 4 if i >= 5 else 7,
            "three_pointers_made": 2, "steals": 1, "blocks": 0, "turnovers": 2,
        })
    return rows


class PlayerFormTests(unittest.TestCase):
    def test_snapshot_uses_recent_vs_preceding_baseline(self):
        out = build_form_snapshot(make_logs(), player_id="p1", as_of="2026-12-25")
        self.assertEqual(out["recent_games"], 5)
        self.assertEqual(out["baseline_games"], 15)
        self.assertEqual(out["form_label"], "RISING")

    def test_future_games_excluded(self):
        rows = make_logs()
        rows.append({**rows[0], "game_date": "2026-12-26", "points": 100})
        out = build_form_snapshot(rows, player_id="p1", as_of="2026-12-25")
        self.assertEqual(out["recent_games"], 5)
        self.assertEqual(out["metrics"]["points"]["recent_per_game"], 24)

    def test_insufficient_history_is_not_mislabelled(self):
        out = build_form_snapshot(make_logs()[:7], player_id="p1", as_of="2026-12-25")
        self.assertEqual(out["form_label"], "INSUFFICIENT_DATA")
        self.assertEqual(out["form_status"], "DESCRIPTIVE_UNCALIBRATED")

    def test_missing_stats_remain_missing_not_zero(self):
        rows = [{**r, "blocks": None} for r in make_logs()]
        out = build_form_snapshot(rows, player_id="p1", as_of="2026-12-25")
        self.assertIsNone(out["metrics"]["blocks"]["recent_per_game"])

    def test_workload_and_rate_trends_are_separate(self):
        rows = make_logs()
        for row in rows[:5]:
            row["minutes"] = 36
        out = build_form_snapshot(rows, player_id="p1", as_of="2026-12-25")
        self.assertNotEqual(
            out["metrics"]["minutes"]["per_game_change_pct"],
            out["metrics"]["points"]["per_minute_change_pct"],
        )

    def test_window_parameters_are_validated(self):
        with self.assertRaises(ValueError):
            build_form_snapshot(make_logs(), player_id="p1", as_of="2026-12-25",
                                recent_window=2)


if __name__ == "__main__":
    unittest.main()
