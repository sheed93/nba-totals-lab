import unittest
from engine.jupiter_backfill import build_backfill_plan, apply_task_receipt, summarize_backfill
from engine.jupiter_activation import source_activation_audit, build_data_readiness_report

class Jupiter12BackfillTests(unittest.TestCase):
    def test_plan_is_deterministic_and_offline(self):
        kw = dict(provider="sportradar", seasons=["2025-26", "2024-25"], resources=["schedule", "player_game_boxscore"],
                  competitions=["NBA"], license_reference="contract-ref", adapter_version="sr-v1")
        a, b = build_backfill_plan(**kw), build_backfill_plan(**kw)
        self.assertEqual([x["task_id"] for x in a["tasks"]], [x["task_id"] for x in b["tasks"]])
        self.assertEqual(a["task_count"], 4)
        self.assertEqual(a["ready_count"], 4)
        self.assertEqual(a["network_requests_made"], 0)

    def test_plan_blocks_without_license_or_adapter(self):
        plan = build_backfill_plan(provider="sportradar", seasons=["2025-26"])
        self.assertEqual(plan["blocked_count"], 6)
        self.assertTrue(all(x["status"] == "BLOCKED" for x in plan["tasks"]))

    def test_rejects_bad_resource_and_dates(self):
        with self.assertRaises(ValueError): build_backfill_plan(provider="x", seasons=["2025"], resources=["fantasy"])
        with self.assertRaises(ValueError): build_backfill_plan(provider="x", seasons=["2025"], start_date="2026-02-30")

    def test_receipt_and_summary(self):
        task = build_backfill_plan(provider="x", seasons=["2025"], resources=["schedule"],
            license_reference="L", adapter_version="v1")["tasks"][0]
        done = apply_task_receipt(task, {"status":"FETCHED", "pages_completed":2, "records_received":20,
            "records_accepted":18, "records_quarantined":2, "cursor_out":None})
        self.assertEqual(done["status"], "FETCHED")
        self.assertEqual(summarize_backfill({"tasks":[done]})["records_accepted"], 18)

    def test_receipt_count_invariant(self):
        task = build_backfill_plan(provider="x", seasons=["2025"], resources=["schedule"],
            license_reference="L", adapter_version="v1")["tasks"][0]
        with self.assertRaises(ValueError):
            apply_task_receipt(task, {"status":"FETCHED", "pages_completed":1, "records_received":2,
                "records_accepted":2, "records_quarantined":1, "cursor_out":None})

class Jupiter12ActivationTests(unittest.TestCase):
    def test_candidate_sources_not_activated(self):
        registry = {"sources":[{"provider":"sportradar","status":"NOT_CONNECTED","role":"PILOT"}]}
        profiles = {"profiles":[{"provider":"sportradar","status":"AWAITING_VERIFIED_MAPPING"}]}
        audit = source_activation_audit(registry, profiles)
        self.assertEqual(audit["enabled_provider_count"], 0)
        self.assertIn("LICENSE_REFERENCE_MISSING", audit["providers"][0]["blockers"])

    def test_empty_archive_not_model_ready(self):
        report = build_data_readiness_report(archive_audit={"counts":{},"integrity":"OK"},
            source_coverage={"provider_resources":[]}, conflict_count=0)
        self.assertEqual(report["status"], "NO_HISTORICAL_DATA_LOADED")
        self.assertEqual(report["prediction_release_gate"], "CLOSED_UNTIL_CHRONOLOGICAL_BACKTEST_AND_CALIBRATION")

if __name__ == "__main__": unittest.main()
