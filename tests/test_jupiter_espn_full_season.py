import unittest

from engine.jupiter_espn_full_season import audit_full_season_player_boxscores


class FullSeasonPlayerReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.nba = [{
            "game_id": "0022400001",
            "person_id": "123",
            "team_id": "1610612747",
            "minutes": "13:60",
            "comment": "",
            "points": 18,
            "rebounds_total": 5,
            "assists": 4,
            "steals": 2,
            "blocks": 0,
            "three_pointers_made": 2,
            "three_pointers_attempted": 5,
        }]
        self.espn = [{
            "season": 2025,
            "game_id": 401000001,
            "athlete_id": 999,
            "team_id": 10,
            "minutes": 14.0,
            "did_not_play": False,
            "points": 18,
            "rebounds": 5,
            "assists": 4,
            "steals": 1,
            "blocks": 0,
            "three_point_field_goals_made": 2,
            "three_point_field_goals_attempted": 5,
        }]
        self.schedule = [{
            "season": 2025,
            "nba_game_id": "0022400001",
            "espn_game_id": "401000001",
            "match_method": "both",
            "match_confidence": 1.0,
        }]
        self.players = [{
            "season": 2025,
            "nba_player_id": "123",
            "espn_athlete_id": "999",
            "espn_team_id": 10,
            "match_method": "exact_name",
            "match_confidence": 1.0,
        }]
        self.teams = [{
            "season": 2025,
            "nba_team_id": "1610612747",
            "espn_team_id": "10",
            "match_method": "game_dates",
            "match_confidence": 0.988,
        }]

    def audit(self, nba=None, espn=None, schedule=None, players=None, teams=None):
        return audit_full_season_player_boxscores(
            self.nba if nba is None else nba,
            self.espn if espn is None else espn,
            self.schedule if schedule is None else schedule,
            self.players if players is None else players,
            self.teams if teams is None else teams,
            season=2025,
        )

    def test_exact_id_team_match_compares_all_fields(self):
        result = self.audit()
        self.assertEqual(result["matched_exact_id_and_team_rows"], 1)
        self.assertEqual(result["m60_rows"], 1)
        self.assertEqual(result["m60_round_up_matches"], 1)
        self.assertEqual(result["field_comparison_counts"]["minutes"]["EXACT_DECIMAL_MATCH"], 1)
        self.assertEqual(result["field_comparison_counts"]["points"]["MATCH"], 1)
        self.assertEqual(result["field_comparison_counts"]["steals"]["MISMATCH"], 1)
        self.assertEqual(result["player_stat_conflict_sample"][0]["field"], "steals")

    def test_espn_integer_minutes_are_compared_as_precision_candidates(self):
        nba = [dict(self.nba[0], minutes="13:30")]
        espn = [dict(self.espn[0], minutes=14.0)]
        result = self.audit(nba=nba, espn=espn)
        self.assertEqual(
            result["field_comparison_counts"]["minutes"]["WHOLE_MINUTE_CANDIDATE_MATCH"],
            1,
        )
        self.assertEqual(
            result["minute_precision_diagnostics"]["candidate_match_counts"]["NEAREST_HALF_UP"],
            1,
        )
        self.assertEqual(
            result["minute_precision_diagnostics"]["candidate_match_counts"]["CEILING"],
            1,
        )
        self.assertEqual(
            result["minute_precision_diagnostics"]["comparison_basis"],
            "NBA_STATS_MM_SS_EXACT_DECIMAL_AND_WHOLE_MINUTE_CANDIDATES; NO_ROUNDING_RULE_SELECTED",
        )

    def test_fractional_espn_minutes_compare_to_exact_mmss(self):
        nba = [dict(self.nba[0], minutes="13:30")]
        espn = [dict(self.espn[0], minutes=13.5)]
        result = self.audit(nba=nba, espn=espn)
        self.assertEqual(
            result["field_comparison_counts"]["minutes"]["EXACT_DECIMAL_MATCH"],
            1,
        )

    def test_minutes_outside_all_whole_minute_candidates_remain_mismatch(self):
        nba = [dict(self.nba[0], minutes="13:30")]
        espn = [dict(self.espn[0], minutes=16.0)]
        result = self.audit(nba=nba, espn=espn)
        self.assertEqual(
            result["field_comparison_counts"]["minutes"]["MISMATCH_AFTER_WHOLE_MINUTE_CANDIDATES"],
            1,
        )
        self.assertEqual(len(result["minute_precision_diagnostics"]["mismatch_samples"]), 1)

    def test_name_order_player_crosswalk_is_explicitly_flagged_for_review(self):
        players = [dict(self.players[0], match_method="name_order")]
        result = self.audit(players=players)
        self.assertEqual(result["matched_exact_id_and_team_rows"], 1)
        self.assertEqual(result["player_crosswalk_audit"]["ambiguous_source_key_count"], 0)
        self.assertEqual(result["player_crosswalk_review_samples"][0]["match_method"], "name_order")

    def test_repeated_player_identity_across_team_contexts_is_not_false_duplicate(self):
        players = [
            dict(self.players[0], espn_team_id=10),
            dict(self.players[0], espn_team_id=11),
        ]
        result = self.audit(players=players)
        audit = result["player_crosswalk_audit"]
        self.assertEqual(audit["duplicate_exact_pair_count"], 0)
        self.assertEqual(audit["repeated_identity_pair_across_contexts_count"], 1)
        self.assertEqual(audit["ambiguous_source_key_count"], 0)

    def test_same_player_crosswalk_pair_same_team_is_duplicate(self):
        result = self.audit(players=self.players + [dict(self.players[0])])
        self.assertEqual(result["player_crosswalk_audit"]["duplicate_exact_pair_count"], 1)
        self.assertEqual(result["player_crosswalk_audit"]["repeated_identity_pair_across_contexts_count"], 0)

    def test_invalid_crosswalk_confidence_is_reported_without_crashing(self):
        players = [dict(self.players[0], match_confidence="not-a-number")]
        result = self.audit(players=players)
        self.assertEqual(result["player_crosswalk_audit"]["invalid_match_confidence_rows"], [0])
        self.assertEqual(result["player_crosswalk_confidence_counts"]["INVALID"], 1)
        self.assertEqual(result["player_crosswalk_review_samples"][0]["match_confidence"], "not-a-number")

    def test_missing_player_crosswalk_is_not_replaced_by_name_join(self):
        result = self.audit(players=[])
        self.assertEqual(result["unmatched_or_ambiguous_counts"]["NO_PLAYER_CROSSWALK"], 1)
        self.assertEqual(result["matched_exact_id_and_team_rows"], 0)

    def test_player_team_crosswalk_disagreement_is_held(self):
        players = [dict(self.players[0], espn_team_id=11)]
        result = self.audit(players=players)
        self.assertEqual(
            result["unmatched_or_ambiguous_counts"]["PLAYER_CROSSWALK_TEAM_DISAGREEMENT"],
            1,
        )

    def test_duplicate_nba_player_game_team_rows_are_quarantined(self):
        result = self.audit(nba=self.nba + self.nba)
        self.assertEqual(result["matched_exact_id_and_team_rows"], 0)
        self.assertEqual(
            result["unmatched_or_ambiguous_counts"]["DUPLICATE_NBA_PLAYER_GAME_TEAM_KEY"],
            2,
        )

    def test_unmatched_espn_player_game_row_is_reported_in_reverse_audit(self):
        players = self.players + [{
            "season": 2025,
            "nba_player_id": "777",
            "espn_athlete_id": "888",
            "espn_team_id": 10,
            "match_method": "exact_name",
            "match_confidence": 1.0,
        }]
        espn = self.espn + [dict(self.espn[0], athlete_id=888)]
        result = self.audit(espn=espn, players=players)
        self.assertEqual(result["espn_reverse_matched_unique_nba_counterpart_rows"], 1)
        self.assertEqual(
            result["unmatched_espn_player_game_row_counts"]["ESPN_ONLY_PLAYER_GAME_ACTIVITY_WITHOUT_NBA_COUNTERPART"],
            1,
        )
        self.assertEqual(
            result["unmatched_espn_player_game_row_samples"][0]["espn_athlete_id"],
            "888",
        )

    def test_espn_only_zero_stats_without_minutes_remains_unresolved(self):
        players = self.players + [{
            "season": 2025, "nba_player_id": "777", "espn_athlete_id": "888",
            "espn_team_id": 10, "match_method": "exact_name", "match_confidence": 1.0,
        }]
        espn = [dict(self.espn[0], athlete_id=888, minutes=None, points=0, steals=0)]
        result = self.audit(espn=espn, players=players)
        self.assertEqual(
            result["unmatched_espn_player_game_row_counts"]["ESPN_ONLY_ZERO_STATS_NO_MINUTES_PARTICIPATION_UNRESOLVED"],
            1,
        )

    def test_espn_only_explicit_dnp_is_separated_from_unknown_participation(self):
        players = self.players + [{
            "season": 2025, "nba_player_id": "777", "espn_athlete_id": "888",
            "espn_team_id": 10, "match_method": "exact_name", "match_confidence": 1.0,
        }]
        espn = [dict(self.espn[0], athlete_id=888, minutes=None, did_not_play=True, points=None, steals=None)]
        result = self.audit(espn=espn, players=players)
        self.assertEqual(
            result["unmatched_espn_player_game_row_counts"]["ESPN_ONLY_EXPLICIT_NONPARTICIPATION"],
            1,
        )

    def test_duplicate_espn_rows_are_counted_in_reverse_audit(self):
        result = self.audit(espn=self.espn + self.espn)
        self.assertEqual(
            result["duplicate_espn_reverse_player_game_team_keys"]["duplicate_key_count"],
            1,
        )

    def test_duplicate_espn_player_game_team_rows_are_held(self):
        result = self.audit(espn=self.espn + self.espn)
        self.assertEqual(result["matched_exact_id_and_team_rows"], 0)
        self.assertEqual(
            result["unmatched_or_ambiguous_counts"]["DUPLICATE_ESPN_PLAYER_GAME_TEAM_ROWS"],
            1,
        )

    def test_stat_missingness_is_counted_not_imputed(self):
        espn = [dict(self.espn[0], blocks=None)]
        result = self.audit(espn=espn)
        self.assertEqual(
            result["field_comparison_counts"]["blocks"]["MISSING_ON_ONE_OR_BOTH"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
