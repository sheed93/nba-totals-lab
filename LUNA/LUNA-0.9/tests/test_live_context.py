from __future__ import annotations

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import evaluate  # noqa: E402
import luna_index  # noqa: E402
import live_context as live  # noqa: E402

NOW = datetime(2026, 12, 30, 18, tzinfo=timezone.utc)
FEED = {"games": [{"id": "1", "date": "2026-12-31T00:00Z", "state": "pre", "homeCode": "DET", "awayCode": "NOP"}]}


def reports(status="Out", captured="2026-12-30T17:00:00+00:00"):
    home = live.canonical_code("DET")
    away = live.canonical_code("NOP")
    player = {"id": "7", "name": "Player-Name As Is", "status": status, "reported_at": "2026-12-29T10:00Z"}
    return [{"captured_at": captured, "team": home, "players": [player]},
            {"captured_at": captured, "team": away, "players": []}]


class LiveContextTests(unittest.TestCase):
    def test_package_is_valid_and_carries_no_number(self):
        document, changed = live.build(FEED, reports(), [], NOW)
        package = document["games"][0]
        self.assertEqual(len(package["signals"]), 1)
        self.assertEqual(package["influences"][0]["status"], "not_estimable")
        self.assertFalse(document["model_connected"])
        self.assertEqual(changed[0]["absences"][package["game"]["home_team_id"]], [["7", "Out"]])

    def test_snapshot_only_when_absences_change(self):
        _, first = live.build(FEED, reports(), [], NOW)
        _, same = live.build(FEED, reports(), first, NOW)
        _, moved = live.build(FEED, reports("Day-To-Day"), first, NOW)
        self.assertEqual(same, [])
        self.assertEqual(moved[0]["revision"], 2)

    def test_report_captured_after_cutoff_is_ignored(self):
        document, _ = live.build(FEED, reports(captured="2026-12-30T19:00:00+00:00"), [], NOW)
        self.assertEqual(document["games"], [])

    def test_started_game_is_ignored(self):
        document, _ = live.build(FEED, reports(), [], datetime(2026, 12, 31, 1, tzinfo=timezone.utc))
        self.assertEqual(document["games"], [])


class EvaluationTests(unittest.TestCase):
    def test_only_recent_regulars_listed_out_count(self):
        archive = {str(i): {"event": {"date": f"2026-12-{i:02d}T00:00Z"}} for i in range(1, 8)}
        minutes = {key: {"DET": {"7": [30.0, 0, "a"], "8": [10.0, 0, "b"]}} for key in archive}
        minutes["1"]["DET"]["9"] = [35.0, 0, "long absence"]
        row = {"tipoff": "2026-12-20T00:00:00Z", "absences": {"DET": [["7", "Out"], ["8", "Out"], ["9", "Out"]]}}
        self.assertEqual(evaluate.missing_minutes(row, archive, minutes), 30.0)

    def test_index_counts_confirmed_regulars_only(self):
        past = [{"7": [30.0, 18.0, "Star"], "8": [30.0, 12.0, "Doubt"], "9": [8.0, 4.0, "Bench"]}]
        view = luna_index.team_view("DET", [["7", "Out"], ["8", "Day-To-Day"], ["9", "Out"]], past)
        self.assertEqual((view["points"], view["other_listed"], view["uncertain"][0]["name"]), (18.0, 1, "Doubt"))
        study = {"per_point": -0.05, "margin_per_point": 0.08, "mean_points": 28.0, "games": 400}
        index = luna_index.game_index([view, view], study)
        self.assertEqual((index["level"], index["effect"], index["margin"], index["proven"]), ("Modérée", -0.4, 0.6, False))

    def test_the_next_luna_is_judged_on_the_first_games_required(self):
        def row(i, total, beside):
            return {"event_type": "settlement", "match_id": i, "actual_total": 220, "projected_total": total, "luna_1_1_total": beside}
        better = [row(i, 230 + i % 3, 225) for i in range(evaluate.REQUIRED)]
        self.assertEqual(evaluate.next_gain(better[:50])["status"], "waiting")
        self.assertEqual(evaluate.next_gain(better)["status"], "helps")
        late = [row(1000 + i, 225, 260) for i in range(400)]  # what comes later does not change the verdict
        self.assertEqual(evaluate.next_gain(better + late)["status"], "helps")
        self.assertEqual(evaluate.next_gain([row(1, 230, None)])["games"], 0)

    def test_gate_stays_closed_without_enough_games(self):
        games = [(str(i).zfill(4), i % 5 * 10.0, -(i % 5) * 3.0) for i in range(150)]
        report = evaluate.evaluate(games)
        self.assertEqual((report["gate"], report["games_scored"]), ("closed", 100))

    def test_gate_only_opens_for_human_review_on_a_proven_gain(self):
        games = [(str(i).zfill(4), i % 5 * 10.0, -(i % 5 - 2) * 3.0) for i in range(300)]
        self.assertEqual(evaluate.evaluate(games)["gate"], "eligible_for_human_review")
        noise = [(str(i).zfill(4), i % 5 * 10.0, (-1) ** i * 5.0) for i in range(300)]
        self.assertEqual(evaluate.evaluate(noise)["gate"], "closed")


if __name__ == "__main__":
    unittest.main()
