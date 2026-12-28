import unittest
from engine.jupiter_features import build_player_prediction_features

class PredictionFeaturesTests(unittest.TestCase):
    def test_feature_set_tracks_missing_values_without_imputation(self):
        profile={"player_id":"p1","as_of_utc":"2026-12-20T00:00:00Z","games_in_scope":5,
          "scope_total":{"per_game":{"points":20},"per36":{"points":24},"minutes_per_game":30,
            "volatility":{"points":4}},"windows":{"10":{"per_game":{"points":21},"minutes_per_game":31}}}
        out=build_player_prediction_features(player_profile=profile,as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(out["features"]["points_per_game"],20)
        self.assertIsNone(out["features"]["usage_percentage"])
        self.assertEqual(out["feature_status"]["usage_percentage"],"MISSING_NOT_IMPUTED")
        self.assertEqual(out["prediction_eligibility"],"RESEARCH_FEATURES_ONLY")
    def test_future_profile_rejected(self):
        with self.assertRaisesRegex(ValueError,"after_prediction_cutoff"):
            build_player_prediction_features(player_profile={"as_of_utc":"2026-12-30T00:00:00Z"},
              as_of_utc="2026-12-28T00:00:00Z")
    def test_advanced_and_career_features_join(self):
        out=build_player_prediction_features(player_profile={"player_id":"p1","games_in_scope":20},
          advanced_metrics={"usage_percentage":25.1},career_history={"career_games":600},
          as_of_utc="2026-12-28T00:00:00Z")
        self.assertEqual(out["features"]["usage_percentage"],25.1)
        self.assertEqual(out["features"]["career_games"],600)

if __name__=="__main__": unittest.main()
