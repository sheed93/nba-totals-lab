import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from model_trust import main_lines, summarize


def row(gap, result):
    return (gap, result, 220 + gap, 220, 220 + result)


class ModelTrustTest(unittest.TestCase):
    def test_main_line_is_the_closest_to_even(self):
        base = {"away": "NY", "home": "UTAH", "date": "2026-12-30"}
        lines = main_lines([dict(base, line=200.5, over_price=.62), dict(base, line=226.5, over_price=.48)])
        self.assertEqual(lines[("NYK", "UTA", "2026-12-30")]["line"], 226.5)

    def test_game_with_after_tip_off_prices_is_dropped(self):
        base = {"away": "BOS", "home": "CHI", "date": "2026-12-27"}
        self.assertEqual(main_lines([dict(base, line=214.5, over_price=1.0), dict(base, line=226.5, over_price=.5)]), {})

    def test_uninformative_gaps_earn_no_trust(self):
        rows = [row(g, r) for g in (-5, 5) for r in (-10, 10)] * 60
        self.assertEqual(summarize(rows, 300)["trust"], 0.0)

    def test_informative_gaps_earn_trust_only_with_enough_games(self):
        rows = [row(5, 5), row(-5, -5)] * 120
        self.assertEqual(summarize(rows, 300)["trust"], 1.0)
        self.assertEqual(summarize(rows[:50], 300)["trust"], 0.0)


if __name__ == "__main__":
    unittest.main()
