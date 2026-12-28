import sys, unittest, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"engine"))
from market_engine import parse_market, calculate_edges
from model_factory import project_total, probabilities
from backtest_lab import evaluate

class MarketTests(unittest.TestCase):
    def test_book_and_executable_edge(self):
        m=parse_market({"id":"m1","outcomes":["Over","Under"],"outcomePrices":["0.52","0.48"],"bestBid":"0.50","bestAsk":"0.54","volume24hr":"1200"})
        self.assertAlmostEqual(m["spread"],0.04,places=6)
        e=calculate_edges(0.60,m)
        self.assertAlmostEqual(e["executable_edge"],0.06,places=6)
        self.assertAlmostEqual(e["mid_edge"],0.08,places=6)
    def test_missing_market_fields_are_null(self):
        m=parse_market({"id":"m2"})
        self.assertIsNone(m["best_ask"])
        self.assertEqual(calculate_edges(.55,m)["executable_status"],"MISSING_ASK")
    def test_nan_rejected(self):
        self.assertIsNone(parse_market({"bestAsk":float("nan")})["best_ask"])

class ModelTests(unittest.TestCase):
    def test_projection_and_probability(self):
        p=project_total(home_ortg=116,away_ortg=114,home_drtg=113,away_drtg=112,home_pace=99,away_pace=100)
        self.assertTrue(p["available"])
        probs=probabilities(p,225.5)
        self.assertAlmostEqual(probs["over_prob"]+probs["under_prob"],1,places=5)
        self.assertIn("NOT_EMPIRICALLY_CALIBRATED",probs["probability_status"])
    def test_missing_inputs_disable_projection(self):
        self.assertFalse(project_total(home_ortg=None,away_ortg=114,home_drtg=113,away_drtg=112,home_pace=99,away_pace=100)["available"])

class BacktestTests(unittest.TestCase):
    def test_chronological_metrics(self):
        rows=[
          {"prediction_timestamp_utc":"2026-01-01T00:00:00Z","projected_total":220,"actual_total":222,"over_probability":.6,"outcome_over":1},
          {"prediction_timestamp_utc":"2026-01-02T00:00:00Z","projected_total":230,"actual_total":227,"over_probability":.4,"outcome_over":0}
        ]
        r=evaluate(rows)
        self.assertEqual(r["sample_size"],2)
        self.assertAlmostEqual(r["mae"],2.5)
        self.assertTrue(r["chronological"])
    def test_timestamp_required(self):
        with self.assertRaises(ValueError): evaluate([{"projected_total":220,"actual_total":221}])

if __name__=="__main__": unittest.main()
