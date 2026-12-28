import unittest
from engine.source_contracts import validate_ingestion_manifest, compare_provider_observations

H = "a" * 64
BASE = {"batch_id":"b1","provider":"sportradar","resource":"schedule",
        "request_fingerprint":H,"fetched_at_utc":"2026-12-28T10:00:00Z",
        "raw_payload_sha256":H,"record_count":10,"schema_version":"1",
        "adapter_version":"0.1","status":"FETCHED"}

class SourceContractTests(unittest.TestCase):
    def test_valid_manifest(self):
        self.assertEqual(validate_ingestion_manifest(BASE)["record_count"], 10)
    def test_rejects_naive_timestamp(self):
        row = dict(BASE, fetched_at_utc="2026-12-28T10:00:00")
        with self.assertRaisesRegex(ValueError, "timezone_required"):
            validate_ingestion_manifest(row)
    def test_rejects_bad_hash(self):
        with self.assertRaisesRegex(ValueError, "invalid_sha256"):
            validate_ingestion_manifest(dict(BASE, raw_payload_sha256="not-a-hash"))
    def test_failed_batch_cannot_claim_rows(self):
        with self.assertRaisesRegex(ValueError, "failed_batch"):
            validate_ingestion_manifest(dict(BASE, status="FAILED"))
    def test_empty_batch_is_valid_and_not_filled(self):
        self.assertEqual(validate_ingestion_manifest(dict(BASE, status="EMPTY", record_count=0))["record_count"], 0)
    def test_provider_agreement(self):
        rows = [{"entity_type":"player","canonical_entity_id":"p1","fact_key":"birthdate","value_hash":H,"provider":"a"},
                {"entity_type":"player","canonical_entity_id":"p1","fact_key":"birthdate","value_hash":H,"provider":"b"}]
        result = compare_provider_observations(rows)
        self.assertEqual(result["conflict_count"], 0)
        self.assertEqual(result["groups"][0]["status"], "AGREEMENT")
    def test_provider_conflict_never_selects_winner(self):
        rows = [{"entity_type":"player","canonical_entity_id":"p1","fact_key":"team","value_hash":H,"provider":"a"},
                {"entity_type":"player","canonical_entity_id":"p1","fact_key":"team","value_hash":"b"*64,"provider":"b"}]
        result = compare_provider_observations(rows)
        self.assertEqual(result["conflict_count"], 1)
        self.assertEqual(result["groups"][0]["resolution"], "NO_AUTOMATIC_WINNER")
    def test_missing_canonical_identity_rejected(self):
        with self.assertRaisesRegex(ValueError, "canonical_entity_id"):
            compare_provider_observations([{"entity_type":"player","fact_key":"x","value_hash":H,"provider":"a"}])

if __name__ == "__main__":
    unittest.main()
