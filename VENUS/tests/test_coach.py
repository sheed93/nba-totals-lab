"""The Coach of VENUS and the bridge to JUPITER. Run: python -m unittest discover -s VENUS/tests"""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name) for name in ("VENUS", "engine", "JUPITER")]

from jupiter import teams  # noqa: E402
from vcoach import bridge, coach, learn  # noqa: E402

NOW = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
START = NOW + timedelta(hours=8)


def voice(**other):
    return {"home": "BOS", "away": "NYK", "total": 224.0, "memory": 224.0, "form": 224.0, "margin": 4.0, "luna": 0.0} | other


def item(line=220.5, bid=0.49, ask=0.5, group="total", subject="GAME", game="g1"):
    return {"group": group, "game_id": game, "subject_id": subject, "stat": "total" if group == "total" else "points", "name": "NYK-BOS", "team": "NYK", "opponent": "BOS",
            "tipoff": START.isoformat(), "line": line, "bid": bid, "ask": ask, "liquidity": 1000, "jupiter": 0.5}


def box(team, other, points, home, hours=0):
    return {"game_id": "g1", "team": team, "opponent": other, "is_home": home, "tipoff": (START + timedelta(hours=hours)).isoformat(), "stage": "REGULAR", "totals": {"points": points}}


class Decision(unittest.TestCase):
    learned = coach.experience([])

    def test_both_memories_must_agree_and_the_gap_stay_moderate(self):
        good = coach.judge(item(), voice(total=222.5, memory=222.5, form=222.5), self.learned)
        self.assertEqual((good["signal"], good["side"], good["weight"]), ("agree", "over", 0.6))
        self.assertGreater(good["edge"], 0)
        split = coach.judge(item(), voice(total=222.5, memory=224, form=218), self.learned)
        self.assertEqual((split["signal"], split["weight"]), ("apart", 0))
        self.assertLess(split["edge"], 0)
        self.assertEqual(coach.judge(item(), voice(total=226, memory=226, form=226), self.learned)["signal"], "far")

    def test_team_points_add_up_to_the_total(self):
        home, away = coach.split(224, 4)
        self.assertAlmostEqual(home + away, 224)
        self.assertGreater(home, away)
        told = voice()
        self.assertGreater(coach.chance(told, "total", "team", "BOS", 110.5), coach.chance(told, "total", "team", "NYK", 110.5))

    def test_one_choice_per_game_written_once(self):
        told = {"g1": voice(total=222.5, memory=222.5, form=222.5)}
        items = coach.read([item(), item(219.5, 0.5, 0.51), item(112.5, 0.45, 0.46, "team", "BOS")], told, self.learned)
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.assertEqual(coach.record(folder, items, NOW), {"CHOICE": 1, "SEEN": 2})
            before = {f.name: f.read_text() for f in folder.iterdir()}
            self.assertEqual(coach.record(folder, items, NOW + timedelta(hours=1)), {"CHOICE": 0, "SEEN": 0})
            self.assertEqual({f.name: f.read_text() for f in folder.iterdir()}, before)
            with self.assertRaises(ValueError):
                coach.record(folder, items, START)
            report = coach.report(folder, [], [box("BOS", "NYK", 120, True), box("NYK", "BOS", 110, False)], START + timedelta(hours=4))
            self.assertEqual([(l["result"], l["actual"]) for l in report["lines"]], [("WON", 230)] if report["lines"][0]["group"] == "total" else [("WON", 120)])
            self.assertEqual(report["score"]["won"], 1)

    def test_a_few_lucky_nights_hardly_move_the_weight(self):
        rows = [({"group": "total", "signal": "agree", "side": "over", "market": "0.5", "venus": "0.56", "game_id": str(i), "subject_id": "GAME", "stat": "total", "recorded_at": "1"}, True, 230) for i in range(10)]
        self.assertLess(coach.experience(rows)["total", "agree"]["weight"], 0.8)
        self.assertEqual(coach.experience(rows)["total", "apart"]["weight"], 0)


class Bridge(unittest.TestCase):
    def test_three_quarters_towards_venus_and_never_after_tip_off(self):
        row = {"event_type": "prediction", "match_id": "g1", "game_date": START.isoformat(), "captured_at": (NOW - timedelta(minutes=5)).isoformat(), "home": "BOS", "away": "NYK",
               "projected_total": 220, "memory_total": 220, "challenger_total": 220, "expected_margin": 0.155}
        rows = [{"kind": "team", "tipoff": START.isoformat(), "game_id": "g1", "model_version": teams.MODEL_VERSION, "team": t, "opponent": o, "points": p, "is_home": h}
                for t, o, p, h in (("BOS", "NYK", 118, 1), ("NYK", "BOS", 114, 0))]
        with tempfile.TemporaryDirectory() as data:
            data = Path(data)
            (data / "predictions_ledger.jsonl").write_text(json.dumps(row) + "\n")
            self.assertEqual(bridge.record(data, data, rows, NOW), 1)
            self.assertEqual(bridge.record(data, data, rows, NOW + timedelta(minutes=1)), 0)
            self.assertEqual(bridge.record(data, data, rows, START), 0)
            kept = bridge.load(data)[0]
            self.assertAlmostEqual(float(kept["bridge_home"]), 0.25 * 118 + 0.75 * 110, delta=0.02)
            told = bridge.report(data, [box("BOS", "NYK", 112, True), box("NYK", "BOS", 108, False)], START + timedelta(hours=4))
            self.assertEqual(told["games"], 1)
            self.assertLess(told["score"]["bridge"]["total"], told["score"]["jupiter"]["total"])


def finished(number, real, memory, form, luna=0.0):
    return {"game": str(number), "day": "2027-01-01", "tipoff": f"2027-01-01T00:00:{number:05d}", "score": [real, 0], "said": {"memory": memory, "form": form, "luna": luna}}


class Learning(unittest.TestCase):
    def test_nothing_changes_before_a_checkpoint_nor_without_the_seasons(self):
        rows = [finished(i, 230, 220, 240 + i % 3) for i in range(399)]  # more form is clearly better here
        good = {"more_form": -0.1}
        self.assertEqual(learn.choose(rows[:199], good), ("current", []))
        self.assertEqual(learn.choose(rows, {"more_form": 0.1})[0], "current")
        recipe, log = learn.choose(rows, good)
        self.assertEqual((recipe, [(d["games"], d["to"]) for d in log]), ("more_form", [(200, "more_form")]))

    def test_luck_is_not_enough(self):
        rows = [finished(i, 230 + (20 if i % 2 else -20), 228 + i % 5, 232 - i % 7) for i in range(200)]
        self.assertEqual(learn.choose(rows, {name: -1 for name in learn.RECIPES})[0], "current")

    def test_margin_of_error_moves_slowly(self):
        self.assertAlmostEqual(learn.deviation([]), coach.TOTAL_DEVIATION)
        few = learn.deviation([finished(i, 260, 220, 220) for i in range(10)])
        self.assertTrue(coach.TOTAL_DEVIATION < few < coach.TOTAL_DEVIATION + 1.5)

    def test_recipe_today_is_the_engine(self):
        self.assertAlmostEqual(learn.mix(223.63, 225.8, 0.12, "current"), 224.17, places=2)
        self.assertAlmostEqual(learn.mix(224, 224, 2, "no_luna"), 222.5)

    def test_forecasts_with_one_memory_do_not_count(self):
        self.assertEqual(learn.official([finished(1, 220, None, None), dict(finished(2, 220, 1, 1), said=None)]), [])


if __name__ == "__main__":
    unittest.main()
