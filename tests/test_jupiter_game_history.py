import unittest
from engine.jupiter_game_history import reconstruct_game_history

def row(pid,team,game,points,home):
    return {"player_id":pid,"team_id":team,"game_id":game,"game_date_utc":"2026-12-01T03:00:00Z",
      "season_id":"2026-27","minutes_seconds":1800,"participation_status":"PLAYED",
      "is_home":home,"stats":{"points":points},"ingested_at_utc":"2026-12-02T00:00:00Z"}

class GameHistoryTests(unittest.TestCase):
    def test_reconstructs_match_total_and_home_away(self):
        rows=[row("p1","t1","g1",20,True),row("p2","t1","g1",10,True),
              row("p3","t2","g1",18,False),row("p4","t2","g1",12,False)]
        game=reconstruct_game_history(rows)["games"][0]
        self.assertEqual(game["combined_points"],60)
        self.assertEqual(game["home_team_id"],"t1")
        self.assertEqual(game["away_team_id"],"t2")
        self.assertEqual(game["status"],"RECONSTRUCTED")
    def test_missing_team_points_withholds_match_total(self):
        rows=[row("p1","t1","g1",20,True),row("p2","t2","g1",None,False)]
        game=reconstruct_game_history(rows)["games"][0]
        self.assertIsNone(game["combined_points"])
    def test_single_team_is_review_required(self):
        game=reconstruct_game_history([row("p1","t1","g1",20,True)])["games"][0]
        self.assertEqual(game["status"],"REVIEW_REQUIRED")
        self.assertIsNone(game["combined_points"])
    def test_empty_history_explicit(self):
        self.assertEqual(reconstruct_game_history([])["status"],"EMPTY")

if __name__=="__main__": unittest.main()
