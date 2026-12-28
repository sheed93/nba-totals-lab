import unittest

from engine.jupiter_espn_crosscheck import (
    audit_m60_minute_crosscheck,
    audit_team_steals_for_m60_games,
)


class ESPNMinuteCrosscheckTests(unittest.TestCase):
    def setUp(self):
        self.nba = [{
            "game_id": "0022400001",
            "person_id": "123",
            "team_id": "1610612747",
            "minutes": "13:60",
            "points": 18,
            "rebounds_total": 5,
            "assists": 4,
            "steals": 1,
            "blocks": 0,
            "three_pointers_made": 2,
            "three_pointers_attempted": 5,
        }]
        self.schedule = [{
            "season": 2025,
            "nba_game_id": "0022400001",
            "espn_game_id": "401000001",
            "match_method": "EXACT_CROSSWALK",
            "match_confidence": 1.0,
        }]
        self.players = [{
            "season": 2025,
            "nba_player_id": "123",
            "espn_athlete_id": "999",
            "match_method": "EXACT_CROSSWALK",
            "match_confidence": 1.0,
            "espn_team_id": 10,
        }]
        self.teams = [{
            "season": 2025,
            "nba_team_id": "1610612747",
            "espn_team_id": "10",
            "match_method": "team_id_crosswalk",
            "match_confidence": 1.0,
        }]
        self.espn = [{
            "season": 2025,
            "game_id": 401000001,
            "athlete_id": 999,
            "team_id": 10,
            "minutes": 14.0,
            "did_not_play": False,
            "reason": "COACH'S DECISION",
            "points": 18,
            "rebounds": 5,
            "assists": 4,
            "steals": 1,
            "blocks": 0,
            "three_point_field_goals_made": 2,
            "three_point_field_goals_attempted": 5,
        }]

    def test_exact_id_match_flags_rounded_up_candidate_without_rewriting(self):
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn, self.schedule, self.players, self.teams
        )
        row = result["comparisons"][0]
        self.assertEqual(row["comparison_status"], "MINUTES_AND_PLAYER_STATS_MATCH")
        self.assertEqual(row["nba_minutes_raw"], "13:60")
        self.assertEqual(row["espn_minutes"], 14.0)
        self.assertTrue(row["points_match"])
        self.assertEqual(row["schedule_crosswalk_match_confidences"], [1.0])
        self.assertEqual(result["status"], "COMPARISON_ONLY_NO_SOURCE_WINNER_NO_NORMALIZATION")

    def test_missing_crosswalk_is_not_replaced_by_name_matching(self):
        result = audit_m60_minute_crosscheck(self.nba, self.espn, [], self.players, self.teams)
        self.assertEqual(result["comparisons"][0]["comparison_status"], "NO_GAME_CROSSWALK")

    def test_ambiguous_player_crosswalk_is_held(self):
        ambiguous = self.players + [{
            "season": 2025,
            "nba_player_id": "123",
            "espn_athlete_id": "998",
            "match_method": "ALTERNATE",
            "match_confidence": 0.5,
        }]
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn, self.schedule, ambiguous, self.teams
        )
        self.assertEqual(
            result["comparisons"][0]["comparison_status"],
            "AMBIGUOUS_PLAYER_CROSSWALK",
        )

    def test_minutes_disagreement_is_preserved(self):
        self.espn[0]["minutes"] = 13.5
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn, self.schedule, self.players, self.teams
        )
        self.assertEqual(
            result["comparisons"][0]["comparison_status"],
            "MINUTES_DISAGREEMENT_REQUIRES_REVIEW",
        )

    def test_team_crosswalk_disagreement_blocks_player_match(self):
        wrong_team = [dict(self.teams[0], espn_team_id="11")]
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn, self.schedule, self.players, wrong_team
        )
        self.assertEqual(
            result["comparisons"][0]["comparison_status"],
            "PLAYER_TEAM_CROSSWALK_DISAGREEMENT",
        )

    def test_seasonal_player_crosswalk_can_contain_multiple_teams(self):
        traded_player = self.players + [{
            "season": 2025,
            "nba_player_id": "123",
            "espn_athlete_id": "999",
            "espn_team_id": "11",
            "match_method": "exact_name",
            "match_confidence": 1.0,
        }]
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn, self.schedule, traded_player, self.teams
        )
        row = result["comparisons"][0]
        self.assertEqual(row["comparison_status"], "MINUTES_AND_PLAYER_STATS_MATCH")
        self.assertEqual(row["player_crosswalk_espn_team_ids"], ["10", "11"])
        self.assertTrue(row["player_crosswalk_team_id_match"])

    def test_espn_boxscore_team_id_must_match_team_crosswalk(self):
        self.espn[0]["team_id"] = 11
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn, self.schedule, self.players, self.teams
        )
        self.assertEqual(
            result["comparisons"][0]["comparison_status"],
            "ESPN_BOX_TEAM_ID_DISAGREEMENT",
        )

    def test_team_steals_and_player_sums_reconcile(self):
        result = audit_team_steals_for_m60_games(
            self.nba,
            [{"game_id": "0022400001", "team_id": "1610612747", "person_id": "123", "minutes": "10:00", "comment": "", "steals": 2},
             {"game_id": "0022400001", "team_id": "1610612747", "person_id": "124", "minutes": "20:00", "comment": "", "steals": 1}],
            [{"season": 2025, "game_id": 401000001, "team_id": 10, "athlete_id": 999, "minutes": 10.0, "did_not_play": False, "steals": 1},
             {"season": 2025, "game_id": 401000001, "team_id": 10, "athlete_id": 998, "minutes": 20.0, "did_not_play": False, "steals": 2}],
            [{"game_id": "0022400001", "team_id": "1610612747", "steals": 3}],
            [{"season": 2025, "game_id": 401000001, "team_id": 10, "steals": 3}],
            self.schedule,
            self.teams,
        )
        self.assertEqual(
            result["comparisons"][0]["status"],
            "TEAM_STEALS_AND_PLAYER_SUMS_RECONCILED",
        )

    def test_schedule_master_requires_both_home_and_away_team_pairs(self):
        nba_schedule = [{
            "game_id": "0022400001",
            "home_team_id": "1610612747",
            "away_team_id": "1610612738",
        }]
        team_crosswalk = self.teams + [{
            "season": 2025,
            "nba_team_id": "1610612738",
            "espn_team_id": "9",
            "match_method": "team_id_crosswalk",
            "match_confidence": 1.0,
        }]
        nba_team_rows = [
            {"game_id": "0022400001", "team_id": "1610612747", "steals": 3},
            {"game_id": "0022400001", "team_id": "1610612738", "steals": 4},
        ]
        espn_team_rows = [
            {"season": 2025, "game_id": 401000001, "team_id": 10, "steals": 3},
            {"season": 2025, "game_id": 401000001, "team_id": 9, "steals": 4},
        ]
        nba_players = [
            {"game_id": "0022400001", "team_id": "1610612747", "person_id": "123", "minutes": "10:00", "comment": "", "steals": 3},
            {"game_id": "0022400001", "team_id": "1610612738", "person_id": "124", "minutes": "10:00", "comment": "", "steals": 4},
        ]
        espn_players = [
            {"season": 2025, "game_id": 401000001, "team_id": 10, "athlete_id": 999, "minutes": 10.0, "did_not_play": False, "steals": 3},
            {"season": 2025, "game_id": 401000001, "team_id": 9, "athlete_id": 998, "minutes": 10.0, "did_not_play": False, "steals": 4},
        ]
        result = audit_team_steals_for_m60_games(
            self.nba, nba_players, espn_players, nba_team_rows, espn_team_rows,
            self.schedule, team_crosswalk, nba_schedule_rows=nba_schedule,
        )
        self.assertEqual(result["affected_game_team_pairs"], 2)
        self.assertEqual(
            result["status_counts"],
            {"TEAM_STEALS_AND_PLAYER_SUMS_RECONCILED": 2},
            msg=str(result["comparisons"]),
        )

    def test_team_steals_disagreement_is_not_resolved_automatically(self):
        result = audit_team_steals_for_m60_games(
            self.nba,
            [{"game_id": "0022400001", "team_id": "1610612747", "person_id": "123", "minutes": "10:00", "comment": "", "steals": 2}],
            [{"season": 2025, "game_id": 401000001, "team_id": 10, "athlete_id": 999, "minutes": 10.0, "did_not_play": False, "steals": 1}],
            [{"game_id": "0022400001", "team_id": "1610612747", "person_id": "p1", "minutes": "10:00", "comment": "", "steals": 2}],
            [{"season": 2025, "game_id": 401000001, "team_id": 10, "athlete_id": "a1", "minutes": 10.0, "did_not_play": False, "steals": 1}],
            self.schedule,
            self.teams,
        )
        self.assertEqual(
            result["comparisons"][0]["status"],
            "TEAM_STEALS_SOURCE_CONFLICT",
        )

    def test_minutes_match_does_not_hide_player_stat_conflict(self):
        self.nba[0]["steals"] = 2
        self.espn[0]["steals"] = 1
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn, self.schedule, self.players, self.teams
        )
        row = result["comparisons"][0]
        self.assertEqual(row["minutes_comparison_status"], "ESPN_MATCHES_ROUNDED_UP_CANDIDATE")
        self.assertEqual(row["comparison_status"], "MINUTES_MATCH_WITH_PLAYER_STAT_CONFLICTS")
        self.assertEqual(row["player_stat_conflict_fields"], ["steals"])
        self.assertEqual(result["player_stat_conflict_counts"], {"steals": 1})

    def test_duplicate_espn_player_box_rows_are_not_selected(self):
        result = audit_m60_minute_crosscheck(
            self.nba, self.espn + self.espn, self.schedule, self.players, self.teams
        )
        self.assertEqual(
            result["comparisons"][0]["comparison_status"],
            "DUPLICATE_ESPN_PLAYER_BOX_ROWS",
        )


if __name__ == "__main__":
    unittest.main()
