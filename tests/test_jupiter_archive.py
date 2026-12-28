import hashlib, tempfile, unittest
from pathlib import Path
from engine.jupiter_archive import JupiterArchive

def setup_batch(batch="b1"):
    raw=b'{"rows":[{"player":"p1"}]}'
    digest=hashlib.sha256(raw).hexdigest()
    manifest={"batch_id":batch,"provider":"test","resource":"player_game_logs",
      "request_fingerprint":"b"*64,"fetched_at_utc":"2026-12-03T00:00:00Z",
      "raw_payload_sha256":digest,"record_count":1,"schema_version":"1",
      "adapter_version":"test-1","status":"FETCHED"}
    fact={"player_id":"p1","game_id":"g1","game_date_utc":"2026-12-01T00:00:00Z",
      "team_id":"t1","minutes_seconds":1800,"source_provider":"test",
      "source_record_id":"row-1","ingested_at_utc":"2026-12-03T00:00:00Z",
      "raw_payload_hash":digest,"stats":{"points":20}}
    return manifest,raw,[fact]

class JupiterArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.archive=JupiterArchive(Path(self.tmp.name)/"jupiter.sqlite")
    def tearDown(self): self.tmp.cleanup()
    def test_archive_raw_batch_and_reconstruct_snapshot(self):
        m,raw,facts=setup_batch()
        result=self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts)
        self.assertEqual(result["status"],"ARCHIVED_IMMUTABLY")
        snap=self.archive.read_snapshot(as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(snap["fact_count"],1)
        self.assertEqual(snap["source_manifest_ids"],["b1"])
        self.assertEqual(self.archive.audit()["integrity"],"OK")
    def test_same_batch_cannot_be_overwritten(self):
        m,raw,facts=setup_batch()
        self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts)
        with self.assertRaises(Exception):
            self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts)
    def test_quarantined_source_rows_can_exceed_accepted_facts(self):
        m,raw,facts=setup_batch()
        m["record_count"]=2
        result=self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts,source_record_count=2)
        self.assertEqual(result["source_record_count"],2)
        self.assertEqual(result["fact_count"],1)
    def test_raw_hash_mismatch_rejected(self):
        m,raw,facts=setup_batch()
        with self.assertRaisesRegex(ValueError,"hash_mismatch"):
            self.archive.ingest_batch(manifest=m,raw_payload=b"changed",facts=facts)
    def test_late_ingested_fact_not_visible_in_old_snapshot(self):
        m,raw,facts=setup_batch()
        self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts)
        old=self.archive.read_snapshot(as_of_utc="2026-12-02T00:00:00Z")
        new=self.archive.read_snapshot(as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(old["fact_count"],0)
        self.assertEqual(new["fact_count"],1)
    def test_archive_is_append_only(self):
        m,raw,facts=setup_batch()
        self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts)
        import sqlite3
        with sqlite3.connect(self.archive.path) as db:
            with self.assertRaisesRegex(sqlite3.IntegrityError,"APPEND_ONLY"):
                db.execute("DELETE FROM player_game_facts")

    def test_archive_team_game_scorecards_and_quarantine(self):
        m,raw,facts=setup_batch()
        scores=[]
        for team,home,final in (("t1",True,110),("t2",False,100)):
            scores.append({"game_id":"g1","team_id":team,"is_home":home,"game_date_utc":"2026-12-01T00:00:00Z","final_points":final,
                "period_points":[{"period_number":i+1,"points":v} for i,v in enumerate([25,27,28,30] if final==110 else [22,24,26,28])],
                "source_provider":"test","source_record_id":"score-"+team,
                "ingested_at_utc":"2026-12-03T00:00:00Z","raw_payload_hash":m["raw_payload_sha256"]})
        result=self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts,
            team_game_scores=scores,quarantine_rows=[{"row_index":2,"reason":"unmapped_player"}])
        self.assertEqual(result["team_game_score_count"],2)
        self.assertEqual(result["quarantined_row_count"],1)
        card=self.archive.read_scorecards(as_of_utc="2026-12-28T00:00:00Z")["games"][0]
        self.assertEqual(card["combined_final_points"],210)
        self.assertEqual(card["home_minus_away_margin"],10)
        self.assertEqual(self.archive.audit()["counts"]["quarantined_rows"],1)
        coverage=self.archive.coverage_audit(as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(coverage["scorecard_game_count"],1)
        self.assertEqual(coverage["complete_scorecards"],1)
        self.assertIsNone(coverage["expected_game_denominator"])


    def test_source_coverage_report_is_scoped_and_does_not_claim_completeness(self):
        m,raw,facts=setup_batch()
        m["record_count"]=2
        self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts,
            quarantine_rows=[{"row_index":4,"reason":"unmapped_player"}],source_record_count=2)
        report=self.archive.source_coverage_report(as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(report["provider_count"],1)
        self.assertEqual(report["provider_resources"][0]["provider"],"test")
        self.assertEqual(report["provider_resources"][0]["accepted_player_game_facts"],1)
        self.assertEqual(report["provider_resources"][0]["manifest_record_count"],2)
        self.assertEqual(report["provider_resources"][0]["quarantined_rows"],1)
        self.assertIsNone(report["expected_game_denominator"])
        self.assertEqual(report["completeness"],"NOT_ESTABLISHED_WITHOUT_VERIFIED_SCHEDULE_DENOMINATOR")

    def test_source_coverage_report_respects_as_of_cutoff(self):
        m,raw,facts=setup_batch()
        self.archive.ingest_batch(manifest=m,raw_payload=raw,facts=facts)
        report=self.archive.source_coverage_report(as_of_utc="2026-12-02T00:00:00Z")
        self.assertEqual(report["provider_resources"],[])
        self.assertEqual(report["provider_count"],0)

    def test_source_coverage_report_requires_timezone(self):
        with self.assertRaisesRegex(ValueError,"timezone_required"):
            self.archive.source_coverage_report(as_of_utc="2026-12-28T00:00:00")


    def test_archive_schedule_observations_and_coverage_denominator(self):
        import hashlib
        raw=b'{"schedule":"rows"}'
        digest=hashlib.sha256(raw).hexdigest()
        manifest={"batch_id":"schedule-batch","provider":"schedule_ref","resource":"schedule",
            "request_fingerprint":"c"*64,"fetched_at_utc":"2026-12-03T00:00:00Z",
            "raw_payload_sha256":digest,"record_count":2,"schema_version":"1",
            "adapter_version":"test-1","status":"FETCHED"}
        schedule_rows=[]
        for game in ("g1","g2"):
            schedule_rows.append({"game_id":game,"season_id":"2026-27","competition":"NBA_REGULAR_SEASON",
                "game_date_utc":"2026-12-01T00:00:00Z","home_team_id":"home-"+game,"away_team_id":"away-"+game,
                "status":"FINAL","source_provider":"schedule_ref","source_record_id":"schedule-"+game,
                "source_published_at":"2026-12-02T00:00:00Z","ingested_at_utc":"2026-12-03T00:00:00Z",
                "raw_payload_hash":digest})
        self.archive.ingest_batch(manifest=manifest,raw_payload=raw,facts=[],
            schedule_observations=schedule_rows,source_record_count=2)
        score_raw=b'{"scores":"rows"}'
        score_digest=hashlib.sha256(score_raw).hexdigest()
        score_manifest={"batch_id":"score-batch","provider":"score_ref","resource":"team_game_scores",
            "request_fingerprint":"d"*64,"fetched_at_utc":"2026-12-03T00:00:00Z",
            "raw_payload_sha256":score_digest,"record_count":3,"schema_version":"1",
            "adapter_version":"test-1","status":"FETCHED"}
        scores=[]
        for game,team in (("g1","home-g1"),("g1","away-g1"),("g2","home-g2")):
            scores.append({"game_id":game,"team_id":team,"game_date_utc":"2026-12-01T00:00:00Z",
                "final_points":100,"period_points":[{"period_number":i,"points":25} for i in range(1,5)],
                "source_provider":"score_ref","source_record_id":game+"-"+team,
                "ingested_at_utc":"2026-12-03T00:00:00Z","raw_payload_hash":score_digest})
        self.archive.ingest_batch(manifest=score_manifest,raw_payload=score_raw,facts=[],
            team_game_scores=scores,source_record_count=3)
        report=self.archive.schedule_coverage_report(as_of_utc="2026-12-05T00:00:00Z",
            schedule_provider="schedule_ref",season_id="2026-27")
        self.assertEqual(report["expected_games"],2)
        self.assertEqual(report["covered_games_with_two_team_scores"],1)
        self.assertEqual(report["partial_score_games"],1)
        self.assertEqual(self.archive.audit()["counts"]["schedule_observations"],2)

if __name__=="__main__": unittest.main()
