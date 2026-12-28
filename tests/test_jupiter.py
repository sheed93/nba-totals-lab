import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from jupiter_engine import (
    STAT_KEYS, build_player_profile, estimate_minutes,
    normalize_game_log, project_player, project_player_stats,
)


def logs(n=24):
    rows = []
    for i in range(n):
        rows.append({
            "player_id": "p1",
            "player_name": "Test Player",
            "game_date": f"2026-12-{24-i:02d}T00:00:00Z" if i < 24 else "2026-11-01",
            "minutes": 30 + (i % 3),
            "points": 20 + (i % 4),
            "rebounds": 5 + (i % 2),
            "assists": 6,
            "three_pointers_made": 2,
            "steals": 1,
            "blocks": 0,
            "turnovers": 2,
        })
    return rows


class JupiterDataTests(unittest.TestCase):
    def test_normalize_preserves_real_zero_and_missing(self):
        row = normalize_game_log({
            "player_id": "p1", "game_date": "2026-12-01",
            "minutes": 0, "points": 0, "rebounds": None,
        })
        self.assertEqual(row["points"], 0)
        self.assertIsNone(row["rebounds"])

    def test_rejects_invalid_or_incomplete_rows(self):
        self.assertIsNone(normalize_game_log({"player_id": "p1", "minutes": 12}))
        self.assertIsNone(normalize_game_log({
            "player_id": "p1", "game_date": "2026-12-01", "minutes": 80
        }))

    def test_profile_excludes_as_of_day_and_future(self):
        data = logs(5)
        data.append({**data[0], "game_date": "2026-12-30", "points": 99})
        profile = build_player_profile(data, player_id="p1", as_of="2026-12-24")
        self.assertEqual(profile["games_available"], 4)
        self.assertLess(profile["latest_game_date"], "2026-12-24")

    def test_profile_is_newest_first_and_deduplicated(self):
        data = logs(8)
        data.append(dict(data[0]))
        profile = build_player_profile(data, player_id="p1", as_of="2026-12-30")
        self.assertEqual(profile["games_available"], 8)
        self.assertEqual(profile["recent_game_logs"][0]["game_date"], "2026-12-24")

    def test_profile_windows_and_all_initial_stats_exist(self):
        profile = build_player_profile(logs(), player_id="p1", as_of="2026-12-30")
        self.assertEqual(profile["windows"]["5"]["games"], 5)
        self.assertEqual(set(profile["rates"]), set(STAT_KEYS))
        self.assertEqual(profile["data_status"], "READY")

    def test_minutes_estimator_returns_bounded_projection(self):
        profile = build_player_profile(logs(), player_id="p1", as_of="2026-12-30")
        result = estimate_minutes(profile)
        self.assertTrue(result["available"])
        self.assertGreaterEqual(result["projected_minutes"], 0)
        self.assertLessEqual(result["projected_minutes"], 48)

    def test_minutes_override_is_explicit_and_validated(self):
        profile = build_player_profile(logs(), player_id="p1", as_of="2026-12-30")
        result = estimate_minutes(profile, expected_minutes_override=34.5)
        self.assertEqual(result["projected_minutes"], 34.5)
        with self.assertRaises(ValueError):
            estimate_minutes(profile, expected_minutes_override=60)

    def test_projection_produces_all_seven_stat_baselines(self):
        result = project_player(
            logs(), player_id="p1", as_of="2026-12-30",
            expected_minutes_override=32,
        )["projection"]
        self.assertTrue(result["available"])
        self.assertEqual(set(result["stats"]), set(STAT_KEYS))
        self.assertTrue(all(v["available"] for v in result["stats"].values()))

    def test_missing_stat_history_stays_unavailable_not_zero(self):
        data = [{**row, "blocks": None} for row in logs()]
        profile = build_player_profile(data, player_id="p1", as_of="2026-12-30")
        minutes = estimate_minutes(profile)
        result = project_player_stats(profile, minutes_projection=minutes)
        self.assertFalse(result["stats"]["blocks"]["available"])
        self.assertIsNone(result["stats"]["blocks"]["mean"])

    def test_context_multiplier_is_explicit_and_bounded(self):
        profile = build_player_profile(logs(), player_id="p1", as_of="2026-12-30")
        minutes = estimate_minutes(profile, expected_minutes_override=30)
        with self.assertRaises(ValueError):
            project_player_stats(profile, minutes_projection=minutes,
                                 context_multipliers={"points": 1.5})


if __name__ == "__main__":
    unittest.main()
