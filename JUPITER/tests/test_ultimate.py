"""The ultimate intuition. Run: python -m unittest discover -s JUPITER/tests"""
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from jupiter import intuition, ultimate  # noqa: E402
from test_intuition import NOW, box, item, score  # noqa: E402


class Ultimate(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())

    def run_at(self, minutes, items, known=()):
        live, written = ultimate.speak(self.folder, items, known, NOW + timedelta(minutes=minutes))
        return live[0] if live else None, written

    def names(self, night):
        return {p["name"] for p in night["picks"]}

    def test_waits_for_two_hours_then_keeps_what_comes_back(self):
        steady, flash = item("a", 0.6, 0.5), item("b", 0.7, 0.5)
        gone = dict(flash, edge=-0.01)
        for minutes in (0, 30, 60):
            self.assertEqual(self.run_at(minutes, [steady, gone])[0]["picks"], [])
        night, written = self.run_at(90, [steady, flash])
        self.assertEqual((self.names(night), written, night["slots"], night["open"]), ({"a"}, 1, 4, True))
        self.assertEqual((night["picks"][0]["seen"], night["picks"][0]["slots"], night["picks"][0]["share"]), (4, 4, 100))
        # The favourite of the day is dropped as soon as the last price is bad, and the former version is taken back.
        night, written = self.run_at(120, [dict(steady, edge=-0.01), gone])
        self.assertEqual((night["picks"], written), ([], 1))
        self.assertEqual(ultimate.report(self.folder, [], [], NOW + timedelta(days=1))["nights"], [])
        self.assertEqual(self.run_at(150, [dict(steady, edge=-0.01), gone])[1], 0)

    def test_passes_of_the_same_half_hour_count_once_and_a_moved_line_is_the_same_pick(self):
        for minutes in range(0, 29, 4):
            night, _ = self.run_at(minutes, [item("a", 0.6, 0.5)])
        self.assertEqual((night["slots"], night["picks"]), (1, []))
        for minutes in (30, 60, 90):
            night, _ = self.run_at(minutes, [dict(item("a", 0.6, 0.5), line=11.5)])
        self.assertEqual([(p["seen"], p["slots"], p["line"]) for p in night["picks"]], [(4, 4, 11.5)])

    def test_a_game_that_opens_late_is_counted_from_its_opening(self):
        first, late = item("a", 0.6, 0.5), item("z", 0.6, 0.5)
        for minutes in range(0, 120, 30):
            self.run_at(minutes, [first])
        for minutes in range(120, 240, 30):
            night, _ = self.run_at(minutes, [first, late])
        self.assertEqual({p["name"]: (p["seen"], p["slots"]) for p in night["picks"]}, {"a": (8, 8), "z": (4, 4)})

    def test_shares(self):
        many = [item(f"p{i}", 0.52 + i / 100, 0.5, stat=("points", "rebounds")[i % 2]) for i in range(9)]
        for minutes in (0, 30, 60, 90):
            night, _ = self.run_at(minutes, many)
        self.assertEqual((len(night["picks"]), sum(p["share"] for p in night["picks"])), (ultimate.MAX_PICKS, 100))
        self.assertEqual(self.names(night), {"p4", "p5", "p6", "p7", "p8"})

    def test_frozen_at_the_first_game_and_judged_like_the_others(self):
        items = [item("a", 0.6, 0.5), item("b", 0.6, 0.5)]
        for minutes in (0, 30, 60, 90):
            before, _ = self.run_at(minutes, items)
        files = {f.name: f.read_text() for f in self.folder.iterdir()}
        begun = {"tipoff": (NOW + timedelta(minutes=100)).isoformat()}
        after, written = self.run_at(120, [item("c", 0.8, 0.5)], [begun])
        self.assertEqual((after["picks"], after["open"], written), (before["picks"], False, 0))
        self.assertEqual({f.name: f.read_text() for f in self.folder.iterdir()}, files)
        told = ultimate.report(self.folder, [box("a", 20), box("b", 5)], score("a") + score("b"), NOW + timedelta(days=1))
        self.assertEqual((told["nights"][0]["moods"]["ultimate"]["gain"], told["score"]["ultimate"]["nights"]), (0.0, 1))
        self.assertEqual(told["checkpoints"]["ultimate"]["50"]["left"], 49)

    def test_the_five_others_do_not_see_it(self):
        items = [item(n, 0.6, 0.5) for n in "abc"]
        alone = intuition.speak(self.folder, items, [], NOW)[0]
        for minutes in (0, 30, 60, 90):
            self.run_at(minutes, items)
        self.assertEqual(intuition.propose(intuition.pool(items)), alone["live"][0]["moods"])
        self.assertEqual(set(intuition.report(self.folder, [], [], NOW)["nights"][0]["moods"]), {m["mood"] for m in alone["live"][0]["moods"]})


if __name__ == "__main__":
    unittest.main()
