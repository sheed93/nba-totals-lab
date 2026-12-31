"""Regression tests for exact NBA fixture-date matching against Polymarket."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from quant_pipeline import market_for  # noqa: E402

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

    def test_invalid_or_missing_fixture_date_fails_closed_when_supplied(self):
        self.assertIsNone(market_for([self.market], "CHI", "ATL", "not-a-date"))

if __name__ == "__main__":
    unittest.main()
