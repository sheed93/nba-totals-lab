import unittest
from engine.jupiter_longitudinal import reconstruct_player_career,reconstruct_team_history

def f(pid,team,game,day,season="2025-26",minutes=1800):
    return {"player_id":pid,"team_id":team,"game_id":game,"game_date_utc":day+"T03:00:00Z",
      "ingested_at_utc":"2026-12-20T00:00:00Z","season_id":season,"minutes_seconds":minutes}

class LongitudinalTests(unittest.TestCase):
    def test_player_team_stints_and_seasons(self):
        rows=[f("p1","t1","g1","2025-10-01"),f("p1","t1","g2","2025-10-02"),
              f("p1","t2","g3","2026-02-01","2025-26")]
        out=reconstruct_player_career(rows,player_id="p1",as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(out["career_games"],3)
        self.assertEqual(out["team_stints"]["t1"]["games"],2)
        self.assertEqual(out["team_stints"]["t2"]["games"],1)
        self.assertEqual(len(out["chronological_team_stints"]),2)
        self.assertTrue(out["unknown_gaps_are_not_INFERRED_TRADES"])
    def test_future_events_excluded(self):
        events=[{"player_id":"p1","effective_at":"2026-12-29T00:00:00Z",
          "published_at":"2026-12-20T00:00:00Z","event_type":"trade"}]
        out=reconstruct_player_career([],player_id="p1",as_of_utc="2026-12-28T00:00:00Z",roster_events=events)
        self.assertEqual(out["verified_roster_events"],[])
    def test_team_minute_share_history(self):
        rows=[f("p1","t1","g1","2025-10-01",minutes=2400),
              f("p2","t1","g1","2025-10-01",minutes=1200)]
        out=reconstruct_team_history(rows,team_id="t1",as_of_utc="2026-12-28T00:00:00Z")
        shares=out["season_history"]["2025-26"]["top_minute_shares"]
        self.assertAlmostEqual(shares[0]["share"],2/3)
    def test_season_stat_history_preserves_observation_coverage(self):
        a=f("p1","t1","g1","2025-10-01")
        b=f("p1","t1","g2","2025-10-02")
        a["stats"]={"points":20,"rebounds":8}
        b["stats"]={"points":None,"rebounds":6}
        out=reconstruct_player_career([a,b],player_id="p1",as_of_utc="2026-12-28T00:00:00Z")
        points=out["season_stat_history"]["2025-26"]["points"]
        self.assertEqual(points["total"],20)
        self.assertEqual(points["observations"],1)
        self.assertIsNone(points["per36"])
        rebounds=out["season_stat_history"]["2025-26"]["rebounds"]
        self.assertEqual(rebounds["total"],14)
        self.assertEqual(rebounds["observations"],2)
    def test_late_ingested_data_excluded(self):
        row=f("p1","t1","g1","2025-10-01")
        row["ingested_at_utc"]="2026-12-31T00:00:00Z"
        out=reconstruct_player_career([row],player_id="p1",as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(out["career_games"],0)

if __name__=="__main__": unittest.main()
