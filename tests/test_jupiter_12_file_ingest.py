import unittest
from engine.jupiter_file_ingest import parse_local_payload
from engine.jupiter_schedule_reconciliation import reconcile_schedules

class JupiterLocalFileIngestTests(unittest.TestCase):
    def test_csv_exact_bytes_and_manifest(self):
        raw = b"game_id,home\n001,NYK\n"
        out = parse_local_payload(raw, file_format="csv", ingested_at_utc="2026-12-28T12:00:00Z",
            provider_label="local_export", resource="schedule", file_name="games.csv")
        self.assertEqual(out["manifest"]["record_count"], 1)
        self.assertEqual(out["rows"][0]["game_id"], "001")
        self.assertEqual(out["raw_payload_bytes"], raw)
        self.assertEqual(out["parse_audit"]["normalization_performed"], False)

    def test_json_nested_records_path(self):
        raw = b'{"data":{"games":[{"id":"g1"}]}}'
        out = parse_local_payload(raw, file_format="json", records_path="data.games",
            ingested_at_utc="2026-12-28T12:00:00Z", provider_label="archive",
            resource="schedule", file_name="games.json")
        self.assertEqual(out["rows"], [{"id":"g1"}])

    def test_csv_duplicate_headers_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate_csv_headers"):
            parse_local_payload(b"id,id\n1,2\n", file_format="csv",
                ingested_at_utc="2026-12-28T12:00:00Z", provider_label="x",
                resource="schedule", file_name="x.csv")


    def test_parquet_requires_optional_engine_or_rejects_invalid_bytes(self):
        try:
            import pyarrow.parquet  # noqa: F401
        except ImportError:
            expected = "parquet_support_requires_pyarrow"
        else:
            expected = "invalid_parquet_payload"
        with self.assertRaisesRegex(ValueError, expected):
            parse_local_payload(b"not-a-parquet-file", file_format="parquet",
                ingested_at_utc="2026-12-28T12:00:00Z", provider_label="sportsdataverse_nba_stats",
                resource="player_game_boxscore", file_name="player_boxscores_2025.parquet")

    def test_naive_ingestion_timestamp_rejected(self):
        with self.assertRaisesRegex(ValueError, "timezone_required"):
            parse_local_payload(b"id\n1\n", file_format="csv", ingested_at_utc="2026-12-28T12:00:00",
                provider_label="x", resource="schedule", file_name="x.csv")

class JupiterScheduleReconciliationTests(unittest.TestCase):
    def row(self, provider, game_id, status="FINAL"):
        return {"season_id":"2026-27","competition":"NBA","home_team_id":"team-a",
            "away_team_id":"team-b","game_date_utc":"2026-12-20T00:00:00Z",
            "source_provider":provider,"game_id":game_id,"status":status}
    def test_exact_cross_source_fixture_match(self):
        out = reconcile_schedules([self.row("espn","e1"), self.row("nba_stats","n1")])
        self.assertEqual(out["cross_source_match_count"], 1)
        self.assertIsNone(out["fixtures"][0]["canonical_game_id"])
    def test_status_conflict_preserved(self):
        out = reconcile_schedules([self.row("a","a1","FINAL"), self.row("b","b1","POSTPONED")])
        self.assertEqual(out["conflict_count"], 1)
        self.assertIn("STATUS_DISAGREEMENT", out["fixtures"][0]["conflict_reasons"])
    def test_same_provider_multiple_ids_flagged(self):
        out = reconcile_schedules([self.row("a","a1"), self.row("a","a2")])
        self.assertEqual(out["conflict_count"], 1)
    def test_invalid_fixture_not_joined(self):
        row = self.row("a","a1"); row["home_team_id"] = None
        out = reconcile_schedules([row])
        self.assertEqual(out["invalid_observation_count"], 1)
        self.assertEqual(out["fixture_count"], 0)

if __name__ == "__main__": unittest.main()
