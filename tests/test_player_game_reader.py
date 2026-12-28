import hashlib
import unittest
from engine.player_game_reader import parse_minutes, normalize_player_game_rows
from engine.player_identity import empty_registry as empty_players, register_player
from engine.team_identity import empty_registry as empty_teams, register_team
from engine.jupiter_pipeline import ingest_player_game_batch

class PlayerGameReaderTests(unittest.TestCase):
    def setUp(self):
        self.players, self.teams = empty_players(), empty_teams()
        self.pid = register_player(self.players, display_name="Test Player", provider="sportradar", external_id="p1")
        self.tid = register_team(self.teams, franchise_name="Test Team", provider="sportradar", external_id="t1")
        self.mapping = {"game_id":"gid","game_date_utc":"date","player_external_id":"pid",
            "team_external_id":"tid","source_record_id":"rid","minutes":"min",
            "season_id":"season","participation_status":"status","is_home":"home",
            "stats":{"points":"pts","rebounds":"reb","assists":"ast"}}
        self.row = {"gid":"g1","date":"2026-12-01T03:00:00Z","pid":"p1","tid":"t1",
            "rid":"r1","min":"32:30","season":"2026-27","status":"PLAYED","home":True,
            "pts":"24","reb":"8","ast":None}
    def test_minutes_parser(self):
        self.assertEqual(parse_minutes("32:30"),1950)
        self.assertEqual(parse_minutes(32.5),1950)
        self.assertIsNone(parse_minutes(None))
    def test_reader_maps_exact_crosswalk_and_preserves_null(self):
        result = normalize_player_game_rows([self.row], provider="sportradar",
            field_map=self.mapping, player_registry=self.players, team_registry=self.teams,
            ingested_at_utc="2026-12-02T00:00:00Z", raw_payload_hash="a"*64)
        self.assertEqual(result["accepted_rows"],1)
        fact=result["facts"][0]
        self.assertEqual(fact["player_id"],self.pid)
        self.assertEqual(fact["team_id"],self.tid)
        self.assertEqual(fact["minutes_seconds"],1950)\n        self.assertTrue(fact["is_home"])
        self.assertIsNone(fact["stats"]["assists"])
    def test_unknown_player_quarantined_not_fuzzy_matched(self):
        row=dict(self.row,pid="unknown")
        result=normalize_player_game_rows([row],provider="sportradar",field_map=self.mapping,
            player_registry=self.players,team_registry=self.teams,
            ingested_at_utc="2026-12-02T00:00:00Z",raw_payload_hash="a"*64)
        self.assertEqual(result["accepted_rows"],0)
        self.assertIn("unresolved_player",result["rejected_rows"][0]["reason"])
    def test_dnp_is_distinguished_from_missing_player_row(self):
        row=dict(self.row,min=None,status="DNP",pts=None,reb=None,ast=None)
        result=normalize_player_game_rows([row],provider="sportradar",field_map=self.mapping,
            player_registry=self.players,team_registry=self.teams,
            ingested_at_utc="2026-12-02T00:00:00Z",raw_payload_hash="a"*64)
        self.assertEqual(result["facts"][0]["participation_status"],"DNP")
        self.assertEqual(result["facts"][0]["minutes_seconds"],0)
    def test_missing_minutes_unknown_status_quarantined(self):
        row=dict(self.row,min=None,status=None)
        result=normalize_player_game_rows([row],provider="sportradar",field_map=self.mapping,
            player_registry=self.players,team_registry=self.teams,
            ingested_at_utc="2026-12-02T00:00:00Z",raw_payload_hash="a"*64)
        self.assertEqual(result["accepted_rows"],0)
    def test_pipeline_verifies_raw_bytes_and_manifest_count(self):
        import json
        raw=json.dumps([self.row],separators=(",",":")).encode()
        digest=hashlib.sha256(raw).hexdigest()
        manifest={"batch_id":"b1","provider":"sportradar","resource":"player_game_logs",
            "request_fingerprint":"b"*64,"fetched_at_utc":"2026-12-02T00:00:00Z",
            "raw_payload_sha256":digest,"record_count":1,"schema_version":"1",
            "adapter_version":"test","status":"FETCHED"}
        result=ingest_player_game_batch(manifest=manifest,raw_payload_bytes=raw,rows=[self.row],
            field_map=self.mapping,player_registry=self.players,team_registry=self.teams)
        self.assertEqual(result["ingestion_status"],"ACCEPTED")
        self.assertEqual(result["stages"]["raw_hash"],"VERIFIED")
    def test_pipeline_rejects_hash_mismatch(self):
        with self.assertRaisesRegex(ValueError,"raw_payload_hash_mismatch"):
            ingest_player_game_batch(manifest={"batch_id":"b","provider":"x","resource":"r",
                "request_fingerprint":"b"*64,"fetched_at_utc":"2026-12-02T00:00:00Z",
                "raw_payload_sha256":"a"*64,"record_count":0,"schema_version":"1",
                "adapter_version":"test","status":"EMPTY"},raw_payload_bytes=b"[]",rows=[],
                field_map=self.mapping,player_registry=self.players,team_registry=self.teams)

    def test_negative_plus_minus_is_valid_in_normalized_fact(self):
        row = dict(self.row, pts="12")
        mapping = dict(self.mapping, stats={"points":"pts", "plus_minus":"pm"})
        row["pm"] = "-6"
        result = normalize_player_game_rows([row], provider="sportradar",
            field_map=mapping, player_registry=self.players, team_registry=self.teams,
            ingested_at_utc="2026-12-02T00:00:00Z", raw_payload_hash="a"*64)
        self.assertEqual(result["facts"][0]["stats"]["plus_minus"], -6.0)

if __name__ == "__main__":
    unittest.main()
