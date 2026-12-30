import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from market_history import parse_market, pregame_price


class MarketHistoryTest(unittest.TestCase):
    def test_full_game_total(self):
        row = parse_market({"slug": "nba-nop-det-2026-12-30-total-219pt5", "outcomes": '["Over","Under"]',
                            "clobTokenIds": '["1","2"]', "volume": "10"})
        self.assertEqual((row["away"], row["home"], row["line"], row["token"]), ("NOP", "DET", 219.5, "1"))

    def test_other_markets_and_seasons_rejected(self):
        for slug in ("nba-nop-det-2026-12-30-1h-total-110pt5", "nba-nop-det-2026-01-30-total-219pt5"):
            self.assertIsNone(parse_market({"slug": slug, "outcomes": ["Over", "Under"], "clobTokenIds": ["1", "2"]}))

    def test_price_is_pregame_only(self):
        self.assertEqual(pregame_price([{"timestamp": 5, "price": .4}, {"timestamp": 9, "price": "0.5"}, {"timestamp": 11, "price": .99}], 10), .5)


if __name__ == "__main__":
    unittest.main()
