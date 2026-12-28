import unittest
from engine.jupiter_memory import validate_timeline_event,point_in_time_events,build_memory_snapshot

def fact():
    return {"player_id":"p1","game_id":"g1","game_date_utc":"2026-12-01T00:00:00Z",
      "team_id":"t1","minutes_seconds":1800,"source_provider":"test",
      "source_record_id":"r1","ingested_at_utc":"2026-12-02T00:00:00Z",
      "raw_payload_hash":"a"*64,"stats":{"points":20}}

def event(**kwargs):
    base={"event_id":"e1","event_type":"injury_report","player_id":"p1",
      "effective_at":"2026-12-10T00:00:00Z","published_at":"2026-12-10T01:00:00Z",
      "ingested_at":"2026-12-10T02:00:00Z","source_provider":"provider",
      "source_record_id":"report-1","status":"questionable"}
    base.update(kwargs); return base

class JupiterMemoryTests(unittest.TestCase):
    def test_event_validation_and_hash(self):
        e=validate_timeline_event(event())
        self.assertEqual(len(e["event_hash"]),64)
    def test_late_published_or_ingested_events_excluded(self):
        rows=[event(),event(event_id="e2",source_record_id="r2",published_at="2026-12-29T00:00:00Z"),
          event(event_id="e3",source_record_id="r3",ingested_at="2026-12-29T00:00:00Z")]
        out=point_in_time_events(rows,as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual([x["event_id"] for x in out["events"]],["e1"])
    def test_event_without_ingestion_timestamp_is_not_historically_visible(self):
        row=event()
        row.pop("ingested_at")
        out=point_in_time_events([row],as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(out["event_count"],0)
    def test_future_effective_event_excluded(self):
        out=point_in_time_events([event(effective_at="2026-12-30T00:00:00Z")],
          as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(out["event_count"],0)
    def test_event_version_conflict_never_auto_resolved(self):
        out=point_in_time_events([event(),event(status="out")],as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(out["conflicts"][0]["resolution"],"REQUIRES_SOURCE_RECONCILIATION")
    def test_snapshot_fingerprint_reproducible_and_cutoff_sensitive(self):
        facts=[fact()]
        one=build_memory_snapshot(facts,events=[event()],as_of_utc="2026-12-28T00:00:00Z",
          source_manifest_ids=["batch-1"])
        two=build_memory_snapshot(facts,events=[event()],as_of_utc="2026-12-28T00:00:00Z",
          source_manifest_ids=["batch-1"])
        later=build_memory_snapshot(facts,events=[event()],as_of_utc="2026-12-29T00:00:00Z",
          source_manifest_ids=["batch-1"])
        self.assertEqual(one["snapshot_fingerprint"],two["snapshot_fingerprint"])
        self.assertNotEqual(one["snapshot_fingerprint"],later["snapshot_fingerprint"])
    def test_invalid_validity_interval_rejected(self):
        with self.assertRaisesRegex(ValueError,"validity_interval"):
            validate_timeline_event(event(valid_to="2026-12-01T00:00:00Z"))

if __name__=="__main__": unittest.main()
