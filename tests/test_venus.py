import sys, math, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engine"))
from model_factory import mixture_cdf, mixture_quantile, probabilities, project_total, overtime_probability
from market_engine import binary_kelly
import calibration_engine as calibration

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

if __name__=="__main__": unittest.main()


class ESPNAndPolymarketParsingTests(unittest.TestCase):
    def test_combined_espn_boxscore_values_produce_possessions(self):
        import quant_pipeline as qp
        stats=qp.normalize_team_stats({
            "fieldgoalsmade-fieldgoalsattempted":"40-88",
            "offensiverebounds":10,
            "turnovers":12,
            "freethrowsmade-freethrowsattempted":"15-20"
        })
        self.assertEqual(stats["fieldgoalsattempted"],88.0)
        self.assertEqual(stats["freethrowsattempted"],20.0)
        self.assertAlmostEqual(qp.possessions(stats),98.8,places=6)

    def test_espn_abbreviations_map_to_canonical_nba_codes(self):
        import quant_pipeline as qp
        self.assertEqual(qp.canonical_code("GS"),"GSW")
        self.assertEqual(qp.canonical_code("NO"),"NOP")
        self.assertEqual(qp.canonical_code("NY"),"NYK")
        self.assertEqual(qp.canonical_code("UTAH"),"UTA")

    def test_polymarket_total_match_returns_line_and_over_price(self):
        import quant_pipeline as qp
        markets=[{
            "id":"fixture-market","slug":"nba-gsw-phx-2026-12-28-total-219pt5",
            "question":"Warriors vs. Suns: O/U 219.5",
            "outcomes":'["Over","Under"]',"outcomePrices":'["0.51","0.49"]',
            "volume24hr":"2500"
        }]
        matched=qp.market_for(markets,"PHX","GS")
        self.assertIsNotNone(matched)
        self.assertEqual(matched["line"],219.5)
        self.assertAlmostEqual(matched["over_probability"],51.0)
        self.assertEqual(matched["market_id"],"fixture-market")

    def test_missing_market_is_not_fabricated(self):
        import quant_pipeline as qp
        self.assertIsNone(qp.market_for([],"BOS","CLE"))
