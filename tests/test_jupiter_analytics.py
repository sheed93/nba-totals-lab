import unittest
from engine.jupiter_analytics import build_analytics_snapshot

def fact(pid,gid,day,pts,ingest="2026-12-20T00:00:00Z"):
    return {"player_id":pid,"game_id":gid,"team_id":"t1","game_date_utc":day+"T03:00:00Z",
        "season_id":"2026-27","minutes_seconds":1800,"stats":{"points":pts},
        "source_provider":"test","source_record_id":gid+pid,"ingested_at_utc":ingest,
        "raw_payload_hash":"a"*64}

class JupiterAnalyticsTests(unittest.TestCase):
    def test_snapshot_connects_player_and_team_layers(self):
        rows=[fact("p1","g1","2026-12-01",20),fact("p2","g1","2026-12-01",10)]
        snap=build_analytics_snapshot(rows,as_of_utc="2026-12-30T00:00:00Z")
        self.assertEqual(snap["player_count"],2)
        self.assertEqual(snap["player_profiles"]["p1"]["scope_total"]["per_game"]["points"],20)
        self.assertEqual(snap["team_game_statistics"]["team_game_rows"][0]["team_totals"]["points"],30)
    def test_snapshot_excludes_future_and_late_ingested_facts(self):
        rows=[fact("p1","g1","2026-12-01",20),fact("p1","g2","2026-12-29",99),
              fact("p1","g3","2026-12-02",77,"2026-12-31T00:00:00Z")]
        snap=build_analytics_snapshot(rows,as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(snap["source_fact_count"],1)
        self.assertEqual(snap["player_profiles"]["p1"]["games_in_scope"],1)
    def test_season_scope_applies_to_both_layers(self):
        rows=[fact("p1","g1","2026-12-01",20),fact("p1","g2","2026-12-02",30)]
        rows[1]["season_id"]="2025-26"
        snap=build_analytics_snapshot(rows,as_of_utc="2026-12-30T00:00:00Z",season_id="2026-27")
        self.assertEqual(snap["source_fact_count"],1)
    def test_snapshot_includes_career_team_history_and_feature_candidates(self):
        rows=[fact("p1","g1","2026-12-01",20),fact("p2","g1","2026-12-01",10)]
        snap=build_analytics_snapshot(rows,as_of_utc="2026-12-30T00:00:00Z")
        self.assertEqual(snap["player_careers"]["p1"]["career_games"],1)
        self.assertEqual(snap["team_histories"]["t1"]["team_game_count"],1)
        self.assertEqual(snap["game_histories"]["game_count"],1)
        self.assertEqual(snap["prediction_feature_candidates"]["p1"]["features"]["points_per_game"],20)
        self.assertEqual(snap["prediction_feature_candidates"]["p1"]["prediction_eligibility"],"RESEARCH_FEATURES_ONLY")
    def test_season_filter_does_not_truncate_career_memory(self):
        rows=[fact("p1","g1","2025-12-01",15),fact("p1","g2","2026-12-01",25)]
        rows[0]["season_id"]="2025-26"
        snap=build_analytics_snapshot(rows,as_of_utc="2026-12-30T00:00:00Z",season_id="2026-27")
        self.assertEqual(snap["source_fact_count"],1)
        self.assertEqual(snap["history_fact_count"],2)
        self.assertEqual(snap["player_careers"]["p1"]["career_games"],2)
        self.assertEqual(snap["player_profiles"]["p1"]["games_in_scope"],1)
    def test_snapshot_contains_reproducible_memory_fingerprint(self):
        rows=[fact("p1","g1","2026-12-01",20)]
        snap=build_analytics_snapshot(rows,as_of_utc="2026-12-30T00:00:00Z")
        self.assertEqual(snap["memory_snapshot"]["fact_count"],1)
        self.assertEqual(len(snap["memory_snapshot"]["snapshot_fingerprint"]),64)
        self.assertEqual(snap["memory_snapshot"]["memory_version"],"jupiter-memory-1.0")
    def test_empty_snapshot_is_explicit(self):
        snap=build_analytics_snapshot([],as_of_utc="2026-12-30T00:00:00Z")
        self.assertEqual(snap["player_count"],0)
        self.assertEqual(snap["data_quality"]["league_completeness"],"NOT_ESTABLISHED")

if __name__=="__main__":
    unittest.main()
