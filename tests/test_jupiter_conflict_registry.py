import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class JupiterConflictRegistryTests(unittest.TestCase):
    def test_steals_conflict_is_preserved_without_source_winner(self):
        ledger = json.loads(
            (ROOT / "data" / "jupiter_1_2_source_conflicts.json").read_text(encoding="utf-8")
        )
        self.assertEqual(ledger["schema_version"], "jupiter-source-conflict-ledger-1.0")
        self.assertEqual(len(ledger["conflicts"]), 1)
        conflict = ledger["conflicts"][0]
        self.assertEqual(ledger["evidence_workflow_run_id"], 52351424927)
        self.assertEqual(ledger["evidence_artifact"]["id"], 18073577545)
        self.assertEqual(conflict["field"], "steals")
        self.assertEqual(conflict["status"], "OPEN_SOURCE_EVENT_DISAGREEMENT")
        self.assertEqual(conflict["resolution"], "UNRESOLVED_NO_SOURCE_WINNER")
        values = {row["provider"]: row["value"] for row in conflict["source_observations"]}
        self.assertEqual(values["sportsdataverse_nba_stats"], 2)
        self.assertEqual(values["sportsdataverse_espn_nba"], 1)
        self.assertEqual(conflict["team_box_reconciliation"]["nba_stats_team_box_steals"], 12)
        self.assertEqual(conflict["team_box_reconciliation"]["espn_team_box_steals"], 11)
        self.assertTrue(conflict["team_box_reconciliation"]["both_sources_internally_reconcile"])

    def test_play_by_play_evidence_keeps_provider_specific_event_counts(self):
        ledger = json.loads(
            (ROOT / "data" / "jupiter_1_2_source_conflicts.json").read_text(encoding="utf-8")
        )
        evidence = ledger["conflicts"][0]["play_by_play_evidence"]
        self.assertEqual(evidence["nba_stats"]["credited_steal_event_count"], 2)
        self.assertEqual(evidence["espn"]["credited_steal_event_count"], 1)
        self.assertEqual(evidence["shared_event_clock"], "Q4 03:29")
        self.assertEqual(evidence["additional_nba_stats_event_clock"], "Q4 09:50")
        self.assertTrue(evidence["event_level_disagreement_confirmed"])
        self.assertEqual(evidence["event_level_winner"], "UNRESOLVED")

    def test_conflict_does_not_apply_automatic_normalization(self):
        ledger = json.loads(
            (ROOT / "data" / "jupiter_1_2_source_conflicts.json").read_text(encoding="utf-8")
        )
        conflict = ledger["conflicts"][0]
        self.assertEqual(
            conflict["normalization_effect"],
            "PRESERVE_BOTH_VALUES_NO_AUTOMATIC_CORRECTION",
        )


if __name__ == "__main__":
    unittest.main()
