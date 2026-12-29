import sys, math, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engine"))
from model_factory import mixture_cdf, mixture_quantile, probabilities, project_total, overtime_probability
from quant_pipeline import canonical_code, market_for, shrink_split, calculate_clv_points
from market_engine import binary_kelly
import calibration_engine as calibration

class TeamReferenceTests(unittest.TestCase):
    def test_espn_abbreviations_normalize_to_nba_franchises(self):
        expected={"GS":"GSW","NO":"NOP","NY":"NYK","UTAH":"UTA","SA":"SAS","WSH":"WAS"}
        for raw,canonical in expected.items():
            with self.subTest(raw=raw):
                self.assertEqual(canonical_code(raw),canonical)

    def test_spurs_and_wizards_market_matching_uses_canonical_codes(self):
        markets=[
            {"id":"spurs-total","question":"San Antonio Spurs vs. Dallas Mavericks: O/U 224.5",
             "slug":"nba-sas-dal-total-224pt5","volume24hr":100,
             "outcomes":["Over","Under"],"outcomePrices":["0.51","0.49"]},
            {"id":"wizards-total","question":"Washington Wizards vs. Miami Heat: O/U 218.5",
             "slug":"nba-was-mia-total-218pt5","volume24hr":100,
             "outcomes":["Over","Under"],"outcomePrices":["0.51","0.49"]}
        ]
        self.assertEqual(market_for(markets,"SAS","DAL")["line"],224.5)
        self.assertEqual(market_for(markets,"WAS","MIA")["line"],218.5)

    def test_strict_market_match_requires_exact_eastern_game_date(self):
        market = {
            "id": "fixture-total", "question": "San Antonio Spurs vs. Dallas Mavericks: O/U 224.5",
            "slug": "nba-sas-dal-2026-12-28-total-224pt5", "volume24hr": 100,
            "active": True, "closed": False,
            "outcomes": ["Over", "Under"], "outcomePrices": ["0.51", "0.49"]
        }
        # 01:00 UTC on Dec 29 is still Dec 28 in US/Eastern.
        self.assertEqual(
            market_for([market], "SAS", "DAL", "2026-12-29T01:00:00Z")["market_id"],
            "fixture-total"
        )
        self.assertIsNone(market_for([market], "SAS", "DAL", "2026-12-30T01:00:00Z"))

    def test_strict_match_accepts_canonical_team_codes_in_polymarket_slug(self):
        market = {
            "id": "code-slug-total", "question": "NBA Game Total O/U 224.5",
            "slug": "nba-sas-dal-2026-12-28-total-224pt5", "volume24hr": 100,
            "active": True, "closed": False,
            "outcomes": ["Over", "Under"], "outcomePrices": ["0.51", "0.49"]
        }
        result = market_for([market], "SAS", "DAL", "2026-12-29T01:00:00Z")
        self.assertEqual(result["market_id"], "code-slug-total")

    def test_multiple_total_lines_select_unique_highest_volume_main_line(self):
        base = {
            "question": "San Antonio Spurs vs. Dallas Mavericks: O/U 224.5",
            "slug": "nba-sas-dal-2026-12-28-total-224pt5", "active": True, "closed": False,
            "outcomes": ["Over", "Under"], "outcomePrices": ["0.51", "0.49"]
        }
        markets = [{**base, "id": "low-volume", "volume24hr": 10},
                   {**base, "id": "high-volume", "volume24hr": 1000}]
        result = market_for(markets, "SAS", "DAL", "2026-12-29T01:00:00Z")
        self.assertEqual(result["market_id"], "high-volume")
        self.assertEqual(result["candidate_count"], 2)
        self.assertEqual(result["selection_method"], "unique_highest_24h_volume_full_game_total")

    def test_equal_volume_total_lines_fail_closed(self):
        base = {
            "question": "San Antonio Spurs vs. Dallas Mavericks: O/U 224.5",
            "slug": "nba-sas-dal-2026-12-28-total-224pt5", "active": True, "closed": False,
            "outcomes": ["Over", "Under"], "outcomePrices": ["0.51", "0.49"]
        }
        markets = [{**base, "id": "line-a", "volume24hr": 100},
                   {**base, "id": "line-b", "volume24hr": 100}]
        self.assertIsNone(market_for(markets, "SAS", "DAL", "2026-12-29T01:00:00Z"))

    def test_market_identity_can_be_verified_without_fabricating_missing_price(self):
        market = {
            "id": "fixture-total", "question": "San Antonio Spurs vs. Dallas Mavericks: O/U 224.5",
            "slug": "nba-sas-dal-2026-12-28-total-224pt5", "volume24hr": 100,
            "active": True, "closed": False,
            "outcomes": ["Over", "Under"], "outcomePrices": []
        }
        result = market_for([market], "SAS", "DAL", "2026-12-29T01:00:00Z")
        self.assertIsNotNone(result)
        self.assertIsNone(result["over_probability"])
        self.assertIsNone(result["price_source_timestamp_utc"])
        self.assertIsNone(result["market_updated_at"])

class CLVSignTests(unittest.TestCase):
    def test_over_gets_positive_clv_when_closing_line_rises(self):
        self.assertEqual(calculate_clv_points(220.5,222.5,225.0),2.0)
    def test_under_gets_positive_clv_when_closing_line_falls(self):
        self.assertEqual(calculate_clv_points(220.5,218.5,215.0),2.0)
    def test_worse_closing_line_is_negative_clv(self):
        self.assertEqual(calculate_clv_points(220.5,219.5,225.0),-1.0)

class VenueShrinkageTests(unittest.TestCase):
    def test_small_venue_split_is_shrunk_toward_overall(self):
        self.assertAlmostEqual(shrink_split(110.0,100.0,2),102.8571428571)
    def test_five_venue_games_receive_half_weight_with_five_game_prior(self):
        self.assertAlmostEqual(shrink_split(110.0,100.0,5),105.0)
    def test_missing_split_falls_back_to_overall(self):
        self.assertEqual(shrink_split(None,101.0,0),101.0)

class OvertimeMixtureTests(unittest.TestCase):
    def test_cdf_is_monotone_and_bounded(self):
        vals=[mixture_cdf(x,225,18.5,.07) for x in range(150,301)]
        self.assertTrue(all(0 <= v <= 1 for v in vals))
        self.assertTrue(all(a <= b for a,b in zip(vals,vals[1:])))
    def test_mixture_probabilities_sum_to_one(self):
        p=project_total(home_ortg=116,away_ortg=114,home_drtg=113,away_drtg=112,home_pace=99,away_pace=100)
        out=probabilities(p,225.5)
        self.assertAlmostEqual(out["over_prob"]+out["under_prob"],1.0,places=7)
        self.assertIn("OT_MIXTURE",out["probability_status"])
    def test_mixture_quantile_inverts_cdf(self):
        q=mixture_quantile(.9,225,18.5,.07)
        self.assertAlmostEqual(mixture_cdf(q,225,18.5,.07),.9,places=8)
    def test_close_game_has_higher_ot_prior(self):
        self.assertGreater(overtime_probability(1),overtime_probability(25))

class BinaryKellyTests(unittest.TestCase):
    def test_exact_binary_formula_and_cap(self):
        k=binary_kelly(.60,.55,1000)
        self.assertTrue(k["eligible"])
        self.assertAlmostEqual(k["full_kelly_fraction"],(.60-.55)/(1-.55))
        self.assertLessEqual(k["stake_pct"],.05)
        self.assertAlmostEqual(k["stake_amount"],1000*k["stake_pct"],places=2)
    def test_edge_threshold_blocks_stake(self):
        k=binary_kelly(.56,.55,1000)
        self.assertFalse(k["eligible"])
        self.assertEqual(k["stake_pct"],0)
    def test_invalid_inputs_safe(self):
        self.assertEqual(binary_kelly(float("nan"),.5,100)["stake_pct"],0)



class EndToEndLifecycleTests(unittest.TestCase):
    def test_opening_closing_settlement_calibration_backtest_isolated(self):
        import tempfile, json
        from datetime import datetime, timezone
        from backtest_lab import evaluate
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            old_ledger,old_report=calibration.LEDGER,calibration.REPORT
            calibration.LEDGER=tmp/"predictions_ledger.jsonl"
            calibration.REPORT=tmp/"backtest_report.json"
            try:
                base={"match_id":"fixture-1","capture_date":"2099-01-01","projected_total":220.0,
                      "market_line":221.5,"probability_over":0.54,"edge_points":-1.5,
                      "prediction_timestamp_utc":"2099-01-01T10:00:00Z"}
                self.assertTrue(calibration.append_once(calibration.LEDGER,{**base,"event_type":"prediction","window":"opening"},["match_id","window","capture_date","event_type"]))
                self.assertTrue(calibration.append_once(calibration.LEDGER,{**base,"event_type":"prediction","window":"closing","prediction_timestamp_utc":"2099-01-01T20:00:00Z"},["match_id","window","capture_date","event_type"]))
                self.assertFalse(calibration.append_once(calibration.LEDGER,{**base,"event_type":"prediction","window":"opening"},["match_id","window","capture_date","event_type"]))
                settled={**base,"event_type":"settlement","window":"settlement","actual_total":218,
                         "outcome_over":0,"result":"LOSS","clv_points":0.5,"signed_error":-2,
                         "absolute_error":2,"prediction_timestamp_utc":"2099-01-02T05:00:00Z"}
                calibration.append_once(calibration.LEDGER,settled,["match_id","event_type","window"])
                report=calibration.build_report()
                self.assertEqual(report["settled_matches"],1)
                self.assertEqual(report["readiness"]["status"],"calibration")
                bt=evaluate([{**base,"actual_total":218,"outcome_over":0}])
                self.assertEqual(bt["sample_size"],1)
                self.assertTrue(calibration.REPORT.exists())
            finally:
                calibration.LEDGER,calibration.REPORT=old_ledger,old_report


class RollingWindowModelLabTests(unittest.TestCase):
    def test_rolling_mean_uses_requested_recent_window(self):
        from model_comparison import rolling_mean
        self.assertEqual(rolling_mean([{"ortg":120.0},{"ortg":100.0},{"ortg":80.0}],"ortg",2),110.0)
    def test_rolling_mean_minimum_sample(self):
        from model_comparison import rolling_mean
        self.assertIsNone(rolling_mean([{"ortg":120.0},{"ortg":None}],"ortg",2,minimum=2))
    def test_adjustment_variants(self):
        from model_comparison import adjusted_efficiency
        self.assertAlmostEqual(adjusted_efficiency(115,110,112,"multiplicative"),112.9464285714)
        self.assertEqual(adjusted_efficiency(115,110,112,"additive"),113)
        self.assertEqual(adjusted_efficiency(115,110,112,"blend"),112.5)
    def test_forecast_metrics(self):
        from model_comparison import forecast_metrics
        out=forecast_metrics([{"projected_total":220,"actual_total":218},{"projected_total":224,"actual_total":226}])
        self.assertEqual((out["sample_size"],out["mae"],out["rmse"],out["mean_bias"]),(2,2.0,2.0,0.0))


class WalkForwardTests(unittest.TestCase):
    def test_predictions_use_only_prior_games_and_require_five(self):
        from walk_forward import evaluate_archive
        games = {}
        for i in range(16):
            event = {"id": str(i), "date": f"2026-11-{i+1:02d}T00:00:00Z",
                     "homeCode": "ATL", "awayCode": "BOS",
                     "homeScore": 105 + i, "awayScore": 100 + i}
            stats = {
                "ATL": {"fieldgoalsattempted": 80, "offensiverebounds": 10,
                        "turnovers": 12, "freethrowsattempted": 20},
                "BOS": {"fieldgoalsattempted": 82, "offensiverebounds": 11,
                        "turnovers": 13, "freethrowsattempted": 21}
            }
            games[str(i)] = {"event": event, "stats": stats}
        report = evaluate_archive({"games": games})
        self.assertEqual(report["games_archived"], 16)
        self.assertEqual(report["comparisons"]["last_5_blend"]["sample_size"], 11)
        self.assertEqual(report["comparisons"]["last_10_blend"]["sample_size"], 6)
        self.assertEqual(report["comparisons"]["last_15_blend"]["sample_size"], 1)
        self.assertEqual(report["comparisons"]["last_5_blend"]["first_target"],
                         "2026-11-06T00:00:00Z")
        cohort = report["common_cohort"]
        self.assertTrue(cohort["comparable"])
        self.assertEqual(cohort["sample_size"], 1)
        self.assertEqual(cohort["first_target"], "2026-11-16T00:00:00Z")
        self.assertEqual(len(cohort["comparisons"]), 9)
        self.assertEqual({v["sample_size"] for v in cohort["comparisons"].values()}, {1})

if __name__=="__main__": unittest.main()
