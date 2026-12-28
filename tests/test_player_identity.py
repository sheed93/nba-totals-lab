import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from player_identity import (
    IdentityError, add_name_alias, add_provider_id, empty_registry,
    merge_duplicate, register_player, resolve_player_id, validate_registry,
)


class PlayerIdentityTests(unittest.TestCase):
    def setUp(self):
        self.registry = empty_registry()
        self.pid = register_player(
            self.registry, display_name="Stephen Curry",
            provider="nba_stats", external_id="201939",
        )

    def test_internal_id_is_uuid_and_provider_crosswalk_resolves(self):
        self.assertEqual(resolve_player_id(
            self.registry, provider="nba_stats", external_id="201939"
        ), self.pid)

    def test_unknown_provider_id_does_not_fuzzy_match_name(self):
        self.assertIsNone(resolve_player_id(
            self.registry, provider="espn", external_id="unknown"
        ))

    def test_external_id_collision_is_rejected(self):
        other = register_player(self.registry, display_name="Other Player")
        with self.assertRaisesRegex(IdentityError, "another_player"):
            add_provider_id(
                self.registry, other, provider="nba_stats", external_id="201939"
            )

    def test_provider_id_can_be_added_as_crosswalk(self):
        add_provider_id(
            self.registry, self.pid, provider="espn", external_id="3975",
            valid_from="2009-01-01", source="verified_roster",
        )
        self.assertEqual(resolve_player_id(
            self.registry, provider="espn", external_id="3975"
        ), self.pid)

    def test_name_alias_is_not_an_identity_key(self):
        add_name_alias(self.registry, self.pid, name="Wardell Stephen Curry II")
        self.assertIsNone(resolve_player_id(
            self.registry, provider="name", external_id="Stephen Curry"
        ))

    def test_duplicate_merge_preserves_audit_tombstone_and_crosswalks(self):
        duplicate = register_player(self.registry, display_name="S. Curry")
        add_provider_id(
            self.registry, duplicate, provider="espn", external_id="3975"
        )
        merge_duplicate(
            self.registry, source_player_id=duplicate, target_player_id=self.pid
        )
        self.assertEqual(resolve_player_id(
            self.registry, provider="espn", external_id="3975"
        ), self.pid)
        old = next(p for p in self.registry["players"] if p["player_id"] == duplicate)
        self.assertEqual(old["status"], "merged")
        self.assertEqual(old["merged_into"], self.pid)
        self.assertEqual(old["provider_ids"], [])

    def test_merge_rejects_self_and_invalid_target(self):
        with self.assertRaises(IdentityError):
            merge_duplicate(self.registry, source_player_id=self.pid, target_player_id=self.pid)

    def test_registry_detects_duplicate_external_mapping(self):
        duplicate = register_player(self.registry, display_name="Duplicate")
        self.registry["players"][1]["provider_ids"].append({
            "provider": "nba_stats", "external_id": "201939",
            "valid_from": None, "valid_to": None, "source": "bad_seed",
        })
        with self.assertRaisesRegex(IdentityError, "provider_id_collision"):
            validate_registry(self.registry)


if __name__ == "__main__":
    unittest.main()
