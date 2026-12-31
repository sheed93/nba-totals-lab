"""Who takes the place, and the count of uncertain players. Run: python -m unittest discover -s JUPITER/tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from jupiter import doubt, place  # noqa: E402
from test_jupiter import season  # noqa: E402


def row(player, before, after, listed=""):
    return {"id": player, "name": f"P{player}", "listed": listed, "average_minutes": before[0], "minutes": [before[0], after[0]], "average": [before[1]], "candidate": [after[1]]}


class Place(unittest.TestCase):
    def setUp(self):
        self.facts = season(12)
        self.lines = place.season_lines(self.facts)["BOS"]

    def adds_up(self, found):
        for key in ("minutes", "points"):
            a = found[key]
            self.assertAlmostEqual(a["usual"] - a["lost"] + a["taken"] + a["rest"], a["tonight"], places=6)

    def test_everything_adds_up(self):
        players = [row("1", (48, 20), (50, 23)), row("3", (48, 20), (44, 18)), row("4", (48, 20), (48.6, 21)), row("5", (30, 9), (40, 12), "Day-To-Day")]
        found = place.account(self.lines, {"2"}, players, 95.0)
        self.adds_up(found)
        self.assertEqual([p["id"] for p in found["out"]], ["2"])
        self.assertEqual([p["id"] for p in found["takers"]], ["1"])       # only clear gains, never an uncertain player
        self.assertEqual(found["maybe"], ["P5"])
        self.assertEqual(found["points"]["tonight"], 95.0)
        self.assertEqual(found["minutes"]["tonight"], found["minutes"]["usual"])

    def test_a_returning_player_is_named(self):
        games = sorted({f["game_id"] for f in self.facts})
        facts = [f for f in self.facts if f["player_id"] != "1" or f["game_id"] in games[:3]]
        found = place.account(place.season_lines(facts)["BOS"], {"2"}, [row("1", (48, 20), (40, 18)), row("3", (48, 20), (48, 20))], 100.0)
        self.adds_up(found)
        self.assertEqual([(p["id"], p["back"], p["gain"]) for p in found["takers"]], [("1", True, [28.0, 13.0])])

    def test_a_long_absence_weighs_little(self):
        games = sorted({f["game_id"] for f in self.facts})
        gone = [f for f in self.facts if f["player_id"] != "2" or f["game_id"] in games[:3]]
        lines = place.season_lines(gone)["BOS"]
        found = place.account(lines, {"2"}, [], 100.0)
        self.adds_up(found)
        self.assertEqual((found["out"][0]["games"], found["out"][0]["points"], found["out"][0]["brings"][1]), (3, 20.0, 5.0))

    def test_nobody_out_and_unknown_cases(self):
        self.assertEqual(place.account(self.lines, set(), [row("1", (48, 20), (50, 23))], 100.0)["takers"], [])
        self.assertIsNone(place.account(self.lines, {"2"}, [], None))
        self.assertIsNone(place.account(None, {"2"}, [], 100.0))


class Doubt(unittest.TestCase):
    def test_only_the_last_announcement_before_the_game_counts(self):
        facts = {("g", p): {"status": s, "seconds": m * 60} for p, s, m in (("1", "PLAYED", 30), ("2", "DID_NOT_PLAY", 0), ("3", "PLAYED", 5))}
        facts.update({("old", "2"): {"status": "PLAYED", "seconds": 1800}})
        games = {("g", "BOS"): {"tipoff": "2026-12-31T00:00:00+00:00"}}
        maybe = lambda p, word=None: {"id": p, "status": "Day-To-Day", **({"word": word} if word else {})}  # noqa: E731
        rows = [("2026-12-30T10:00:00+00:00", [{"id": "1", "status": "Out"}]), ("2026-12-30T20:00:00+00:00", [maybe("1", "probable"), maybe("2"), maybe("3")]),
                ("2026-12-31T02:00:00+00:00", [])]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "r.jsonl"
            file.write_text("".join(json.dumps({"captured_at": t, "team": "BOS", "players": p}) + "\n" for t, p in rows))
            counts = doubt.count(doubt.announcements(file), facts, games)
        self.assertEqual(counts, {"all": [2, 1], "probable": [1, 1]})     # player 3 hardly ever plays

    def test_verdict(self):
        self.assertEqual(doubt.report({})["status"], "WAITING")
        self.assertEqual(doubt.report({"all": [99, 90]})["status"], "WAITING")
        self.assertEqual(doubt.report({"all": [120, 90]})["status"], "CHANGE")
        self.assertEqual(doubt.report({"all": [120, 62]})["status"], "KEEP")


if __name__ == "__main__":
    unittest.main()
