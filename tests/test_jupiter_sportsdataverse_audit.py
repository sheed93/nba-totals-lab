import unittest

from engine.jupiter_dataset_audit import (
    audit_sportsdataverse_player_boxscores,
    audit_sportsdataverse_schedule,
    audit_sportsdataverse_team_boxscores,
)


class SportsDataverseRawAuditTests(unittest.TestCase):
    def player(self, **overrides):
        row = {
            "team_id": 1, "person_id": 10, "comment": "", "minutes": "32:15",
            "points": 18, "rebounds_total": 5, "assists": 4, "steals": 1,
            "blocks": 0, "three_pointers_made": 2, "three_pointers_attempted": 6,
            "game_id": "0022400001", "season": 2025, "season_type_id": "Regular Season",
        }
        row.update(overrides)
        return row

    def test_player_schema_audit_and_dnp_semantics(self):
        rows = [self.player(), self.player(person_id=11, comment="DNP - Coach's Decision",
                                           minutes="", points=0)]
        result = audit_sportsdataverse_player_boxscores(rows)
        self.assertEqual(result["row_count"], 2)
        self.assertEqual(result["explicit_dnp_row_count"], 1)
        self.assertEqual(result["status"], "RAW_SCHEMA_AUDIT_PASSED")
        self.assertFalse(result["normalization_performed"])

    def test_blank_minutes_without_status_blocks_clean_pass(self):
        result = audit_sportsdataverse_player_boxscores([self.player(minutes="")])
        self.assertEqual(result["status"], "PARTIAL_SEMANTIC_REVIEW_REQUIRED")

    def test_duplicate_player_game_key_is_reported(self):
        result = audit_sportsdataverse_player_boxscores([self.player(), self.player()])
        self.assertEqual(len(result["duplicate_keys"]), 1)

    def test_team_boxscore_requires_two_distinct_teams_per_game(self):
        base = {"team_id": 1, "team_tricode": "BOS", "game_id": "g1", "season": 2025,
                "season_type_id": "Regular Season", "points": 110, "field_goals_made": 40,
                "field_goals_attempted": 85, "three_pointers_made": 12,
                "three_pointers_attempted": 30, "rebounds_total": 40, "assists": 25,
                "steals": 7, "blocks": 4, "turnovers": 12}
        result = audit_sportsdataverse_team_boxscores([base])
        self.assertEqual(result["status"], "TEAM_PAIRING_REVIEW_REQUIRED")

    def test_iso8601_minutes_duration_is_recognized(self):
        result = audit_sportsdataverse_player_boxscores([self.player(minutes="PT32M15.00S")])
        self.assertEqual(result["invalid_minutes_count"], 0)
        self.assertEqual(result["minutes_format_counts"]["ISO_8601_DURATION"], 1)
        self.assertEqual(result["status"], "RAW_SCHEMA_AUDIT_PASSED")

    def test_invalid_minutes_are_sampled_for_review(self):
        result = audit_sportsdataverse_player_boxscores([self.player(minutes="not-a-duration")])
        self.assertEqual(result["invalid_minutes_count"], 1)
        self.assertEqual(result["invalid_minutes_samples"][0]["minutes"], "not-a-duration")
        self.assertEqual(result["status"], "QUARANTINE_OR_REVIEW_REQUIRED")

    def test_dnd_and_nwt_are_separate_explicit_statuses(self):
        rows = [
            self.player(person_id=21, comment="DND - Injury/Illness", minutes=""),
            self.player(person_id=22, comment="NWT - Not With Team", minutes=""),
        ]
        result = audit_sportsdataverse_player_boxscores(rows)
        self.assertEqual(result["explicit_dnp_row_count"], 0)
        self.assertEqual(result["explicit_dnd_row_count"], 1)
        self.assertEqual(result["explicit_nwt_row_count"], 1)
        self.assertEqual(result["blank_minutes_without_explicit_status_count"], 0)

    def test_sixty_second_minute_overflow_is_flagged_not_silently_fixed(self):
        result = audit_sportsdataverse_player_boxscores([self.player(minutes="13:60")])
        self.assertEqual(result["invalid_minutes_count"], 0)
        self.assertEqual(result["minutes_rounding_overflow_count"], 1)
        self.assertEqual(result["status"], "PARTIAL_SEMANTIC_REVIEW_REQUIRED")

    def test_all_minute_rounding_overflow_rows_are_retained_for_crosscheck(self):
        rows = [self.player(person_id=i, minutes="13:60") for i in range(20)]
        result = audit_sportsdataverse_player_boxscores(rows)
        self.assertEqual(result["minutes_rounding_overflow_count"], 20)
        self.assertEqual(len(result["minutes_rounding_overflow_samples"]), 20)

    def test_schedule_missing_status_is_visible(self):
        row = {"game_id": "g1", "season": 2025, "game_date_time_utc": "2024-10-22T23:30:00Z",
               "home_team_id": 1, "away_team_id": 2, "game_status": 3,
               "in_player_boxscores": True, "in_team_boxscores": True, "in_pbp": False}
        result = audit_sportsdataverse_schedule([row])
        self.assertEqual(result["status_counts"]["FINAL"], 1)
        self.assertEqual(result["in_player_boxscores_games_present"], 1)
        self.assertEqual(result["in_pbp_games_present"], 0)
        self.assertEqual(result["status"], "RAW_SCHEMA_AUDIT_PASSED")


if __name__ == "__main__":
    unittest.main()
