import unittest
from engine.jupiter_schedule_adapters import normalize_schedule_records, payload_sha256

PROFILE={"provider":"fixture_provider","profile_version":"test-1","naive_datetime_timezone":"UTC",
 "fields":{"game_id":"id","season_id":"season","competition":"league","game_date_utc":"start.date",
 "home_team_id":"teams.home.id","away_team_id":"teams.away.id","status":"state",
 "source_record_id":"id","source_published_at":"published","source_updated_at":"updated"},
 "status_map":{"PRE":"SCHEDULED","LIVE":"IN_PROGRESS","DONE":"FINAL","DELAYED":"POSTPONED","VOID":"CANCELLED"}}

def record(state="DONE"):
 return {"id":"provider-game-1","season":"2026-27","league":"NBA",
 "start":{"date":"2026-12-20T00:30:00Z"},"teams":{"home":{"id":"provider-home"},"away":{"id":"provider-away"}},
 "state":state,"published":"2026-12-20T00:00:00Z","updated":"2026-12-20T00:05:00Z"}

class JupiterScheduleAdapterTests(unittest.TestCase):
 def test_explicit_paths_normalize_provider_record(self):
  row=normalize_schedule_records([record()],profile=PROFILE,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(row["accepted_count"],1)
  self.assertEqual(row["normalized"][0]["status"],"FINAL")
  self.assertEqual(row["normalized"][0]["source_provider"],"fixture_provider")
 def test_unmapped_status_is_quarantined_not_guessed(self):
  result=normalize_schedule_records([record("UNKNOWN")],profile=PROFILE,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["accepted_count"],0)
  self.assertEqual(result["quarantined"][0]["reason"],"UNMAPPED_PROVIDER_STATUS")
 def test_missing_identity_is_quarantined(self):
  row=record(); del row["teams"]["away"]["id"]
  result=normalize_schedule_records([row],profile=PROFILE,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["quarantined"][0]["reason"],"MISSING_MAPPED_FIELDS")
 def test_naive_datetime_requires_explicit_utc_profile(self):
  row=record(); row["start"]["date"]="2026-12-20T00:30:00"
  result=normalize_schedule_records([row],profile=PROFILE,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["accepted_count"],1)
  profile=dict(PROFILE,naive_datetime_timezone=None)
  result=normalize_schedule_records([row],profile=profile,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["quarantined"][0]["reason"],"INVALID_GAME_DATE")
 def test_generator_input_count_is_preserved(self):
  records=(record() for _ in range(2))
  result=normalize_schedule_records(records,profile=PROFILE,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["input_record_count"],2)
 def test_payload_hash_is_deterministic(self):
  self.assertEqual(payload_sha256({"b":2,"a":1}),payload_sha256({"a":1,"b":2}))

if __name__=="__main__": unittest.main()
