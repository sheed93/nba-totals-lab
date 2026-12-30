import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import calibration_engine as calibration
import quant_pipeline as pipeline
import settlement_monitor as monitor


class ObservatoryGovernanceTests(unittest.TestCase):
    def test_readiness_requires_independent_market_and_probability_samples(self):
        settled = []
        for i in range(25):
            settled.append({
                "actual_total": 220, "projected_total": 219,
                "clv_price": 0.01 if i < 2 else None,
                "probability_over": 0.55 if i < 3 else None,
                "outcome_over": 1 if i < 3 else None
            })
        result = calibration.evaluate_model_readiness(settled)
        self.assertFalse(result["ready"])
        self.assertTrue(result["gating"]["min_forecast_matches"])
        self.assertFalse(result["gating"]["min_clv_observations"])
        self.assertFalse(result["gating"]["min_probability_observations"])
        self.assertEqual(result["sample_progress"], {
            "forecast_matches_pct": 100.0,
            "clv_observations_pct": 10.0,
            "probability_observations_pct": 15.0,
        })
        self.assertEqual(result["overall_sample_progress_pct"], 10.0)

    def test_readiness_forecast_gate_counts_only_evaluable_projections(self):
        settled = [
            {"actual_total": 220, "projected_total": None},
            {"actual_total": 220, "projected_total": 219},
        ] + [{"actual_total": 220, "projected_total": None} for _ in range(20)]
        result = calibration.evaluate_model_readiness(settled)
        self.assertEqual(result["settled_matches"], 22)
        self.assertEqual(result["forecast_matches"], 1)
        self.assertFalse(result["gating"]["min_forecast_matches"])
        self.assertEqual(result["progress_pct"], 5.0)

    def test_market_roi_excludes_forecast_only_and_unpriced_settlements(self):
        settled = [
            {"actual_total": 220, "projected_total": 221, "market_line": None,
             "entry_price_over": None, "outcome_over": 1},
            {"actual_total": 220, "projected_total": 221, "market_line": 219.5,
             "entry_price_over": None, "outcome_over": 1},
            {"actual_total": 220, "projected_total": 221, "market_line": 219.5,
             "entry_price_over": 0.5, "outcome_over": 1, "probability_over": 0.6},
            {"actual_total": 220, "projected_total": 218, "market_line": 219.5,
             "entry_price_over": 0.4, "outcome_over": 1, "probability_over": 0.55},
            {"actual_total": 220, "projected_total": 220, "market_line": 220,
             "entry_price_over": 0.5, "outcome_over": 1},
        ]
        result = calibration.market_performance(settled)
        self.assertEqual(result["eligible_market_bets"], 2)
        self.assertEqual(result["market_wins"], 1)
        self.assertEqual(result["market_losses"], 1)
        self.assertEqual(result["roi_denominator"], 2)
        self.assertEqual(result["market_win_rate"], 50.0)

    def test_monitor_settles_only_existing_pregame_forecast_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = (pipeline.LEDGER, pipeline.SNAPSHOTS,
                   calibration.LEDGER, calibration.SNAPSHOTS, calibration.REPORT)
            pipeline.LEDGER = calibration.LEDGER = root / "ledger.jsonl"
            pipeline.SNAPSHOTS = calibration.SNAPSHOTS = root / "snapshots.jsonl"
            calibration.REPORT = root / "report.json"

            tipoff = datetime(2026, 12, 28, 1, 0, tzinfo=timezone.utc)
            captured = datetime(2026, 12, 28, 0, 0, tzinfo=timezone.utc)
            row = {
                "event_type": "prediction", "match_id": "fixture-42",
                "captured_at": captured.isoformat(), "game_date": tipoff.isoformat(),
                "projected_total": 221.5, "market_line": None,
                "market_available": False, "probability_over": None,
                "model_version": "neptune-test"
            }
            pipeline.LEDGER.write_text(json.dumps(row) + "\n", encoding="utf-8")
            game = {
                "id": "fixture-42", "date": tipoff.isoformat(),
                "homeCode": "BOS", "awayCode": "NYK",
                "homeScore": 112, "awayScore": 108,
                "completed": True, "state": "post"
            }
            try:
                with patch.object(monitor, "scoreboard", return_value={"events": [{"id": "fixture-42"}]}), \
                     patch.object(monitor, "extract_events", return_value=[game]):
                    monitor.monitor(datetime(2026, 12, 28, 3, 0, tzinfo=timezone.utc))
                    monitor.monitor(datetime(2026, 12, 28, 3, 15, tzinfo=timezone.utc))
                rows = [json.loads(x) for x in pipeline.LEDGER.read_text().splitlines()]
                settlements = [x for x in rows if x.get("event_type") == "settlement"]
                self.assertEqual(len(settlements), 1)
                self.assertEqual(settlements[0]["actual_total"], 220)
                self.assertIsNone(settlements[0]["market_line"])
                report = json.loads(calibration.REPORT.read_text())
                self.assertEqual(report["observatory"]["settled_matches"], 1)
                self.assertEqual(report["observatory"]["predictions_without_market"], 1)
            finally:
                (pipeline.LEDGER, pipeline.SNAPSHOTS,
                 calibration.LEDGER, calibration.SNAPSHOTS, calibration.REPORT) = old


if __name__ == "__main__":
    unittest.main()
