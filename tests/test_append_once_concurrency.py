"""Cross-process regression tests for atomic JSONL append_once."""
import inspect
import multiprocessing
import tempfile
import time
import unittest
from pathlib import Path

import engine.calibration_engine as calibration_engine


def _append_worker(path, record_id, barrier, queue, disable_lock=False):
    original_read = calibration_engine.read_jsonl
    if disable_lock:
        class NoOpLock:
            def __init__(self, *args, **kwargs):
                pass
            def fileno(self):
                return 0
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
        class NoOpFcntl:
            LOCK_EX = 1
            LOCK_UN = 2
            @staticmethod
            def flock(*args):
                return None
        calibration_engine.fcntl = NoOpFcntl
        def synchronized_read(target):
            # With the lock deliberately disabled, every process reaches this
            # barrier after observing the same empty ledger.
            rows = original_read(target)
            barrier.wait(timeout=10)
            return rows
    else:
        def synchronized_read(target):
            # Widen the race window. The OS lock must keep this read+append
            # critical section exclusive across processes.
            rows = original_read(target)
            time.sleep(0.25)
            return rows
    calibration_engine.read_jsonl = synchronized_read
    barrier.wait(timeout=10)
    result = calibration_engine.append_once(
        Path(path), {"record_id": record_id, "value": 1}, ("record_id",)
    )
    queue.put(result)


class AppendOnceConcurrencyTests(unittest.TestCase):
    def test_concurrent_processes_append_exactly_one_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            context = multiprocessing.get_context("fork")
            queue = context.Queue()
            barrier = context.Barrier(8)
            processes = [
                context.Process(
                    target=_append_worker,
                    args=(str(path), "same-id", barrier, queue, False),
                )
                for _ in range(8)
            ]
            for process in processes:
                process.start()
            for process in processes:
                process.join(20)
                self.assertEqual(process.exitcode, 0)
            results = [queue.get(timeout=3) for _ in processes]
            self.assertEqual(sum(bool(value) for value in results), 1)
            rows = calibration_engine.read_jsonl(path)
            self.assertEqual(len(rows), 1)

    def test_negative_control_without_lock_exposes_duplicate_race(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            context = multiprocessing.get_context("fork")
            queue = context.Queue()
            barrier = context.Barrier(8)
            processes = [
                context.Process(
                    target=_append_worker,
                    args=(str(path), "same-id", barrier, queue, True),
                )
                for _ in range(8)
            ]
            for process in processes:
                process.start()
            for process in processes:
                process.join(20)
                self.assertEqual(process.exitcode, 0)
            results = [queue.get(timeout=3) for _ in processes]
            rows = calibration_engine.read_jsonl(path)
            # The control demonstrates that the test harness actually exposes
            # the race when mutual exclusion is removed.
            self.assertGreater(sum(bool(value) for value in results), 1)
            self.assertGreater(len(rows), 1)

    def test_race_delay_is_test_only_not_in_production_append(self):
        production_source = inspect.getsource(calibration_engine.append_once)
        worker_source = inspect.getsource(_append_worker)
        self.assertNotIn("sleep(", production_source)
        self.assertIn("time.sleep(0.25)", worker_source)

    def test_lock_sidecar_is_created_and_ignored_by_git(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            calibration_engine.append_once(path, {"id": "x"}, ("id",))
            sidecar = path.with_name(path.name + ".lock")
            self.assertTrue(sidecar.exists())
            ignore_file = Path(__file__).resolve().parents[1] / ".gitignore"
            self.assertIn("*.jsonl.lock", ignore_file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
