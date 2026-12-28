import unittest
from engine.jupiter_temporal import (
    age_on_date, age_curve_features, eligible_as_of, build_player_intelligence,
    team_roster_continuity, return_ramp, simulate_game_total, calibration_metrics,
)


class JupiterTemporalTests(unittest.TestCase):
    def test_age_is_calculated_on_prediction_date(self):
        self.assertEqual(age_on_date("2000-01-01", "2020-01-01"), 20.0)
        self.assertIsNone(age_on_date("2020-01-01", "2019-01-01"))

    def test_age_is_not_a_hardcoded_penalty(self):
        self.assertIsNone(age_curve_features(35)["age_adjustment"])

    def test_future_injury_report_cannot_leak(self):
        report = {"effective_at": "2026-12-28T10:00:00Z",
                  "published_at": "2026-12-28T15:00:00Z", "status": "out"}
        self.assertFalse(eligible_as_of(report, "2026-12-28T14:00:00Z"))
        self.assertTrue(eligible_as_of(report, "2026-12-28T16:00:00Z"))

    def test_form_uses_only_prior_games_and_source_observation(self):
        logs = [
            {"player_id":"p1","game_id":"g1","game_date":"2026-12-20","ingested_at":"2026-12-21T00:00:00Z","minutes":30,"points":20},
            {"player_id":"p1","game_id":"g2","game_date":"2026-12-29","ingested_at":"2026-12-30T00:00:00Z","minutes":30,"points":99},
        ]
        profile = build_player_intelligence(logs, player_id="p1", as_of="2026-12-28")
        self.assertEqual(profile["games_available"], 1)
        self.assertEqual(profile["season"]["stats_per_game"]["points"], 20)

    def test_missing_injury_data_stays_unknown(self):
        profile = build_player_intelligence([], player_id="p1", as_of="2026-12-28")
        self.assertEqual(profile["availability_status"], "UNKNOWN")
        self.assertEqual(profile["data_quality"]["injury_data"], "NOT_AVAILABLE")

    def test_continuity_is_minute_weighted(self):
        result = team_roster_continuity({"star": 36, "bench": 12}, {"star": 36, "bench": 0})
        self.assertAlmostEqual(result["continuity"], .75)

    def test_return_ramp_does_not_invent_cap(self):
        result = return_ramp("2026-12-01", "2026-12-20", 32)
        self.assertIsNone(result["minutes_cap"])

    def test_simulation_reproducible_and_flagged(self):
        a = simulate_game_total(110, 108, 12, 11, simulations=1000)
        b = simulate_game_total(110, 108, 12, 11, simulations=1000)
        self.assertEqual(a, b)
        self.assertEqual(a["status"], "UNCALIBRATED_RESEARCH_DISTRIBUTION")

    def test_calibration_metrics(self):
        result = calibration_metrics([.8,.2], [1,0])
        self.assertEqual(result["sample_size"], 2)
        self.assertAlmostEqual(result["brier_score"], .04)


if __name__ == "__main__":
    unittest.main()

