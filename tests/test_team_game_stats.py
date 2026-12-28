import unittest
from engine.team_game_stats import build_team_game_boxscores

def row(pid,stats,status="PLAYED"):
    return {"game_id":"g1","team_id":"t1","player_id":pid,"participation_status":status,
            "stats":stats}

class TeamGameStatsTests(unittest.TestCase):
    def test_complete_team_totals_and_estimated_possessions(self):
        rows=[row("p1",{"points":20,"field_goals_attempted":15,"free_throws_attempted":4,
                       "offensive_rebounds":2,"turnovers":3}),
              row("p2",{"points":10,"field_goals_attempted":8,"free_throws_attempted":2,
                       "offensive_rebounds":1,"turnovers":1})]
        out=build_team_game_boxscores(rows)["team_game_rows"][0]
        self.assertEqual(out["team_totals"]["points"],30)
        self.assertAlmostEqual(out["estimated_possessions"],15+8+.44*6-3+4)
        self.assertAlmostEqual(out["estimated_offensive_rating"],30/out["estimated_possessions"]*100)
    def test_missing_player_stat_makes_team_total_unknown(self):
        rows=[row("p1",{"points":20}),row("p2",{"points":None})]
        out=build_team_game_boxscores(rows)["team_game_rows"][0]
        self.assertIsNone(out["team_totals"]["points"])
        self.assertIn("INCOMPLETE_PLAYER_STAT_COVERAGE",out["warnings"])
    def test_dnp_row_does_not_reduce_played_stat_coverage(self):
        rows=[row("p1",{"points":20}),row("p2",{"points":None},"DNP")]
        out=build_team_game_boxscores(rows)["team_game_rows"][0]
        self.assertEqual(out["team_totals"]["points"],20)
    def test_no_possession_estimate_without_required_inputs(self):
        out=build_team_game_boxscores([row("p1",{"points":20})])["team_game_rows"][0]
        self.assertIsNone(out["estimated_possessions"])
        self.assertIsNone(out["estimated_offensive_rating"])
    def test_duplicate_player_rows_flagged(self):
        r=row("p1",{"points":20})
        out=build_team_game_boxscores([r,r])["team_game_rows"][0]
        self.assertIn("DUPLICATE_PLAYER_ROWS",out["warnings"])

if __name__=="__main__":
    unittest.main()
