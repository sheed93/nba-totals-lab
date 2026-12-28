import unittest
from engine.jupiter_evidence import compare_evidence, source_quality_profile

def obs(provider,value,published="2026-12-28T10:00:00Z",ingested="2026-12-28T10:01:00Z"):
    return {"entity_type":"game","canonical_entity_id":"g1","fact_key":"home_points",
      "provider":provider,"value":value,"effective_at":"2026-12-28T09:00:00Z",
      "source_published_at":published,"ingested_at_utc":ingested}

class JupiterEvidenceTests(unittest.TestCase):
    def test_independent_sources_agree(self):
        r=compare_evidence([obs("sportradar",112),obs("espn",112)],as_of_utc="2026-12-28T11:00:00Z")
        self.assertEqual(r["agreement_count"],1)
        self.assertEqual(r["groups"][0]["status"],"AGREEMENT")
    def test_conflict_is_preserved_without_winner(self):
        r=compare_evidence([obs("sportradar",112),obs("sportsdataio",111)],as_of_utc="2026-12-28T11:00:00Z")
        self.assertEqual(r["conflict_count"],1)
        self.assertEqual(r["groups"][0]["resolution"],"NO_AUTOMATIC_WINNER")
        self.assertEqual(r["groups"][0]["distinct_value_count"],2)
    def test_future_published_or_ingested_observation_excluded(self):
        r=compare_evidence([obs("late",112,published="2026-12-28T12:00:00Z")],
            as_of_utc="2026-12-28T11:00:00Z")
        self.assertEqual(r["groups"],[])
        self.assertEqual(r["excluded_observation_count"],1)
    def test_single_source_not_called_consensus(self):
        r=compare_evidence([obs("sportradar",112)],as_of_utc="2026-12-28T11:00:00Z")
        self.assertEqual(r["single_source_count"],1)
    def test_source_volume_does_not_create_reliability_weight(self):
        r=source_quality_profile([obs("a",1),obs("a",2),obs("b",1)])
        self.assertIsNone(r["providers"][0]["reliability_weight"])
    def test_missing_temporal_provenance_excluded(self):
        x=obs("a",1); x.pop("source_published_at")
        r=compare_evidence([x],as_of_utc="2026-12-28T11:00:00Z")
        self.assertEqual(r["excluded_observation_count"],1)

if __name__=="__main__": unittest.main()
