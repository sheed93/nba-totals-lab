import unittest

from engine.jupiter_espn_crosscheck import (
    audit_m60_minute_crosscheck,
    audit_team_steals_for_m60_games,
)


class ESPNMinuteCrosscheckTests(unittest.TestCase):
    def setUp(self):
        self.nba_row = {
            "game_id": "0022400001", "person_id": "10", "team_id": "1",
            "minutes": "13:60", "points": 18, "rebounds_total": 5,
            "assists": 4, "steals": 1, "blocks": 0,
            "three_pointers_made": 2, "three_pointers_attempted": 6,
            "season": 2025, "season_type_id": "2",
        }
        self.espn_row = {
            "game_id": "401234", "athlete_id": "1001", "team_id": "101",
            "minutes": 14.0, "did_not_play": False, "reason": None,
            "points": 18, "rebounds": 5, "assists": 4, "steals": 1,
            "blocks": 0, "three_point_field_goals_made": 2,
            "three_point_field_goals_attempted": 6, "season": 2025,
        }
        self.schedule = [{
            "season": 2025, "nba_game_id": "0022400001", "espn_game_id": "401234",
            "match_method": "EXACT_DATE_AND_TEAMS", "match_confidence": 1.0,
        }]
        self.players = [{
            "season": 2025, "nba_player_id": "10", "espn_athlete_id": "1001",
            "espn_team_id": "101", "match_method": "EXACT_ID", "match_confidence": 1.0,
        }]
        self.teams = [{
            "season": 2025, "nba_team_id": "1", "espn_team_id": "101",
            "match_method": "EXACT_ID", "match_confidence": 1.0,
        }]

    def audit(self, **overrides):
        args = {
            "nba_rows": [self.nba_row],
            "espn_rows": [self.espn_row],
            "schedule_crosswalk": self.schedule,
            "player_crosswalk": self.players,
            "team_crosswalk": self.teams,
            "season": 2025,
        }
        args.update(overrides)
        return audit_m60_minute_crosscheck(**args)

    def test_exact_crosswalk_and_team_corroboration_match(self):
        result = self.audit()
        row = result["comparisons"][0]
        self.assertEqual(row["comparison_status"], "MINUTES_AND_PLAYER_STATS_MATCH")
        self.assertEqual(row["minutes_comparison_status"], "ESPN_MATCHES_ROUNDED_UP_CANDIDATE")
        self.assertEqual(row["espn_minutes"], 14.0)
        self.assertEqual(row["schedule_crosswalk_match_confidences"], [1.0])
        self.assertEqual(row["player_crosswalk_match_methods"], ["EXACT_ID"])
        self.assertEqual(row["identity_crosscheck_status"], "TEAM_ID_CROSSCHECK_PASSED")
        self.assertEqual(result["nba_m60_rows"], 1)

    def test_ambiguous_game_crosswalk_is_not_joined(self):
        duplicate = dict(self.schedule[0], espn_game_id="401235")
        result = self.audit(schedule_crosswalk=self.schedule + [duplicate])
        self.assertEqual(result["comparisons"][0]["comparison_status"], "AMBIGUOUS_GAME_CROSSWALK")

    def test_ambiguous_player_crosswalk_is_not_joined(self):
        duplicate = dict(self.players[0], espn_athlete_id="1002")
        result = self.audit(player_crosswalk=self.players + [duplicate])
        self.assertEqual(result["comparisons"][0]["comparison_status"], "AMBIGUOUS_PLAYER_CROSSWALK")

    def test_player_and_team_crosswalk_disagreement_blocks_comparison(self):
        bad_player = dict(self.players[0], espn_team_id="999")
        result = self.audit(player_crosswalk=[bad_player])
        self.assertEqual(result["comparisons"][0]["comparison_status"], "PLAYER_TEAM_CROSSWALK_DISAGREEMENT")

    def test_espn_boxscore_team_disagreement_blocks_stat_comparison(self):
        bad_espn = dict(self.espn_row, team_id="999")
        result = self.audit(espn_rows=[bad_espn])
        self.assertEqual(result["comparisons"][0]["comparison_status"], "ESPN_BOX_TEAM_ID_DISAGREEMENT")

    def test_duplicate_espn_player_game_rows_are_not_collapsed(self):
        result = self.audit(espn_rows=[self.espn_row, self.espn_row])
        self.assertEqual(result["comparisons"][0]["comparison_status"], "DUPLICATE_ESPN_PLAYER_BOX_ROWS")
        self.assertEqual(result["comparisons"][0]["espn_candidate_row_count"], 2)

    def test_player_stat_conflict_is_preserved_even_when_minutes_match(self):
        conflict = dict(self.espn_row, points=19)
        result = self.audit(espn_rows=[conflict])
        row = result["comparisons"][0]
        self.assertEqual(row["minutes_comparison_status"], "ESPN_MATCHES_ROUNDED_UP_CANDIDATE")
        self.assertEqual(row["comparison_status"], "MINUTES_MATCH_WITH_PLAYER_STAT_CONFLICTS")
        self.assertEqual(row["player_stat_conflict_fields"], ["points"])

    def test_missing_game_crosswalk_does_not_fall_back_to_names(self):
        result = self.audit(schedule_crosswalk=[])
        self.assertEqual(result["comparisons"][0]["comparison_status"], "NO_GAME_CROSSWALK")
        self.assertNotIn("espn_game_id", result["comparisons"][0])

    def test_non_m60_rows_are_not_compared(self):
        ordinary = dict(self.nba_row, minutes="13:59")
        result = self.audit(nba_rows=[ordinary])
        self.assertEqual(result["nba_m60_rows"], 0)
        self.assertEqual(result["comparisons"], [])

    def test_invalid_crosswalk_confidence_is_reported_without_crashing(self):
        bad_schedule = [dict(self.schedule[0], match_confidence="not-a-number")]
        result = self.audit(schedule_crosswalk=bad_schedule)
        self.assertEqual(result["crosswalk_audits"]["schedule"]["invalid_match_confidence_rows"], [0])
        self.assertEqual(result["comparisons"][0]["schedule_crosswalk_match_confidences"], [])

    def test_out_of_range_crosswalk_confidence_is_reported(self):
        bad_schedule = [dict(self.schedule[0], match_confidence=1.2)]
        result = self.audit(schedule_crosswalk=bad_schedule)
        self.assertEqual(result["crosswalk_audits"]["schedule"]["out_of_range_match_confidence_rows"], [0])

    def test_duplicate_exact_crosswalk_pair_is_measured_not_called_ambiguous(self):
        result = self.audit(schedule_crosswalk=self.schedule + [dict(self.schedule[0])])
        self.assertEqual(result["crosswalk_audits"]["schedule"]["duplicate_exact_pair_count"], 1)
        self.assertEqual(result["ambiguous_crosswalk_key_counts"]["schedule"], 0)
        self.assertEqual(result["comparisons"][0]["comparison_status"], "MINUTES_AND_PLAYER_STATS_MATCH")

    def test_espn_did_not_play_conflicts_with_nonzero_nba_minutes(self):
        did_not_play = dict(self.espn_row, did_not_play=True)
        result = self.audit(espn_rows=[did_not_play])
        row = result["comparisons"][0]
        self.assertEqual(row["participation_comparison_status"], "ESPN_SAYS_DID_NOT_PLAY")
        self.assertEqual(row["comparison_status"], "MINUTES_MATCH_WITH_PARTICIPATION_CONFLICT")

    def test_numeric_stat_types_compare_by_value_not_string_representation(self):
        numeric = dict(self.espn_row, points=18.0)
        result = self.audit(espn_rows=[numeric])
        self.assertTrue(result["comparisons"][0]["points_match"])

    def test_other_seasons_are_excluded(self):
        old_espn = dict(self.espn_row, season=2024)
        result = self.audit(espn_rows=[old_espn])
        self.assertEqual(result["comparisons"][0]["comparison_status"], "NO_ESPN_PLAYER_BOX_ROW")


if __name__ == "__main__":
    unittest.main()


class ESPNTeamStealsCrosscheckTests(unittest.TestCase):
    def setUp(self):
        self.m60 = [{"game_id": "g1", "team_id": "1", "minutes": "13:60"}]
        self.nba_players = [
            {"game_id": "g1", "team_id": "1", "person_id": "p1", "minutes": "10:00", "comment": "", "steals": 2},
            {"game_id": "g1", "team_id": "1", "person_id": "p2", "minutes": "20:00", "comment": "", "steals": 3},
            {"game_id": "g1", "team_id": "2", "person_id": "p3", "minutes": "15:00", "comment": "", "steals": 1},
        ]
        self.espn_players = [
            {"season": 2025, "game_id": "e1", "team_id": "101", "athlete_id": "a1", "minutes": 10.0, "did_not_play": False, "steals": 2},
            {"season": 2025, "game_id": "e1", "team_id": "101", "athlete_id": "a2", "minutes": 20.0, "did_not_play": False, "steals": 3},
            {"season": 2025, "game_id": "e1", "team_id": "202", "athlete_id": "a3", "minutes": 15.0, "did_not_play": False, "steals": 1},
        ]
        self.nba_teams = [
            {"game_id": "g1", "team_id": "1", "steals": 5},
            {"game_id": "g1", "team_id": "2", "steals": 1},
        ]
        self.espn_teams = [
            {"season": 2025, "game_id": "e1", "team_id": "101", "steals": 5},
            {"season": 2025, "game_id": "e1", "team_id": "202", "steals": 1},
        ]
        self.schedule = [{
            "season": 2025, "nba_game_id": "g1", "espn_game_id": "e1",
            "match_method": "EXACT", "match_confidence": 1.0,
        }]
        self.nba_schedule = [{
            "game_id": "g1", "home_team_id": "1", "away_team_id": "2",
        }]
        self.teams = [
            {"season": 2025, "nba_team_id": "1", "espn_team_id": "101",
             "match_method": "EXACT", "match_confidence": 1.0},
            {"season": 2025, "nba_team_id": "2", "espn_team_id": "202",
             "match_method": "EXACT", "match_confidence": 1.0},
        ]
        self.player_crosswalk = [
            {"season": 2025, "nba_player_id": "p1", "espn_athlete_id": "a1",
             "match_method": "EXACT", "match_confidence": 1.0},
            {"season": 2025, "nba_player_id": "p2", "espn_athlete_id": "a2",
             "match_method": "EXACT", "match_confidence": 1.0},
            {"season": 2025, "nba_player_id": "p3", "espn_athlete_id": "a3",
             "match_method": "EXACT", "match_confidence": 1.0},
        ]

    def audit(self, **overrides):
        args = {
            "nba_m60_rows": self.m60,
            "nba_player_rows": self.nba_players,
            "espn_player_rows": self.espn_players,
            "nba_team_rows": self.nba_teams,
            "espn_team_rows": self.espn_teams,
            "schedule_crosswalk": self.schedule,
            "team_crosswalk": self.teams,
            "nba_schedule_rows": self.nba_schedule,
            "player_crosswalk": self.player_crosswalk,
            "season": 2025,
        }
        args.update(overrides)
        return audit_team_steals_for_m60_games(**args)

    def test_both_teams_in_affected_game_are_reconciled(self):
        result = self.audit()
        self.assertEqual(result["affected_game_team_pairs"], 2)
        self.assertEqual(
            result["status_counts"],
            {"TEAM_STEALS_AND_PLAYER_SUMS_RECONCILED": 2},
        )

    def test_missing_player_steals_blocks_partial_sum_from_passing(self):
        rows = [dict(row) for row in self.nba_players]
        rows[1]["steals"] = None
        result = self.audit(nba_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertIsNone(first["nba_player_sum_steals"])
        self.assertEqual(first["nba_player_rows_missing_steals"], 1)
        self.assertEqual(first["status"], "PLAYER_STEALS_SUM_INCOMPLETE")

    def test_missing_team_box_row_is_found_using_schedule_expected_pair(self):
        result = self.audit(nba_team_rows=[self.nba_teams[0]])
        away = next(row for row in result["comparisons"] if row["nba_team_id"] == "2")
        self.assertEqual(away["status"], "TEAM_BOX_MISSING_OR_DUPLICATED")
        self.assertEqual(away["nba_team_box_row_count"], 0)
        self.assertEqual(result["expected_pairing_basis"], "NBA_STATS_SCHEDULE_HOME_AWAY_IDS")

    def test_missing_schedule_row_is_counted_not_dropped(self):
        result = self.audit(nba_schedule_rows=[])
        self.assertEqual(result["games_missing_schedule_team_pairing"], ["g1"])
        self.assertEqual(result["status_counts"]["M60_GAME_MISSING_SCHEDULE_TEAM_PAIRING"], 1)

    def test_team_boxscore_duplicate_rows_are_not_collapsed(self):
        result = self.audit(nba_team_rows=self.nba_teams + [dict(self.nba_teams[0])])
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertEqual(first["status"], "TEAM_BOX_MISSING_OR_DUPLICATED")
        self.assertEqual(first["nba_team_box_row_count"], 2)

    def test_duplicate_player_rows_block_team_sum_reconciliation(self):
        duplicate = dict(self.nba_players[0])
        rows = self.nba_players + [duplicate]
        result = self.audit(nba_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertIsNone(first["nba_player_sum_steals"])
        self.assertEqual(first["nba_duplicate_player_game_keys"], 1)
        self.assertEqual(first["status"], "PLAYER_STEALS_SUM_INCOMPLETE")

    def test_missing_player_identity_blocks_team_sum_reconciliation(self):
        rows = [dict(row) for row in self.espn_players]
        rows[0]["athlete_id"] = None
        result = self.audit(espn_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertIsNone(first["espn_player_sum_steals"])
        self.assertEqual(first["espn_player_rows_missing_ids"], 1)
        self.assertEqual(first["status"], "PLAYER_STEALS_SUM_INCOMPLETE")

    def test_fractional_player_steals_are_not_truncated(self):
        rows = [dict(row) for row in self.espn_players]
        rows[0]["steals"] = 2.5
        result = self.audit(espn_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertIsNone(first["espn_player_sum_steals"])
        self.assertEqual(first["espn_player_rows_missing_steals"], 1)
        self.assertEqual(first["status"], "PLAYER_STEALS_SUM_INCOMPLETE")

    def test_explicit_dnp_rows_with_null_steals_are_excluded(self):
        nba_rows = self.nba_players + [{
            "game_id": "g1", "team_id": "1", "person_id": "dnp",
            "minutes": "", "comment": "DNP - Coach's Decision", "steals": None,
        }]
        espn_rows = self.espn_players + [{
            "season": 2025, "game_id": "e1", "team_id": "101", "athlete_id": "dnp",
            "minutes": 0.0, "did_not_play": True, "steals": None,
        }]
        result = self.audit(nba_player_rows=nba_rows, espn_player_rows=espn_rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertEqual(first["nba_excluded_nonparticipation_rows"], 1)
        self.assertEqual(first["espn_excluded_nonparticipation_rows"], 1)
        self.assertEqual(first["status"], "TEAM_STEALS_AND_PLAYER_SUMS_RECONCILED")

    def test_iso_duration_minutes_are_recognized_as_played(self):
        rows = [dict(row) for row in self.nba_players]
        rows[0]["minutes"] = "PT10M0S"
        result = self.audit(nba_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertEqual(first["nba_unknown_participation_rows"], 0)
        self.assertEqual(first["status"], "TEAM_STEALS_AND_PLAYER_SUMS_RECONCILED")

    def test_unknown_participation_blocks_team_sum(self):
        rows = [dict(row) for row in self.espn_players]
        rows[0]["minutes"] = None
        rows[0]["did_not_play"] = None
        result = self.audit(espn_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertIsNone(first["espn_player_sum_steals"])
        self.assertEqual(first["espn_unknown_participation_rows"], 1)
        self.assertEqual(first["espn_unknown_participation_samples"][0]["player_id"], "a1")
        self.assertEqual(
            first["espn_unknown_participation_crosschecks"][0]["status"],
            "NBA_SAYS_PLAYED_ESPN_MINUTES_MISSING",
        )
        self.assertEqual(first["status"], "PLAYER_STEALS_SUM_INCOMPLETE")

    def test_nba_dnp_comment_is_crosschecked_against_espn_false_flag(self):
        nba_rows = [dict(row) for row in self.nba_players]
        nba_rows[0]["minutes"] = ""
        nba_rows[0]["comment"] = "DNP - Coach's Decision"
        espn_rows = [dict(row) for row in self.espn_players]
        espn_rows[0]["minutes"] = None
        result = self.audit(nba_player_rows=nba_rows, espn_player_rows=espn_rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertEqual(
            first["espn_unknown_participation_crosschecks"][0]["status"],
            "NBA_EXPLICIT_NONPARTICIPATION_ESPN_FLAG_FALSE",
        )

    def test_dnp_with_positive_minutes_is_a_participation_conflict(self):
        rows = [dict(row) for row in self.espn_players]
        rows[0]["did_not_play"] = True
        result = self.audit(espn_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertEqual(first["espn_participation_conflicts"], 1)
        self.assertEqual(first["status"], "PLAYER_STEALS_SUM_INCOMPLETE")

    def test_team_steals_source_conflict_is_preserved(self):
        rows = [dict(row) for row in self.espn_teams]
        rows[0]["steals"] = 6
        result = self.audit(espn_team_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertEqual(first["status"], "TEAM_STEALS_SOURCE_CONFLICT")
        self.assertFalse(first["team_steals_match"])

    def test_player_sum_vs_team_box_conflict_is_preserved(self):
        rows = [dict(row) for row in self.espn_players]
        rows[0]["steals"] = 4
        result = self.audit(espn_player_rows=rows)
        first = next(row for row in result["comparisons"] if row["nba_team_id"] == "1")
        self.assertEqual(first["status"], "PLAYER_SUM_VS_TEAM_BOX_CONFLICT")
        self.assertFalse(first["espn_player_sum_matches_team_box"])
