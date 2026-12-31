import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from daily_email import build, record, settled

NOW = datetime(2026, 12, 31, 8, 0, tzinfo=timezone.utc)


def settlement(game, date, said, line, real, version="venus-1.2-form5"):
    return {"event_type": "settlement", "match_id": game, "game_date": date, "away": "HOU", "home": "LAL", "projected_total": said, "market_line": line,
            "actual_total": real, "model_version": version}


def prediction(game, date, line, captured):
    return {"event_type": "prediction", "match_id": game, "game_date": date, "captured_at": captured, "market_line": line}


def feed(*games):
    return {"generated_at": "2026-12-31T07:30:00+00:00", "games": list(games)}


NIGHT = "2026-12-31T03:00Z"  # evening of 30 December in the United States


class DailyEmailTest(unittest.TestCase):
    def test_every_finished_game_is_right_or_wrong(self):
        ledger = [settlement("1", NIGHT, 218.7, 219.5, 212), settlement("2", NIGHT, 224.9, 220.5, 211), settlement("3", "2026-12-30T01:00Z", 214.9, 217.5, 227, "venus-baseline")]
        subject, page = build(feed({"id": "1", "date": NIGHT, "state": "post", "completed": True, "awayScore": 97, "homeScore": 115, "awayCode": "HOU", "homeCode": "LAL"}), ledger, NOW)
        self.assertEqual(subject, "NEPTUNE 31.12 : nuit 1 sur 2, total 1 sur 3 (33 %)")
        self.assertIn("97–115, ligne 219,5, Neptune disait moins", page)
        self.assertEqual((page.count("✓&nbsp;Réussi"), page.count("✗&nbsp;Faux")), (1, 1))
        self.assertIn("−13,9", page)
        self.assertNotIn("évaluable", page)
        self.assertIn("Par formule", page)

    def test_a_line_lost_at_closing_is_found_again_but_never_after_the_start(self):
        ledger = [prediction("1", NIGHT, 223.5, "2026-12-31T02:00:00+00:00"), prediction("1", NIGHT, 199.5, "2026-12-31T04:00:00+00:00"), settlement("1", NIGHT, 218.5, None, 250)]
        game = settled(ledger, feed())[0]
        self.assertEqual((game["line"], game["won"]), (223.5, False))

    def test_no_line_and_ties_count_in_the_error_only(self):
        found = record(settled([settlement("1", NIGHT, 218.5, None, 220), settlement("2", NIGHT, 218.5, 220, 220)], feed()))
        self.assertEqual((found["games"], found["judged"], found["error"]), (2, 0, 1.5))

    def test_a_missing_score_is_announced(self):
        page = build(feed({"id": "9", "date": NIGHT, "state": "in", "awayCode": "NYK", "homeCode": "UTA"}), [], NOW)[1]
        self.assertIn("NYK @ UTA", page)
        self.assertIn("Score pas encore reçu", page)
        self.assertIn("Aucun match cette nuit", build(feed(), [], NOW)[1])

    def test_a_whole_season_stays_readable_in_a_mailbox(self):
        ledger = []
        for day in range(170):
            date = (datetime(2026, 7, 15, tzinfo=timezone.utc) + timedelta(days=day)).isoformat()
            ledger += [settlement(f"{day}-{i}", date, 220.0, 221.5, 215 + i) for i in range(12)]
        page = build(feed(), ledger, NOW)[1]
        self.assertLess(len(page.encode()), 60000)  # Gmail cuts a message at about 100 kB
        self.assertIn("Août", page)

    def test_tonight(self):
        games = [{"id": str(i), "state": "pre", "date": "2027-01-01T00:00Z", "awayCode": "NOP", "homeCode": "DET", "marketLine": line, "model": {"available": True, "projected_total": 220.0}}
                 for i, line in enumerate((219.5, 219.8, None))]
        page = build(feed(*games), [], NOW)[1]
        for text in ("<b>plus</b> (+0,5)", "neutre", "ligne à venir"):
            self.assertIn(text, page)


if __name__ == "__main__":
    unittest.main()
