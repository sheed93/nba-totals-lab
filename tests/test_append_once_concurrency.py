"""Cross-process regression tests for append-only JSONL uniqueness.

The test deliberately uses the POSIX ``fork`` start method, matching the
POSIX-only ``fcntl.flock`` implementation and Linux GitHub Actions runner.
"""
import multiprocessing
import tempfile
import time
import unittest
from pathlib import Path

import engine.calibration_engine as calibration_engine
from engine.calibration_engine import append_once, read_jsonl


def _append_worker(path: str, record_id: str, barrier, queue) -> None:
    # Force all workers to approach append_once together. The delayed reader
    # runs inside append_once's critical section, making an unlocked
    # read-then-append implementation deterministically expose duplicates.
    original_read_jsonl = calibration_engine.read_jsonl

    def delayed_read_jsonl(target):
        rows = original_read_jsonl(target)
        time.sleep(0.2)
        return rows

    calibration_engine.read_jsonl = delayed_read_jsonl
    barrier.wait(timeout=10)
    queue.put(append_once(Path(path), {"record_id": record_id, "value": 1}, ("record_id",)))


class AppendOnceConcurrencyTests(unittest.TestCase):
    def test_concurrent_processes_append_one_unique_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            context = multiprocessing.get_context("fork")
            queue = context.Queue()
            barrier = context.Barrier(8)
            processes = [
                context.Process(target=_append_worker, args=(str(path), "same-id", barrier, queue))
                for _ in range(8)
            ]
            for process in processes:
                process.start()
            for process in processes:
                process.join(15)
                self.assertEqual(process.exitcode, 0)
            results = [queue.get(timeout=2) for _ in processes]
            self.assertEqual(sum(bool(result) for result in results), 1)
            rows = read_jsonl(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["record_id"], "same-id")


if __name__ == "__main__":
    unittest.main()
