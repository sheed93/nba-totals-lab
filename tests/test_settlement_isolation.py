import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from quant_pipeline import capture_ledger


class SettlementIsolationTests(unittest.TestCase):
    def test_settlement_only_mode_does_not_append_market_or_prediction_events(self):
        games = [{
            "id": "test-game",
            "date": "2026-12-30T00:00:00Z",
            "state": "pre",
            "homeCode": "BOS",
            "awayCode": "NYK",
            "completed": False,
            "model": {"available": True, "projected_total": 220.0},
        }]
        now = datetime(2026, 12, 29, 18, 0, tzinfo=timezone.utc)
        with patch("quant_pipeline.append_once") as append_once, \\
             patch("quant_pipeline.read_jsonl", return_value=[]), \\
             patch("quant_pipeline.build_report", return_value={"status": "calibration"}):
            capture_ledger(games, now, record_observations=False)
        append_once.assert_not_called()


if __name__ == "__main__":
    unittest.main()
