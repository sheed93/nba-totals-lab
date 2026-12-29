"""Read-only integrity checks for NEPTUNE's committed JSONL ledgers.

These tests inspect raw files rather than calibration_engine.read_jsonl, which
skips malformed lines and could otherwise hide corruption.
"""
from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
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


def parse_utc_timestamp(value, context):
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise AssertionError(f"{context}: timestamp must include a UTC offset")
    if parsed.utcoffset().total_seconds() != 0:
        raise AssertionError(f"{context}: timestamp must be stored in UTC")
    return parsed


class TestNeptuneLedgerIntegrity(unittest.TestCase):
    def test_market_snapshots_are_strict_json_with_required_identity(self):
        rows = load_strict_jsonl(DATA / "market_snapshots.jsonl")
        self.assertGreater(len(rows), 0)
        for index, row in enumerate(rows, 1):
            self.assertIsInstance(row, dict, f"snapshot row {index} is not an object")
            self.assertTrue(row.get("match_id"), f"snapshot row {index} missing match_id")
            self.assertTrue(row.get("captured_at"), f"snapshot row {index} missing captured_at")
            parse_utc_timestamp(row["captured_at"], f"snapshot row {index}")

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
            parse_utc_timestamp(timestamp, f"ledger row {index}")
            keys.append((
                str(row.get("match_id")),
                str(row.get("capture_slot") or row.get("window") or ""),
                str(row.get("event_type") or "legacy"),
            ))
        self.assertEqual(len(keys), len(set(keys)), "duplicate prediction ledger event key")


if __name__ == "__main__":
    unittest.main()
