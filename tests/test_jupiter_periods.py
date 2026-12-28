import unittest
from engine.jupiter_periods import build_game_scorecards, validate_team_game_score

def score(team,home,final):
    return {"game_id":"g1","team_id":team,"opponent_team_id":"away" if home else "home",
      "is_home":home,"game_date_utc":"2026-12-01T00:00:00Z","period_points":[{"period_number":1,"points":25},{"period_number":2,"points":27},
      {"period_number":3,"points":28},{"period_number":4,"points":30}],"final_points":final,
      "source_provider":"test","source_record_id":team,"ingested_at_utc":"2026-12-01T00:00:00Z",
      "raw_payload_hash":"a"*64}

class JupiterPeriodTests(unittest.TestCase):
    def test_halves_total_and_margin(self):
        game=build_game_scorecards([score("home",True,110),score("away",False,100)])["games"][0]
        self.assertEqual(game["combined_final_points"],210)
        self.assertEqual(game["home_minus_away_margin"],10)
        self.assertEqual(game["combined_first_half_points"],104)
        self.assertEqual(game["combined_second_half_points"],116)
    def test_missing_period_does_not_invent_half(self):
        r=score("home",True,110); r["period_points"]=r["period_points"][:1]
        game=build_game_scorecards([r,score("away",False,100)])["games"][0]
        self.assertIsNone(game["combined_first_half_points"])
    def test_duplicate_period_rejected(self):
        r=score("home",True,110); r["period_points"].append({"period_number":1,"points":3})
        with self.assertRaisesRegex(ValueError,"duplicate_period"): validate_team_game_score(r)
    def test_point_in_time_excludes_late_ingestion(self):
        from engine.jupiter_periods import point_in_time_team_game_scores
        late=score("home",True,110); late["ingested_at_utc"]="2026-12-29T00:00:00Z"
        selected=point_in_time_team_game_scores([late],as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(selected,[])
    def test_two_team_gate(self):
        game=build_game_scorecards([score("home",True,110)])["games"][0]
        self.assertIsNone(game["combined_final_points"])
        self.assertIn("GAME_REQUIRES_EXACTLY_TWO_TEAM_ROWS",game["warnings"])

if __name__=="__main__": unittest.main()
