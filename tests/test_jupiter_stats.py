import unittest
from engine.jupiter_stats import build_player_stat_profile, validate_boxscore_fact

def fact(game, day, stats, minutes=1800, ingested="2026-12-20T00:00:00Z", season="2026-27"):
    return {"player_id":"p1","game_id":game,"team_id":"t1","game_date_utc":day+"T03:00:00Z",
            "ingested_at_utc":ingested,"season_id":season,"minutes_seconds":minutes,
            "stats":stats}

class JupiterStatsTests(unittest.TestCase):
    def test_shooting_metrics_are_derived_from_totals(self):
        row=fact("g1","2026-12-01",{"points":30,"field_goals_made":10,"field_goals_attempted":20,
            "three_pointers_made":4,"three_pointers_attempted":10,"free_throws_made":6,"free_throws_attempted":6})
        p=build_player_stat_profile([row],player_id="p1",as_of_utc="2026-12-30T00:00:00Z")
        s=p["scope_total"]["shooting"]
        self.assertAlmostEqual(s["field_goal_pct"],.5)
        self.assertAlmostEqual(s["effective_field_goal_pct"],.6)
        self.assertAlmostEqual(s["true_shooting_pct"],30/(2*(20+.44*6)))
    def test_shooting_efficiency_withheld_when_window_has_missing_inputs(self):
        rows=[fact("g1","2026-12-01",{"points":20,"field_goals_made":8,"field_goals_attempted":16,
              "three_pointers_made":2,"three_pointers_attempted":5,"free_throws_made":2,"free_throws_attempted":2}),
              fact("g2","2026-12-02",{"points":None,"field_goals_made":None,"field_goals_attempted":None,
              "three_pointers_made":None,"three_pointers_attempted":None,"free_throws_made":None,"free_throws_attempted":None})]
        p=build_player_stat_profile(rows,player_id="p1",as_of_utc="2026-12-30T00:00:00Z")
        self.assertIsNone(p["scope_total"]["shooting"]["field_goal_pct"])
        self.assertEqual(p["scope_total"]["observations"]["field_goals_attempted"],1)

    def test_rates_use_aggregate_minutes(self):
        rows=[fact("g1","2026-12-01",{"points":10},minutes=600),
              fact("g2","2026-12-02",{"points":30},minutes=2400)]
        p=build_player_stat_profile(rows,player_id="p1",as_of_utc="2026-12-30T00:00:00Z")
        self.assertAlmostEqual(p["scope_total"]["per36"]["points"],40/50*36)
    def test_missing_denominator_returns_none(self):
        p=build_player_stat_profile([fact("g1","2026-12-01",{"points":20})],
            player_id="p1",as_of_utc="2026-12-30T00:00:00Z")
        self.assertIsNone(p["scope_total"]["shooting"]["field_goal_pct"])
    def test_null_is_not_zero_and_observation_count_visible(self):
        rows=[fact("g1","2026-12-01",{"points":20}),fact("g2","2026-12-02",{"points":None})]
        p=build_player_stat_profile(rows,player_id="p1",as_of_utc="2026-12-30T00:00:00Z")
        self.assertEqual(p["scope_total"]["observations"]["points"],1)
        self.assertEqual(p["scope_total"]["per_game"]["points"],20)
    def test_future_game_and_late_ingestion_excluded(self):
        rows=[fact("g1","2026-12-01",{"points":10}),
              fact("g2","2026-12-29",{"points":99}),
              fact("g3","2026-12-02",{"points":88},ingested="2026-12-31T00:00:00Z")]
        p=build_player_stat_profile(rows,player_id="p1",as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(p["games_in_scope"],1)
    def test_season_filter_is_explicit(self):
        rows=[fact("g1","2026-12-01",{"points":10},season="2025-26"),
              fact("g2","2026-12-02",{"points":20},season="2026-27")]
        p=build_player_stat_profile(rows,player_id="p1",as_of_utc="2026-12-30T00:00:00Z",season_id="2026-27")
        self.assertEqual(p["games_in_scope"],1)
        self.assertEqual(p["scope_total"]["per_game"]["points"],20)
    def test_negative_plus_minus_is_allowed(self):
        warnings=validate_boxscore_fact(fact("g1","2026-12-01",{"plus_minus":-8}))
        self.assertEqual(warnings,[])
    def test_impossible_shooting_is_flagged_not_silently_fixed(self):
        warnings=validate_boxscore_fact(fact("g1","2026-12-01",{"field_goals_made":12,"field_goals_attempted":10}))
        self.assertIn("FGM_EXCEEDS_FGA",warnings)
    def test_duplicate_game_is_counted_once(self):
        row=fact("g1","2026-12-01",{"points":10})
        p=build_player_stat_profile([row,row],player_id="p1",as_of_utc="2026-12-30T00:00:00Z")
        self.assertEqual(p["games_in_scope"],1)
    def test_windows_and_trend_sample_gate(self):
        rows=[fact("g"+str(i),f"2026-11-{(i%28)+1:02d}",{"points":i}) for i in range(1,35)]
        p=build_player_stat_profile(rows,player_id="p1",as_of_utc="2026-12-30T00:00:00Z")
        self.assertIn("30",p["windows"])
        self.assertEqual(p["trend"]["points"]["status"],"COMPARABLE_WINDOWS")
    def test_bad_window_rejected(self):
        with self.assertRaisesRegex(ValueError,"windows_must"):
            build_player_stat_profile([],player_id="p1",as_of_utc="2026-12-30T00:00:00Z",windows=(0,))

if __name__ == "__main__":
    unittest.main()
