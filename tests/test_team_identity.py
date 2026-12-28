import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from team_identity import (
    TeamIdentityError, add_provider_id, add_team_alias, empty_registry,
    register_team, resolve_team_id, resolve_team_id_as_of, validate_registry,
)


class TeamIdentityTests(unittest.TestCase):
    def setUp(self):
        self.registry = empty_registry()
        self.tid = register_team(
            self.registry, franchise_name="Golden State Warriors",
            provider="nba_stats", external_id="1610612744",
        )

    def test_uuid_and_provider_crosswalk(self):
        self.assertEqual(resolve_team_id(
            self.registry, provider="nba_stats", external_id="1610612744"
        ), self.tid)

    def test_names_and_abbreviations_are_not_identity_keys(self):
        add_team_alias(self.registry, self.tid, name="GSW", kind="abbreviation")
        self.assertIsNone(resolve_team_id(
            self.registry, provider="team_name", external_id="Golden State Warriors"
        ))

    def test_provider_crosswalk_resolves_only_inside_effective_window(self):
        add_provider_id(self.registry, self.tid, provider="sportradar",
                        external_id="team-44", valid_from="2020-01-01", valid_to="2024-12-31")
        self.assertEqual(resolve_team_id_as_of(self.registry, provider="sportradar",
            external_id="team-44", effective_date="2023-02-01"), self.tid)
        self.assertIsNone(resolve_team_id_as_of(self.registry, provider="sportradar",
            external_id="team-44", effective_date="2025-01-01"))

    def test_provider_crosswalk_requires_valid_event_date(self):
        with self.assertRaisesRegex(TeamIdentityError, "effective_date"):
            resolve_team_id_as_of(self.registry, provider="nba_stats",
                external_id="1610612744", effective_date="not-a-date")

    def test_provider_namespace_is_explicit(self):
        add_provider_id(self.registry, self.tid, provider="espn", external_id="9")
        self.assertEqual(resolve_team_id(
            self.registry, provider="espn", external_id="9"
        ), self.tid)

    def test_provider_collision_rejected(self):
        other = register_team(self.registry, franchise_name="Other Franchise")
        with self.assertRaisesRegex(TeamIdentityError, "another_team"):
            add_provider_id(
                self.registry, other, provider="nba_stats", external_id="1610612744"
            )

    def test_historical_alias_has_validity_window(self):
        add_team_alias(
            self.registry, self.tid, name="Historical City Name",
            kind="market_name", valid_from="1970-01-01", valid_to="1990-12-31",
        )
        alias = self.registry["teams"][0]["aliases"][-1]
        self.assertEqual(alias["valid_to"], "1990-12-31")

    def test_reversed_alias_dates_rejected(self):
        with self.assertRaisesRegex(TeamIdentityError, "reversed"):
            add_team_alias(
                self.registry, self.tid, name="Bad Alias",
                valid_from="2022-01-01", valid_to="2020-01-01",
            )

    def test_provider_id_requires_both_fields(self):
        with self.assertRaisesRegex(TeamIdentityError, "supplied_together"):
            register_team(self.registry, franchise_name="Incomplete", provider="espn")

    def test_duplicate_internal_id_rejected(self):
        with self.assertRaisesRegex(TeamIdentityError, "already_exists"):
            register_team(
                self.registry, franchise_name="Duplicate", team_id=self.tid
            )


if __name__ == "__main__":
    unittest.main()
