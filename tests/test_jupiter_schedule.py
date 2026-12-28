import unittest
from engine.jupiter_schedule import validate_schedule_observation, point_in_time_schedule, schedule_coverage

def schedule(game="g1", status="FINAL", published="2026-12-02T00:00:00Z", ingested="2026-12-02T00:00:00Z"):
    return {"game_id":game,"season_id":"2026-27","competition":"NBA_REGULAR_SEASON",
        "game_date_utc":"2026-12-01T00:00:00Z","home_team_id":"home","away_team_id":"away",
        "status":status,"source_provider":"schedule_ref","source_record_id":"src-"+game+"-"+published,
        "source_published_at":published,"ingested_at_utc":ingested,"raw_payload_hash":"a"*64}

def score(game,team,ingested="2026-12-03T00:00:00Z"):
    return {"game_id":game,"team_id":team,"ingested_at_utc":ingested}

class JupiterScheduleTests(unittest.TestCase):
    def test_validate_schedule_contract(self):
        self.assertEqual(validate_schedule_observation(schedule())["status"],"FINAL")
    def test_rejects_same_home_and_away(self):
        row=schedule(); row["away_team_id"]="home"
        with self.assertRaisesRegex(ValueError,"home_away_team_collision"): validate_schedule_observation(row)
    def test_point_in_time_uses_latest_visible_revision(self):
        old=schedule(status="SCHEDULED")
        new=schedule(status="POSTPONED",published="2026-12-04T00:00:00Z",ingested="2026-12-04T00:00:00Z")
        rows=point_in_time_schedule([old,new],as_of_utc="2026-12-03T00:00:00Z",provider="schedule_ref")
        self.assertEqual(rows[0]["status"],"SCHEDULED")
        later=point_in_time_schedule([old,new],as_of_utc="2026-12-05T00:00:00Z",provider="schedule_ref")
        self.assertEqual(later[0]["status"],"POSTPONED")
    def test_provider_and_season_scope(self):
        other=schedule(); other["source_provider"]="other"
        rows=point_in_time_schedule([schedule(),other],as_of_utc="2026-12-05T00:00:00Z",provider="other",season_id="2026-27")
        self.assertEqual(len(rows),1); self.assertEqual(rows[0]["source_provider"],"other")
    def test_schedule_denominator_measures_complete_and_partial_games(self):
        expected=[schedule("g1"),schedule("g2"),schedule("g3","CANCELLED")]
        scores=[score("g1","home"),score("g1","away"),score("g2","home")]
        report=schedule_coverage(expected,scores,as_of_utc="2026-12-05T00:00:00Z",provider="schedule_ref",season_id="2026-27")
        self.assertEqual(report["expected_games"],2)
        self.assertEqual(report["covered_games_with_two_team_scores"],1)
        self.assertEqual(report["partial_score_games"],1)
        self.assertEqual(report["missing_score_games"],0)
        self.assertEqual(report["coverage_rate"],0.5)
    def test_future_games_are_not_in_historical_coverage_denominator(self):
        future=schedule("future")
        future["game_date_utc"]="2026-12-10T00:00:00Z"
        report=schedule_coverage([future],[],as_of_utc="2026-12-05T00:00:00Z",provider="schedule_ref")
        self.assertEqual(report["expected_games"],0)
        self.assertEqual(report["coverage_rate"],None)

    def test_postponed_games_are_not_treated_as_missing_final_scores(self):
        postponed=schedule("p1","POSTPONED")
        report=schedule_coverage([postponed],[],as_of_utc="2026-12-05T00:00:00Z",provider="schedule_ref")
        self.assertEqual(report["expected_games"],0)
        self.assertEqual(report["postponed_games_excluded"],1)

    def test_late_source_update_is_not_visible_before_update_time(self):
        revised=schedule(status="POSTPONED")
        revised["source_updated_at"]="2026-12-06T00:00:00Z"
        rows=point_in_time_schedule([revised],as_of_utc="2026-12-05T00:00:00Z",provider="schedule_ref")
        self.assertEqual(rows,[])

    def test_late_score_not_counted(self):
        expected=[schedule("g1")]
        scores=[score("g1","home","2026-12-06T00:00:00Z"),score("g1","away")]
        report=schedule_coverage(expected,scores,as_of_utc="2026-12-05T00:00:00Z",provider="schedule_ref")
        self.assertEqual(report["covered_games_with_two_team_scores"],0)
        self.assertEqual(report["partial_score_games"],1)

if __name__=="__main__": unittest.main()
