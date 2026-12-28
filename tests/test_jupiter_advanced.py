import unittest
from engine.jupiter_advanced import build_advanced_player_metrics

class AdvancedMetricsTests(unittest.TestCase):
    def setUp(self):
        self.player={"minutes":30,"totals":{"field_goals_attempted":15,"free_throws_attempted":5,
            "turnovers":2,"field_goals_made":8,"assists":6,"offensive_rebounds":2,
            "defensive_rebounds":5,"rebounds":7,"points":23}}
        self.team={"team_minutes_total":240,"game_minutes":48,"totals":{
            "field_goals_attempted":80,"free_throws_attempted":20,"turnovers":12,
            "field_goals_made":40,"offensive_rebounds":10,"defensive_rebounds":30,
            "rebounds":40,"points":110}}
        self.opponent={"totals":{"offensive_rebounds":8,"defensive_rebounds":28,
            "rebounds":36,"points":102}}
    def test_usage_percentage_and_pace_are_computed(self):
        out=build_advanced_player_metrics(self.player,self.team,self.opponent)
        expected=100*(15+.44*5+2)/((80+.44*20+12)*30/48)
        self.assertAlmostEqual(out["usage_percentage"],expected)
        self.assertAlmostEqual(out["team_pace_per_48"],80+.44*20-10+12)
    def test_assist_and_rebound_percentages_require_context(self):
        out=build_advanced_player_metrics(self.player,self.team,self.opponent)
        self.assertIsNotNone(out["assist_percentage"])
        self.assertIsNotNone(out["total_rebound_percentage"])
    def test_missing_opponent_data_withholds_rebound_percentage(self):
        out=build_advanced_player_metrics(self.player,self.team,None)
        self.assertIsNone(out["total_rebound_percentage"])
    def test_missing_team_denominators_withhold_usage(self):
        out=build_advanced_player_metrics(self.player,{"team_minutes_total":240})
        self.assertIsNone(out["usage_percentage"])
    def test_partial_player_observation_blocks_usage(self):
        player={"minutes":30,"games":2,"observations":{"field_goals_attempted":1,"free_throws_attempted":2,"turnovers":2},
            "totals":{"field_goals_attempted":15,"free_throws_attempted":5,"turnovers":2}}
        out=build_advanced_player_metrics(player,self.team,self.opponent)
        self.assertIsNone(out["usage_percentage"])
    def test_incomplete_team_context_blocks_usage(self):
        team=dict(self.team,stat_coverage={"field_goals_attempted":{"known_player_rows":4,"played_player_rows":5}})
        out=build_advanced_player_metrics(self.player,team,self.opponent)
        self.assertIsNone(out["usage_percentage"])
    def test_overtime_game_duration_changes_pace_normalization(self):
        team=dict(self.team,game_minutes=53)
        out=build_advanced_player_metrics(self.player,team,self.opponent)
        self.assertAlmostEqual(out["team_pace_per_48"],(80+.44*20-10+12)*48/53)

if __name__=="__main__":
    unittest.main()
