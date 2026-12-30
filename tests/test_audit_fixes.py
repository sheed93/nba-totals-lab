import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import calibration_engine as calibration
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


class ProductionModelTests(unittest.TestCase):
    ROW = {"date": "2026-12-20T00:00Z", "possessions": 100.0, "ortg": 120.0, "drtg": 120.0}
    GAME = {"homeCode": "BOS", "awayCode": "NYK", "date": TIP}

    def team(self):
        split = {"pace": 100.0, "ortg": 110.0, "drtg": 110.0, "boxscore_games": 5}
        return {"boxscore_games_sampled": 10, "pace": 100.0, "ortg": 110.0, "drtg": 110.0,
                "home": split, "away": split, "recent_games": [self.ROW] * 5}

    def test_recent_form_shrinks_toward_league_average(self):
        team = self.team()
        self.assertEqual(qp.form_total(team, team, 220.0), round(220 + 0.75 * (240.63 - 220), 2))
        self.assertIsNone(qp.form_total({"recent_games": []}, team, 220.0))
        self.assertIsNone(qp.form_total(team, team, None))

    def test_production_records_previous_version_as_shadow(self):
        ratings = {"BOS": self.team(), "NYK": self.team()}
        old = qp.project_venue_split(self.GAME, ratings, [])
        new = qp.project(self.GAME, ratings, [], 220.0)
        self.assertEqual(new["model_version"], qp.MODEL_VERSION)
        self.assertEqual(new["projected_total"], qp.form_total(ratings["BOS"], ratings["NYK"], 220.0))
        self.assertEqual(new["challenger_total"], old["projected_total"])
        self.assertAlmostEqual(new["predictive_mean"] + new["p_ot"] * qp.OT_POINTS, new["projected_total"], places=1)

    def test_falls_back_to_previous_version_without_league_average(self):
        model = qp.project(self.GAME, {"BOS": self.team(), "NYK": self.team()}, [])
        self.assertEqual(model["model_version"], qp.PREVIOUS_VERSION)

    def test_rest_days_use_cached_games_outside_event_window(self):
        self.assertEqual(qp.rest_days("BOS", "2026-12-23T00:00Z", [], {"recent_games": [self.ROW]}), 3)


class LedgerHygieneTests(unittest.TestCase):
    def report(self, version):
        rows = [{"event_type": "settlement", "match_id": str(i), "model_version": version, "actual_total": 210,
                 "projected_total": 212.0, "market_line": 215.5, "probability_over": 0.42, "outcome_over": 0,
                 "clv_price": 0.01, "signed_error": -2.0} for i in range(20)]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "l").write_text("".join(json.dumps(r) + "\n" for r in rows))
            with patch.multiple(calibration, LEDGER=root / "l", SNAPSHOTS=root / "s", REPORT=root / "r"):
                return calibration.build_report()

    def test_only_current_version_can_validate(self):
        self.assertFalse(self.report(qp.PREVIOUS_VERSION)["readiness"]["ready"])
        self.assertEqual(self.report(qp.PREVIOUS_VERSION)["model_mae"], 2.0)
        self.assertTrue(self.report(qp.MODEL_VERSION)["readiness"]["ready"])

    def test_calibration_covers_under_probabilities(self):
        bins = {b["range"]: b["count"] for b in self.report(qp.MODEL_VERSION)["calibration_curve"]}
        self.assertEqual(bins["40-45%"], 20)
        self.assertEqual((min(int(k.split("-")[0]) for k in bins), len(bins)), (0, 8))

    def test_postgame_snapshots_are_dropped(self):
        rows = [{"game_date": TIP, "captured_at": "2026-12-29T23:59:00+00:00"},
                {"game_date": TIP, "captured_at": "2026-12-30T00:00:00+00:00"}, {"captured_at": "x"}]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "s"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            self.assertEqual(calibration.drop_postgame_snapshots(path), 1)
            self.assertEqual(calibration.read_jsonl(path), [rows[0], rows[2]])


class ClvWindowTests(unittest.TestCase):
    def quote(self, at, line, market, price, **extra):
        return {**snap(at, line, market), "over_price": price, **extra}

    def test_close_is_the_entry_market_last_pregame_price(self):
        rows = [self.quote("2026-12-29T12:00:00+00:00", 224.5, "m1", 0.48),
                self.quote("2026-12-29T23:00:00+00:00", 224.5, "m1", 0.52),
                self.quote("2026-12-29T23:30:00+00:00", 227.5, "m2", 0.50),
                self.quote("2026-12-30T00:30:00+00:00", 224.5, "m1", 0.99)]
        entry, close = qp.clv_window(rows, "g", TIP)
        self.assertEqual((entry["over_price"], close["over_price"]), (0.48, 0.52))

    def test_close_follows_entry_market_after_main_line_moves(self):
        rows = [self.quote("2026-12-29T12:00:00+00:00", 224.5, "m1", 0.48),
                self.quote("2026-12-29T23:30:00+00:00", 227.5, "m2", 0.50, other_prices={"m1": 0.57})]
        entry, close = qp.clv_window(rows, "g", TIP)
        self.assertEqual((close["market_line"], close["over_price"]), (224.5, 0.57))
        self.assertEqual(qp.calculate_clv_price(entry, close), 0.09)

    def test_price_clv_follows_model_side(self):
        entry = {"over_price": 0.48, "market_line": 224.5, "projected_total": 230.0}
        close = {"over_price": 0.55}
        self.assertEqual(qp.calculate_clv_price(entry, close), 0.07)
        self.assertEqual(qp.calculate_clv_price({**entry, "projected_total": 220.0}, close), -0.07)
        self.assertIsNone(qp.calculate_clv_price(entry, {"over_price": None}))

    def test_single_observation_gives_no_clv(self):
        rows = [self.quote("2026-12-29T12:00:00+00:00", 224.5, "m1", 0.48)]
        self.assertEqual(qp.clv_window(rows, "g", TIP), (None, None))


if __name__ == "__main__":
    unittest.main()
