import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import quant_pipeline as qp


def snap(at, line, market="m1", projected=230.0):
    return {"match_id": "g", "market_id": market, "market_line": line,
            "projected_total": projected, "captured_at": at}


TIP = "2026-12-30T00:00Z"


class RestDaysTests(unittest.TestCase):
    def test_late_utc_tipoff_keeps_us_game_day(self):
        # Dec 28 7pm ET, then Dec 29 7:30pm ET (already Dec 30 in UTC): back-to-back.
        played = [{"homeCode": "BOS", "awayCode": "NYK", "date": "2026-12-29T00:00Z"}]
        self.assertEqual(qp.rest_days("BOS", "2026-12-30T00:30Z", played), 1)


class OvertimeTests(unittest.TestCase):
    def test_pace_is_per_48_minutes(self):
        self.assertEqual(qp.regulation_factor(4), 1)
        self.assertEqual(qp.regulation_factor(5), 48 / 53)


class ShadowModelTests(unittest.TestCase):
    def test_shrinks_toward_league_average(self):
        team = {"recent_games": [{"possessions": 100.0, "ortg": 120.0, "drtg": 120.0}] * 5}
        self.assertEqual(qp.challenger_total(team, team, 220.0), round(220 + 0.75 * (240.63 - 220), 2))
        self.assertIsNone(qp.challenger_total({"recent_games": []}, team, 220.0))
        self.assertIsNone(qp.challenger_total(team, team, None))


class ClvWindowTests(unittest.TestCase):
    def test_entry_and_close_use_same_market(self):
        rows = [snap("2026-12-29T12:00:00+00:00", 224.5),
                snap("2026-12-29T23:00:00+00:00", 227.5),
                snap("2026-12-29T23:30:00+00:00", 240.5, market="other"),
                snap("2026-12-30T00:30:00+00:00", 250.5)]
        entry, close = qp.clv_window(rows, "g", "m1", TIP)
        self.assertEqual((entry["market_line"], close["market_line"]), (224.5, 227.5))

    def test_price_clv_follows_model_side(self):
        entry = {"over_price": 0.48, "market_line": 224.5, "projected_total": 230.0}
        close = {"over_price": 0.55}
        self.assertEqual(qp.calculate_clv_price(entry, close), 0.07)
        self.assertEqual(qp.calculate_clv_price({**entry, "projected_total": 220.0}, close), -0.07)
        self.assertIsNone(qp.calculate_clv_price(entry, {"over_price": None}))

    def test_single_observation_gives_no_clv(self):
        rows = [snap("2026-12-29T12:00:00+00:00", 224.5)]
        self.assertEqual(qp.clv_window(rows, "g", "m1", TIP), (None, None))


if __name__ == "__main__":
    unittest.main()
