"""Integration-contract tests for the fail-closed Polymarket CLV adapter."""
import unittest

from engine.polymarket_clv_adapter import adapt_polymarket_observation

CONTRACT = {
    "market_type": "game_total",
    "period": "full_game",
    "scope": "match",
    "overtime_included": True,
    "settlement_rules": "reviewed_standard_total_v1",
}
MARKET = {
    "id": "poly-123",
    "question": "Team A vs Team B: Total Points",
    "slug": "team-a-team-b-total-points",
    "outcomes": '["Over", "Under"]',
    "outcomePrices": '["0.54", "0.46"]',
}

class PolymarketCLVAdapterTests(unittest.TestCase):
    def adapt(self, **kwargs):
        args = dict(market=MARKET, game_id="espn-001",
                    captured_at="2026-12-29T19:00:00+01:00",
                    market_line=224.5, market_contract=CONTRACT)
        args.update(kwargs)
        return adapt_polymarket_observation(**args)

    def test_adapter_01_explicit_contract_is_accepted(self):
        result = self.adapt()
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["snapshot"]["source"], "polymarket")
        self.assertEqual(result["snapshot"]["captured_at"], "2026-12-29T18:00:00Z")
        self.assertEqual(result["snapshot"]["market_line"], 224.5)

    def test_adapter_02_missing_contract_is_quarantined(self):
        result = self.adapt(market_contract=None)
        self.assertEqual(result["status"], "quarantined")
        self.assertIsNone(result["snapshot"])

    def test_adapter_03_market_text_cannot_infer_settlement_semantics(self):
        contract = {k: v for k, v in CONTRACT.items() if k != "settlement_rules"}
        result = self.adapt(market_contract=contract)
        self.assertEqual(result["status"], "quarantined")

    def test_adapter_04_provider_identity_is_fixed_to_polymarket(self):
        result = self.adapt()
        self.assertEqual(result["snapshot"]["market_identity"]["provider"], "polymarket")

    def test_adapter_05_provider_market_id_is_preserved_separately(self):
        result = self.adapt()["snapshot"]
        self.assertEqual(result["provider_market_id"], "poly-123")
        self.assertNotEqual(result["market_id"], result["provider_market_id"])

    def test_adapter_06_provider_market_id_is_part_of_canonical_identity(self):
        first = self.adapt(market={**MARKET, "id": "poly-123"})["snapshot"]["market_id"]
        second = self.adapt(market={**MARKET, "id": "poly-456"})["snapshot"]["market_id"]
        self.assertNotEqual(first, second)

    def test_adapter_07_outcome_probabilities_are_parsed_not_mislabeled_as_odds(self):
        market = {**MARKET, "outcomePrices": '["0.55", "NaN"]'}
        result = self.adapt(market=market)["snapshot"]
        self.assertEqual(result["over_probability"], 0.55)
        self.assertIsNone(result["under_probability"])

    def test_adapter_08_no_line_or_valid_prices_is_quarantined(self):
        market = {**MARKET, "outcomePrices": '["NaN", "1.4"]'}
        result = self.adapt(market=market, market_line=None)
        self.assertEqual(result["status"], "quarantined")

    def test_adapter_09_invalid_timestamp_is_quarantined(self):
        result = self.adapt(captured_at="2026-12-29T18:00:00")
        self.assertEqual(result["status"], "quarantined")

if __name__ == "__main__":
    unittest.main()
