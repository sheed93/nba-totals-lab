"""Read-only integrity checks for NEPTUNE's committed JSONL ledgers.

These tests deliberately inspect the raw files instead of calibration_engine.read_jsonl,
which skips malformed lines and could otherwise hide corruption.
"""
from __future__ import annotations

import json
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def load_strict_jsonl(path: Path):
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                rows.append(json.loads(raw))
            except json.JSONDecodeError as exc:
                raise AssertionError(
                    f"{path.name}:{line_number}: invalid JSON: {exc}"
                ) from exc
    return rows


class TestNeptuneLedgerIntegrity(unittest.TestCase):
    def test_market_snapshots_are_strict_json_with_required_identity(self):
        rows = load_strict_jsonl(DATA / "market_snapshots.jsonl")
        self.assertGreater(len(rows), 0)
        for index, row in enumerate(rows, 1):
            self.assertIsInstance(row, dict, f"snapshot row {index} is not an object")
            self.assertTrue(row.get("match_id"), f"snapshot row {index} missing match_id")
            self.assertTrue(row.get("captured_at"), f"snapshot row {index} missing captured_at")
            datetime.fromisoformat(str(row["captured_at"]).replace("Z", "+00:00"))

    def test_market_snapshot_capture_keys_are_unique(self):
        rows = load_strict_jsonl(DATA / "market_snapshots.jsonl")
        keys = []
        for row in rows:
            # Seven legacy records predate capture_slot; preserve their compatibility
            # while still checking uniqueness using their original capture timestamp.
            slot = row.get("capture_slot") or row.get("captured_at")
            keys.append((str(row.get("match_id")), str(slot)))
        self.assertEqual(len(keys), len(set(keys)), "duplicate market snapshot identity")

    def test_prediction_ledger_is_strict_json_with_unique_event_keys(self):
        rows = load_strict_jsonl(DATA / "predictions_ledger.jsonl")
        self.assertGreater(len(rows), 0)
        keys = []
        for index, row in enumerate(rows, 1):
            self.assertIsInstance(row, dict, f"ledger row {index} is not an object")
            self.assertTrue(row.get("match_id"), f"ledger row {index} missing match_id")
            timestamp = row.get("captured_at") or row.get("settled_at")
            self.assertTrue(timestamp, f"ledger row {index} missing event timestamp")
            datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
            keys.append((
                str(row.get("match_id")),
                str(row.get("capture_slot") or row.get("window") or ""),
                str(row.get("event_type") or "legacy"),
            ))
        self.assertEqual(len(keys), len(set(keys)), "duplicate prediction ledger event key")


if __name__ == "__main__":
    unittest.main()
