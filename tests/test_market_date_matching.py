"""Regression tests for exact NBA fixture-date matching against Polymarket."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from quant_pipeline import flag_unmatched, market_for  # noqa: E402

class MarketDateMatchingTests(unittest.TestCase):
    def setUp(self):
        self.game_date = "2026-12-30T01:00:00Z"  # 20:00 ET on Dec 29
        self.market = {
            "id": "poly-total-chi-atl-2026-12-29",
            "question": "Chicago Bulls vs Atlanta Hawks: Total Points 225.5",
            "slug": "chi-atl-2026-12-29",
            "description": "Full game total points",
            "sports": {"sportsMarketType": "total"},
            "active": True,
            "closed": False,
            "volume24hr": "1250.0",
            "outcomes": '["Over","Under"]',
            "outcomePrices": '["0.53","0.47"]',
        }

    def test_legal_boilerplate_does_not_hide_a_full_game_total(self):
        # Wording and slug as published by Polymarket on 2026-12-31.
        real = dict(self.market, question="Spurs vs. Hornets: O/U 209.5", sportsMarketType="totals", sports={},
                    slug="nba-sas-cha-2026-12-31-total-209pt5",
                    description="differences in a team's or player's name will not affect resolution")
        day = "2026-12-31T18:00Z"
        self.assertEqual(market_for([real], "CHA", "SAS", day)["line"], 209.5)
        for change in ({"question": "Spurs vs. Hornets: 1H O/U 109.5"}, {"question": "Spurs player points O/U 109.5"},
                       {"slug": "nba-sas-cha-2026-12-31-first-half-total-109pt5"},
                       {"description": "Total points scored in the first half"}):
            self.assertIsNone(market_for([dict(real, **change)], "CHA", "SAS", day), change)

    def test_losing_every_listed_line_is_reported(self):
        game = {"state": "pre", "date": self.game_date, "homeCode": "CHI", "awayCode": "ATL"}
        for matched, expected in ((False, "unmatched"), (True, "connected")):
            status = {"status": "connected"}
            flag_unmatched(status, [self.market], [dict(game, marketMatched=matched)])
            self.assertEqual(status["status"], expected)
        status = {"status": "connected"}
        flag_unmatched(status, [], [dict(game, marketMatched=False)])
        self.assertEqual(status["status"], "connected")

    def test_exact_eastern_calendar_date_is_accepted(self):
        result = market_for([self.market], "CHI", "ATL", self.game_date)
        self.assertIsNotNone(result)
        self.assertEqual(result["market_id"], "poly-total-chi-atl-2026-12-29")

    def test_adjacent_calendar_date_is_rejected(self):
        wrong_day = {**self.market, "id": "wrong-day", "slug": "chi-atl-2026-12-30"}
        self.assertIsNone(market_for([wrong_day], "CHI", "ATL", self.game_date))

    def test_ambiguous_same_fixture_date_fails_closed(self):
        second = {**self.market, "id": "second-market"}
        self.assertIsNone(market_for([self.market, second], "CHI", "ATL", self.game_date))

    def test_before_the_first_trades_the_most_balanced_line_is_the_main_one(self):
        def line(value, price, volume=0):
            return {**self.market, "id": f"m{value}", "question": f"Chicago Bulls vs Atlanta Hawks: Total Points {value}", "volume24hr": volume,
                    "outcomePrices": f'["{price}","{round(1 - price, 2)}"]'}
        found = market_for([line(219.5, 0.71), line(225.5, 0.51), line(231.5, 0.3)], "CHI", "ATL", self.game_date)
        self.assertEqual((found["line"], found["selection_method"]), (225.5, "closest_to_even_before_first_trades"))
        self.assertEqual(market_for([line(219.5, 0.71, 50), line(225.5, 0.51)], "CHI", "ATL", self.game_date)["line"], 219.5)  # trades decide
        self.assertIsNone(market_for([line(209.5, 0.92), line(211.5, 0.89)], "CHI", "ATL", self.game_date))  # no balanced line yet

    def test_a_few_early_trades_do_not_make_a_far_off_line_the_main_one(self):
        # Heat at Pelicans, 2027-01-02: 208.5 was traded most while its "over" was worth 89.5 %.
        def line(value, price, volume):
            return {**self.market, "id": f"m{value}", "question": f"Chicago Bulls vs Atlanta Hawks: Total Points {value}", "volume24hr": volume,
                    "outcomePrices": f'["{price}","{round(1 - price, 3)}"]'}
        lines = [line(208.5, 0.895, 357), line(230.5, 0.49, 229), line(228.5, 0.54, 40), line(247.5, 0.115, 300)]
        found = market_for(lines, "CHI", "ATL", self.game_date)
        self.assertEqual((found["line"], found["candidate_count"]), (230.5, 4))
        self.assertEqual(found["other_prices"]["m208.5"], 0.895)  # still kept to follow price moves
        self.assertIsNone(market_for([lines[0], lines[3]], "CHI", "ATL", self.game_date))  # no credible line yet
        self.assertEqual(market_for(lines, "CHI", "ATL", self.game_date, live=True)["line"], 208.5)  # prices drift once it is live

    def test_invalid_or_missing_fixture_date_fails_closed_when_supplied(self):
        self.assertIsNone(market_for([self.market], "CHI", "ATL", "not-a-date"))

if __name__ == "__main__":
    unittest.main()
