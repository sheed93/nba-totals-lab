import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import watchdog

NOW = datetime(2026, 12, 30, 20, tzinfo=timezone.utc)


def run(hours, conclusion="success", status="completed"):
    return {"created_at": (NOW - timedelta(hours=hours)).isoformat(), "status": status, "conclusion": conclusion}


class WatchdogTest(unittest.TestCase):
    def action(self, runs):
        return watchdog.decide(runs, 2, NOW)[0]

    def test_decisions(self):
        self.assertEqual(self.action([run(1)]), "ok")
        self.assertEqual(self.action([run(5)]), "run")
        self.assertEqual(self.action([]), "run")
        self.assertEqual(self.action([run(0.1, None, "in_progress"), run(5)]), "wait")
        self.assertEqual(self.action([run(0.5, "failure"), run(3)]), "retry")

    def test_repeated_failure_is_never_restarted(self):
        self.assertEqual(self.action([run(9, "failure"), run(10, "cancelled"), run(11, "failure")]), "escalate")

    def test_only_stale_pipelines_are_dispatched_and_nothing_else_is_written(self):
        calls = []

        def fake(path, payload=None):
            if payload is not None:
                calls.append((path, payload))
                return {}
            return {"workflow_runs": [run(3)]}

        with patch.dict("os.environ", {"GITHUB_STEP_SUMMARY": ""}):
            self.assertEqual(watchdog.main(fake, NOW), 0)
        self.assertEqual([path.split("/")[2] for path, _ in calls],
                         ["intraday_markets.yml", "settlement_monitor.yml", "luna-context.yml", "jupiter_data.yml"])
        self.assertTrue(all(path.endswith("/dispatches") and payload == {"ref": "main"} for path, payload in calls))


if __name__ == "__main__":
    unittest.main()
