"""Cross-process regression tests for append-only JSONL uniqueness."""
import multiprocessing
import tempfile
import unittest
from pathlib import Path

from engine.calibration_engine import append_once, read_jsonl


def _append_worker(path: str, record_id: str, queue) -> None:
    queue.put(append_once(Path(path), {"record_id": record_id, "value": 1}, ("record_id",)))


class AppendOnceConcurrencyTests(unittest.TestCase):
    def test_concurrent_processes_append_one_unique_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            context = multiprocessing.get_context("fork")
            queue = context.Queue()
            processes = [
                context.Process(target=_append_worker, args=(str(path), "same-id", queue))
                for _ in range(8)
            ]
            for process in processes:
                process.start()
            for process in processes:
                process.join(10)
                self.assertEqual(process.exitcode, 0)
            results = [queue.get(timeout=2) for _ in processes]
            self.assertEqual(sum(bool(result) for result in results), 1)
            rows = read_jsonl(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["record_id"], "same-id")


if __name__ == "__main__":
    unittest.main()
