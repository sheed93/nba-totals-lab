"""ORBIT must see what is broken, learn what is true, and not be fooled by luck.
Run: python -m unittest discover -s ORBIT/tests"""
import importlib.util
import json
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name) for name in ("ORBIT", "VENUS", "engine", "JUPITER")]

from orbit import health, lab, observe, stats  # noqa: E402

spec = importlib.util.spec_from_file_location("orbit_run", ROOT / "ORBIT" / "run.py")
orbit_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(orbit_run)
NOW = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)


def game(number, rng, truth="none"):
    """A game where JUPITER is off by 12 points and VENUS is as bad (none) or much closer (venus)."""
    real = [rng.gauss(112, 8), rng.gauss(110, 8)]
    off = 4 if truth == "venus" else 12
    said = [r + rng.gauss(0, off) for r in real]
    return {"game": str(number), "day": "2027-01-01", "home": "BOS", "away": "NYK", "real": tuple(real), "jupiter": tuple(r + rng.gauss(0, 12) for r in real), "players": [], "line": None, "over": None,
            "venus": {"total": sum(said), "margin": (said[0] - said[1] + 0.17) / 1.098, "luna": 0.0, "pace": 100}}


IDEA = {i.id: i for i in lab.IDEAS}


class Laboratory(unittest.TestCase):
    def test_a_real_lesson_is_proven_and_only_at_a_checkpoint(self):
        rng = random.Random(4)
        games = [game(i, rng, "venus") for i in range(200)]
        self.assertEqual(lab.verdict(IDEA["team_bridge"], games[:199])["status"], "WAITING")
        found = lab.verdict(IDEA["team_bridge"], games)
        self.assertEqual((found["status"], found["at"]), ("PROVEN", 200))
        self.assertEqual(lab.decision("SOLID", found), "DECIDE")
        self.assertEqual(lab.decision("NOTHING", found), "CHECK")

    def test_luck_is_almost_never_proven(self):
        """300 useless ideas on 200 games: the rule may be fooled about once in 400 tries on the good side."""
        fooled = 0
        for seed in range(300):
            rng = random.Random(seed)
            fooled += stats.gain({str(i): [rng.gauss(0, 5)] for i in range(200)}, lab.LEVEL, 400)["high"] < 0
        self.assertLessEqual(fooled, 4)

    def test_a_proof_is_not_taken_back_by_later_games(self):
        rng = random.Random(4)
        games = [game(i, rng, "venus") for i in range(200)] + [game(i, rng) for i in range(200, 410)]
        self.assertEqual(lab.verdict(IDEA["team_bridge"], games)["at"], 200)

    def test_the_past_needs_every_season(self):
        good, unsure, bad = ({"mean": m, "low": m - 1, "high": h} for m, h in ((-1, -0.2), (-1, 0.1), (0.1, 1)))
        self.assertEqual([lab.past(s) for s in ({"a": good, "b": good}, {"a": good, "b": unsure}, {"a": unsure, "b": unsure}, {"a": good, "b": bad}, {"a": good}, {})],
                         ["SOLID", "HINT", "NOTHING", "NOTHING", "HINT", "NOTHING"])

    def test_every_idea_reads_a_game_without_changing_it(self):
        one = game(1, random.Random(1))
        one["players"] = [{"team": "BOS", "points": 20.0, "blocks": 1.0, "average_blocks": 0.5, "real_points": 22, "real_blocks": 1}]
        before = json.dumps(one)
        for idea in lab.IDEAS:
            idea.measure(one)
        self.assertEqual(json.dumps(one), before)
        self.assertIsNone(lab.team_bridge(dict(one, jupiter=None)))


class Health(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        for file in ("market_feed.json", "luna_context.json", "venus/site/index.json", "jupiter/site/index.json", "jupiter/quality.json"):
            self.stamp(file, 1)
        self.line(-60)

    def stamp(self, file, hours):
        (self.data / file).parent.mkdir(parents=True, exist_ok=True)
        (self.data / file).write_text(json.dumps({"generated_at": (NOW - timedelta(hours=hours)).isoformat()}))

    def line(self, minutes, folder="venus"):
        (self.data / folder).mkdir(exist_ok=True)
        (self.data / folder / "coach_2027-01-01.csv").write_text(f"tipoff,recorded_at\n{NOW.isoformat()},{(NOW + timedelta(minutes=minutes)).isoformat()}\n")

    def status(self):
        return {name: found["status"] for name, found in health.check(self.data, NOW).items()}

    def test_each_project_is_judged_alone(self):
        self.assertEqual(self.status(), {"VENUS": "OK", "JUPITER": "OK", "LUNA": "OK"})
        (self.data / "jupiter/site/index.json").write_text("{broken")
        self.assertEqual(self.status(), {"VENUS": "OK", "JUPITER": "BROKEN", "LUNA": "OK"})
        (self.data / "venus/site/index.json").unlink()
        self.assertEqual(self.status(), {"VENUS": "BROKEN", "JUPITER": "BROKEN", "LUNA": "OK"})

    def test_late_then_silent(self):
        for hours, expected in ((2, "OK"), (5, "LATE"), (9, "BROKEN")):
            self.stamp("venus/site/index.json", hours)
            self.assertEqual(self.status()["VENUS"], expected)
        self.stamp("luna_context.json", 20)  # no absence moved for a day: not a failure
        self.assertEqual(self.status()["LUNA"], "OK")

    def test_a_line_written_after_tip_off_is_seen(self):
        self.line(1)
        found = health.check(self.data, NOW)["VENUS"]
        self.assertEqual(found["status"], "BROKEN")
        self.assertIn("après le début du match", found["problems"][0])

    def test_unreadable_results_stop_nobody_else(self):
        notes = observe.every(self.data, [game(i, random.Random(i)) for i in range(25)], {})
        self.assertEqual(notes["JUPITER"][0]["id"], "jupiter_unreadable")
        self.assertEqual(notes["VENUS"][0]["id"], "venus_drift")

    def test_a_sudden_fall_of_venus_is_noticed(self):
        rng = random.Random(2)
        good = [dict(g, venus=dict(g["venus"], total=sum(g["real"]) + 14)) for g in (game(i, rng) for i in range(20))]
        bad = [dict(g, venus=dict(g["venus"], total=sum(g["real"]) + 25)) for g in good]
        drift = lambda games: next(n for n in observe.venus(self.data, games, {}) if n["id"] == "venus_drift")["tone"]  # noqa: E731
        self.assertEqual((drift(good), drift(bad)), ("good", "bad"))

    def test_memory_only_grows_and_only_on_change(self):
        folder = self.data / "orbit"
        folder.mkdir()
        state = health.check(self.data, NOW)
        _, first = orbit_run.remember(folder, state, {}, [], NOW)
        kept = (folder / "memory.jsonl").read_text()
        _, second = orbit_run.remember(folder, state, {}, [], NOW)
        self.assertEqual((first, second, (folder / "memory.jsonl").read_text()), (3, 0, kept))
        state["LUNA"]["status"] = "LATE"
        memory, third = orbit_run.remember(folder, state, {}, [], NOW)
        self.assertEqual((third, memory[-1]["before"], memory[-1]["state"]), (1, "OK", "LATE"))
        self.assertTrue((folder / "memory.jsonl").read_text().startswith(kept))


if __name__ == "__main__":
    unittest.main()
