import unittest
from engine.historical_store import validate_player_game_fact, point_in_time_facts, deduplicate_facts, coverage_report, build_player_timeline, canonical_hash

def fact(**overrides):
    row = {"player_id":"p-1","game_id":"g-1","game_date_utc":"2026-12-01T03:00:00Z","season_id":"2026-27",
           "team_id":"team-1","minutes_seconds":1800,"stats":{"points":22,"rebounds":None},
           "source_provider":"test","source_record_id":"r-1","source_published_at":"2026-12-01T05:00:00Z",
           "ingested_at_utc":"2026-12-01T05:01:00Z","raw_payload_hash":"a"*64}
    row.update(overrides); return row

class HistoricalStoreTests(unittest.TestCase):
    def test_missing_stat_is_not_zero(self): self.assertIsNone(validate_player_game_fact(fact())["stats"]["rebounds"])
    def test_plus_minus_can_be_negative(self): self.assertEqual(validate_player_game_fact(fact(stats={"plus_minus":-7}))["stats"]["plus_minus"],-7.0)
    def test_invalid_fact_rejected(self):
        with self.assertRaises(ValueError): validate_player_game_fact(fact(minutes_seconds=-1))
    def test_late_published_observation_excluded(self):
        self.assertEqual(point_in_time_facts([fact(source_published_at="2026-12-03T00:00:00Z")],as_of_utc="2026-12-02T00:00:00Z"),[])
    def test_known_completed_game_included(self): self.assertEqual(len(point_in_time_facts([fact()],as_of_utc="2026-12-02T00:00:00Z")),1)
    def test_exact_duplicate_removed(self): self.assertEqual(deduplicate_facts([fact(),fact()])["unique_count"],1)
    def test_conflicting_versions_flagged(self):
        self.assertEqual(len(deduplicate_facts([fact(),fact(raw_payload_hash="b"*64,source_record_id="r-2")])["conflicts"]),1)
    def test_coverage_never_claims_league_completeness(self):
        self.assertEqual(coverage_report([fact()])["league_completeness"],"NOT_ESTABLISHED")
    def test_future_role_report_excluded(self):
        events=[{"player_id":"p-1","effective_at":"2026-12-01T10:00:00Z","published_at":"2026-12-02T10:00:00Z","role":"starter"}]
        result=build_player_timeline("p-1",role_events=events,as_of_utc="2026-12-02T09:00:00Z")
        self.assertEqual(result["timelines"]["role"],[])
    def test_hash_order_independent(self): self.assertEqual(canonical_hash({"a":1,"b":2}),canonical_hash({"b":2,"a":1}))

if __name__ == "__main__": unittest.main()
