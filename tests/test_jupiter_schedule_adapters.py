import unittest
from engine.jupiter_schedule_adapters import normalize_schedule_records, payload_sha256, validate_schedule_adapter_profile
from engine.team_identity import empty_registry, register_team

PROFILE={"provider":"fixture_provider","profile_version":"test-1","naive_datetime_timezone":"UTC",
 "fields":{"game_id":"id","season_id":"season","competition":"league","game_date_utc":"start.date",
 "home_team_id":"teams.home.id","away_team_id":"teams.away.id","status":"state",
 "source_record_id":"id","source_published_at":"published","source_updated_at":"updated"},
 "status_map":{"PRE":"SCHEDULED","LIVE":"IN_PROGRESS","DONE":"FINAL","DELAYED":"POSTPONED","VOID":"CANCELLED"}}

TEAM_REGISTRY=empty_registry()
HOME_ID=register_team(TEAM_REGISTRY,franchise_name="Home Fixture",provider="fixture_provider",external_id="provider-home")
AWAY_ID=register_team(TEAM_REGISTRY,franchise_name="Away Fixture",provider="fixture_provider",external_id="provider-away")

def record(state="DONE"):
 return {"id":"provider-game-1","season":"2026-27","league":"NBA",
 "start":{"date":"2026-12-20T00:30:00Z"},"teams":{"home":{"id":"provider-home"},"away":{"id":"provider-away"}},
 "state":state,"published":"2026-12-20T00:00:00Z","updated":"2026-12-20T00:05:00Z"}

class JupiterScheduleAdapterTests(unittest.TestCase):
 def test_explicit_paths_normalize_provider_record(self):
  row=normalize_schedule_records([record()],profile=PROFILE,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(row["accepted_count"],1)
  self.assertEqual(row["normalized"][0]["status"],"FINAL")
  self.assertEqual(row["normalized"][0]["source_provider"],"fixture_provider")
 def test_unmapped_status_is_quarantined_not_guessed(self):
  result=normalize_schedule_records([record("UNKNOWN")],profile=PROFILE,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["accepted_count"],0)
  self.assertEqual(result["quarantined"][0]["reason"],"UNMAPPED_PROVIDER_STATUS")
 def test_missing_identity_is_quarantined(self):
  row=record(); del row["teams"]["away"]["id"]
  result=normalize_schedule_records([row],profile=PROFILE,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["quarantined"][0]["reason"],"MISSING_MAPPED_FIELDS")
 def test_naive_datetime_requires_explicit_utc_profile(self):
  row=record(); row["start"]["date"]="2026-12-20T00:30:00"
  result=normalize_schedule_records([row],profile=PROFILE,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["accepted_count"],1)
  profile=dict(PROFILE,naive_datetime_timezone=None)
  result=normalize_schedule_records([row],profile=profile,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["quarantined"][0]["reason"],"INVALID_GAME_DATE")
 def test_generator_input_count_is_preserved(self):
  records=(record() for _ in range(2))
  result=normalize_schedule_records(records,profile=PROFILE,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["input_record_count"],2)
 def test_profile_requires_versioned_explicit_mappings(self):
  with self.assertRaisesRegex(ValueError,"profile_missing_field_paths"):
   validate_schedule_adapter_profile({"provider":"unverified","profile_version":"1","fields":{},"status_map":{}})
 def test_profile_rejects_noncanonical_status_target(self):
  profile=dict(PROFILE,status_map={"DONE":"COMPLETE"})
  with self.assertRaisesRegex(ValueError,"profile_has_invalid_status_targets"):
   validate_schedule_adapter_profile(profile)
 def test_candidate_profile_registry_is_not_enableable(self):
  import json
  from pathlib import Path
  registry=json.loads(Path("data/schedule_adapter_profiles.json").read_text())
  self.assertTrue(all(item["status"]!="ENABLED" for item in registry["profiles"]))
  self.assertTrue(all(item["fields"]=={} for item in registry["profiles"]))

 def test_normalized_schedule_uses_canonical_team_ids(self):
  result=normalize_schedule_records([record()],profile=PROFILE,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  normalized=result["normalized"][0]
  self.assertEqual(normalized["home_team_id"],HOME_ID)
  self.assertEqual(normalized["away_team_id"],AWAY_ID)
  self.assertEqual(normalized["source_home_team_id"],"provider-home")
 def test_unresolved_provider_team_id_is_quarantined(self):
  row=record(); row["teams"]["away"]["id"]="unknown-away"
  result=normalize_schedule_records([row],profile=PROFILE,team_identity_registry=TEAM_REGISTRY,
   ingested_at_utc="2026-12-20T00:06:00Z",raw_payload_hash="a"*64)
  self.assertEqual(result["quarantined"][0]["reason"],"UNRESOLVED_TEAM_CROSSWALK")
 def test_payload_hash_is_deterministic(self):
  self.assertEqual(payload_sha256({"b":2,"a":1}),payload_sha256({"a":1,"b":2}))

if __name__=="__main__": unittest.main()
