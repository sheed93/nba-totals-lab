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

    def test_price_comes_from_a_bucket_closed_by_tipoff(self):
        point = lambda at, price, width=600: {"timestamp": at, "price": price, "resolution_seconds": width}
        self.assertEqual(pregame_price([point(0, .4), point(600, .5), point(1200, .9)], 1200), .5)
        self.assertEqual(pregame_price([point(600, .5), point(900, .9)], 1200), .5)

    def test_settlement_payout_is_never_a_price(self):
        self.assertIsNone(pregame_price([{"timestamp": 1100, "price": 1.0, "resolution_seconds": 0}], 1200))



if __name__ == "__main__":
    unittest.main()
