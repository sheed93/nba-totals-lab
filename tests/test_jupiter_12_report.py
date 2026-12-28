import os
import tempfile
import unittest
from engine.jupiter_archive import JupiterArchive
from engine.jupiter_12_report import build_operational_report

class Jupiter12OperationalReportTests(unittest.TestCase):
    def test_empty_archive_reports_no_data_and_closed_forecast(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = JupiterArchive(os.path.join(directory, "jupiter.sqlite"))
            report = build_operational_report(archive, as_of_utc="2026-12-28T12:00:00Z")
            self.assertEqual(report["readiness"]["status"], "NO_HISTORICAL_DATA_LOADED")
            self.assertEqual(report["observed_entities"]["player_game_facts"], 0)
            self.assertEqual(report["calculation_status"], "DESCRIPTIVE_ONLY_NO_FORECAST_RELEASE")
            self.assertEqual(report["archive_integrity"]["integrity"], "OK")

if __name__ == "__main__":
    unittest.main()
