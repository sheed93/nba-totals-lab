import sys, unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from daily_email import build, jupiter_section

NOW = datetime(2026, 12, 30, 8, 0, tzinfo=timezone.utc)
FEED = {"generated_at": "2026-12-30T07:00:00+00:00", "games": [
    {"state": "pre", "date": "2026-12-31T00:00Z", "awayCode": "NOP", "homeCode": "DET", "marketLine": 219.5,
     "overProbability": 48.0, "model": {"available": True, "projected_total": 230.0, "over_probability_normal_pct": 70.0}}]}


class DailyEmailTest(unittest.TestCase):
    def test_unproven_gap_is_not_a_bet(self):
        subject, page = build(FEED, {}, {"trust": 0}, NOW)
        self.assertIn("aucun pari justifié", subject)
        self.assertIn("Under 52 %", page)
        self.assertIn("+10,5 pts", page)

    def test_proven_gap_is_flagged(self):
        subject, _ = build(FEED, {}, {"trust": 0.5}, NOW)
        self.assertIn("1 pari(s)", subject)

    def test_night_uses_us_dates(self):
        report = {"recent_ledger": [{"game_date": "2026-12-30T03:30Z", "away": "HOU", "home": "LAL", "projected_total": 226.0,
                                     "market_line": 225.5, "actual_total": 244, "result": "WIN"}]}
        self.assertIn("HOU @ LAL", build(FEED, report, {}, NOW)[1])

    def test_mail_survives_without_jupiter(self):
        self.assertEqual(jupiter_section("/nowhere", NOW), "")
        self.assertIn("<p>JUPITER</p>", build(FEED, {}, {}, NOW, "<p>JUPITER</p>")[1])


if __name__ == "__main__":
    unittest.main()
