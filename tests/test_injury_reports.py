import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import injury_reports as reports
from calibration_engine import read_jsonl
from quant_pipeline import ALIASES


def payload(status="Out", teams=30):
    blocks = [{"displayName": names[0].title(), "injuries": []} for names in list(ALIASES.values())[:teams]]
    blocks[0]["injuries"] = [{"status": status, "date": "2026-12-28T23:11Z", "details": {"returnDate": "2027-01-11"},
                              "athlete": {"displayName": "A Player", "links": [{"href": "https://www.espn.com/nba/player/_/id/42/a-player"}]}}]
    return {"injuries": blocks}


class InjuryReportsTest(unittest.TestCase):
    def test_parses_player_and_team(self):
        self.assertEqual(reports.parse_reports(payload())["ATL"], [
            {"id": "42", "name": "A Player", "status": "Out", "reported_at": "2026-12-28T23:11Z", "return_date": "2027-01-11"}])

    def test_the_strength_of_a_doubt_is_kept(self):
        for status, comment, word in (("Day-To-Day", "Player (ankle) is questionable for Friday.", "questionable"), ("Day-To-Day", "Player (rest) was held out.", None), ("Out", "Player is doubtful.", None)):
            answer = payload(status)
            answer["injuries"][0]["injuries"][0]["shortComment"] = comment
            self.assertEqual(reports.parse_reports(answer)["ATL"][0].get("word"), word)

    def test_incomplete_answer_is_rejected(self):
        with self.assertRaises(RuntimeError):
            reports.parse_reports(payload(teams=3))

    def test_only_changes_are_recorded(self):
        now = datetime(2026, 12, 30, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as folder, patch.object(reports, "REPORTS", Path(folder) / "r.jsonl"):
            counts = []
            for status in ("Questionable", "Questionable", "Out"):
                with patch.object(reports, "get_json", return_value=payload(status)):
                    counts.append(reports.record_reports(now)["teams_changed"])
            self.assertEqual(counts, [30, 0, 1])
            self.assertEqual(read_jsonl(reports.REPORTS)[-1]["players"][0]["status"], "Out")


if __name__ == "__main__":
    unittest.main()
