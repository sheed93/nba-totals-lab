"""The five intuitions of COACH. Run: python -m unittest discover -s JUPITER/tests"""
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from jupiter import intuition  # noqa: E402

NOW = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)


def item(name, chance, cost, hours=5, game=None, stat="points"):
    return {"game_id": game or "g" + name, "subject_id": name, "group": "props", "stat": stat, "name": name, "team": "BOS", "opponent": "NYK",
            "tipoff": (NOW + timedelta(hours=hours)).isoformat(), "line": 10.5, "side": "over", "market": cost, "cost": cost, "edge": chance - cost}


def several(count=14, seed=3):
    rng = random.Random(seed)
    stats = ("points", "rebounds", "assists")
    return [item(f"p{i}", cost + rng.uniform(0.005, 0.06), cost, stat=stats[i % 3]) for i, cost in enumerate(rng.uniform(0.2, 0.85) for _ in range(count))]


def box(name, points, status="PLAYED"):
    at = (NOW + timedelta(hours=5)).isoformat()
    return {"game_id": "g" + name, "player_id": name, "status": status, "stats": {"points": points}, "ingested_at": at, "tipoff": at}


def score(name):
    at = (NOW + timedelta(hours=5)).isoformat()
    return [{"game_id": "g" + name, "team": team, "totals": {"points": 100}, "ingested_at": at, "tipoff": at} for team in ("BOS", "NYK")]


class Packs(unittest.TestCase):
    def test_shares_are_whole_and_add_up(self):
        self.assertEqual(intuition.share([1, 1, 1]), [34, 33, 33])
        self.assertEqual(intuition.share([90, 5, 5]), [50, 25, 25])
        self.assertEqual((intuition.share([9, 1]), intuition.share([7])), ([50, 50], [100]))
        self.assertIsNone(intuition.share([1000, 1000, 1]))

    def test_evening(self):
        told = intuition.evening([{"chance": 0.6, "cost": 0.5}, {"chance": 0.5, "cost": 0.5}], [50, 50])
        for key, value in {"mean": 10, "ahead": 0.3, "nothing": 0.2, "bad": -100, "good": 100}.items():
            self.assertAlmostEqual(told[key], value)

    def test_pool_keeps_positive_margins_and_the_limits_of_coach(self):
        same = [item(f"s{i}", 0.6, 0.5, game="one", stat=stat) for i, stat in enumerate(("points", "rebounds", "assists", "steals"))]
        found = intuition.pool(same + [item("s0", 0.55, 0.5, game="one"), item("bad", 0.4, 0.5), item("far", 0.97, 0.95)])
        self.assertEqual([p["name"] for p in found], ["s0", "s1", "s2"])

    def test_five_that_differ_and_keep_their_promise(self):
        for seed in range(12):
            found = {m["mood"]: m for m in intuition.propose(intuition.pool(several(seed=seed)))}
            self.assertEqual(tuple(found), intuition.MOODS)
            for mood in found.values():
                self.assertEqual(sum(p["share"] for p in mood["picks"]), 100)
                self.assertTrue(1 <= len(mood["picks"]) <= intuition.MAX_BETS)
                self.assertLessEqual(max(p["share"] for p in mood["picks"]), 50)
                self.assertGreater(mood["mean"], 0)
            shares = [{p["name"]: p["share"] for p in m["picks"]} for m in found.values()]
            self.assertTrue(all(intuition.apart(a, b) >= intuition.APART for i, a in enumerate(shares) for b in shares[:i]))
            self.assertGreater(found["calm"]["bad"], found["bold"]["bad"])
            self.assertGreater(found["bold"]["good"], found["calm"]["good"])

    def test_nothing_is_invented_with_few_picks(self):
        self.assertEqual(intuition.propose([]), [])
        one = intuition.propose(intuition.pool([item("a", 0.6, 0.5)]))
        self.assertEqual([(m["mood"], m["picks"][0]["share"]) for m in one], [("balanced", 100)])
        self.assertLess(len(intuition.propose(intuition.pool(several(2)))), 5)


class Record(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())

    def speak(self, items, at=NOW, known=()):
        return intuition.speak(self.folder, items, known, at)

    def test_written_before_the_first_game_and_only_when_it_moves(self):
        items = several()
        live, written = self.speak(items)
        self.assertEqual((live["live"][0]["day"], len(live["live"][0]["moods"])), ("2026-12-01", 5))
        self.assertGreater(written, 0)
        self.assertEqual(self.speak(items, NOW + timedelta(minutes=30))[1], 0)
        before = (self.folder / "intuitions_2026-12.csv").read_text()
        self.assertGreater(self.speak(items[:6], NOW + timedelta(hours=1))[1], 0)
        self.assertTrue((self.folder / "intuitions_2026-12.csv").read_text().startswith(before))
        # A game of the night has started: still shown, no longer written.
        begun = {"tipoff": (NOW + timedelta(hours=2)).isoformat()}
        live, written = self.speak(items[:4], NOW + timedelta(hours=3), [begun])
        self.assertEqual((written, live["live"][0]["open"]), (0, False))
        self.assertEqual(self.speak(items, NOW + timedelta(hours=6))[0]["live"], [])

    def test_judged_with_a_cancelled_bet_and_a_missing_game(self):
        items = [item(n, 0.6, 0.5) for n in "abc"]
        self.speak(items)
        later = NOW + timedelta(days=1)
        players, teams = [box("a", 20), box("b", 5)], score("a") + score("b")
        told = intuition.report(self.folder, players, teams, later)
        self.assertIsNone(told["nights"][0]["moods"]["balanced"]["gain"])
        self.assertIsNone(told["score"]["balanced"])
        told = intuition.report(self.folder, players + [box("c", 0, "DNP")], teams + score("c"), later)
        night = told["nights"][0]["moods"]["balanced"]
        share = {p["name"]: p["share"] for p in night["picks"]}
        self.assertEqual({p["name"]: p["result"] for p in night["picks"]}, {"a": "WON", "b": "LOST", "c": "VOID"})
        self.assertAlmostEqual(night["gain"], share["a"] - share["b"])
        self.assertEqual((told["score"]["balanced"]["nights"], night["won"], night["bets"]), (1, 1, 2))
        self.assertEqual(told["checkpoints"]["balanced"]["50"], {"status": "WAITING", "left": 49})
        # A postponed game gives its share back after three days.
        self.assertIsNotNone(intuition.report(self.folder, players, teams, NOW + timedelta(days=5))["nights"][0]["moods"]["balanced"]["gain"])


if __name__ == "__main__":
    unittest.main()
