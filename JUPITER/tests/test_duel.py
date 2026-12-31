"""NEPTUNE, JUPITER and DUO on the same games. Run: python -m unittest discover -s JUPITER/tests"""
import json
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from jupiter import duel, ledger  # noqa: E402
from jupiter.espn import make_team  # noqa: E402
from jupiter.stats import team_games  # noqa: E402
from test_ledger import GAME, NOW, history, result  # noqa: E402

TIPOFF = NOW + timedelta(hours=4)


def neptune(total, margin, moment, line=220.5, game="9000", home="BOS", away="NYK"):
    return json.dumps({"event_type": "prediction", "match_id": game, "captured_at": moment.isoformat(), "game_date": TIPOFF.isoformat(), "home": home, "away": away,
                       "projected_total": total, "expected_margin": margin, "expected_pace": 98.0, "market_line": line, "entry_price_over": 0.5}) + "\n"


class Duel(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.data = Path(self.temp.name)
        self.folder = self.data / "jupiter"
        self.folder.mkdir()
        self.facts = history()
        self.teams = [make_team(game_id=b["game_id"], tipoff=b["tipoff"], stage="REGULAR", team=b["team"], opponent=b["opponent"], is_home=b["is_home"],
                                totals=b["totals"], source="t", ingested_at="2026-11-05T12:00:00Z") for b in team_games(self.facts).values()]
        self.rows = ledger.forecast(self.facts, [dict(GAME, tipoff=TIPOFF.isoformat())], {}, NOW)

    def tearDown(self):
        self.temp.cleanup()

    def say(self, *lines):
        (self.data / "predictions_ledger.jsonl").write_text("".join(lines), encoding="utf-8")

    def record(self, now=NOW):
        return duel.record(self.folder, self.data, self.rows, self.teams, now)

    def test_the_mix_stays_between_both(self):
        total, margin = duel.mix((220.0, -4.0), (230.0, 6.0))
        self.assertAlmostEqual(total, 225.0)
        self.assertAlmostEqual(margin, 2.5)
        self.assertEqual(duel.home_wins(0), 0.5)
        self.assertGreater(duel.home_wins(5), 0.6)

    def test_append_only_and_before_tipoff(self):
        self.say(neptune(219, 2, NOW - timedelta(hours=1)))
        self.assertEqual((self.record(), self.record(NOW + timedelta(minutes=30))), (1, 0))
        first = next(self.folder.glob("duo_*.csv")).read_text()
        self.say(neptune(219, 2, NOW - timedelta(hours=1)), neptune(224, 3, NOW + timedelta(minutes=50)))
        self.assertEqual(self.record(NOW + timedelta(hours=1)), 1)
        self.assertTrue(next(self.folder.glob("duo_*.csv")).read_text().startswith(first))
        with self.assertRaises(ValueError):
            self.record(TIPOFF)

    def test_silent_when_one_voice_is_missing_or_speaks_of_another_game(self):
        self.assertEqual(self.record(), 0)
        self.say(neptune(219, 2, NOW, home="NYK", away="BOS"))
        self.assertEqual(self.record(), 0)
        self.say(neptune(219, 2, NOW + timedelta(hours=1)))  # not said yet at that moment
        self.assertEqual(self.record(), 0)

    def test_the_night_is_judged_on_what_was_said_before(self):
        ledger.record(self.folder, self.rows, NOW)
        self.say(neptune(219, -2, NOW), neptune(300, 40, TIPOFF + timedelta(minutes=5)))
        new, new_teams = result(tipoff=TIPOFF)
        later = NOW + timedelta(hours=14)

        def told():
            before = {f: f.read_bytes() for f in self.data.rglob("*") if f.is_file()}
            out = duel.build(self.folder, self.data, self.facts + new, self.teams + new_teams, later)
            self.assertEqual({f: f.read_bytes() for f in self.data.rglob("*") if f.is_file()}, before)
            return out

        after = told()
        game = after["nights"][0]["games"][0]
        self.assertEqual((game["neptune"], game["recorded"], game["market"]), ([219, -2], False, 220.5))
        self.assertEqual(after["verdict"]["games"], 0)  # never counted when computed afterwards
        self.record()
        self.assertEqual(len(duel.build(self.folder, self.data, self.facts, self.teams, NOW)["coming"]), 1)
        after = told()
        game = after["nights"][0]["games"][0]
        self.assertTrue(game["recorded"])
        self.assertAlmostEqual(game["duo"][0], (game["neptune"][0] + game["jupiter"][0]) / 2, delta=0.11)
        self.assertEqual((after["verdict"]["games"], after["verdict"]["checkpoints"]["200"], after["coming"]), (1, "WAITING", []))
        self.assertEqual(after["nights"][0]["score"]["neptune"]["winners"], int(game["real"][1] <= 0))

    def test_gap_adds_up(self):
        gap = duel._gap((220, 98.0), (230, 101.0))
        self.assertAlmostEqual(gap["pace"] + gap["efficiency"], 10, delta=0.11)
        self.assertGreater(gap["pace"], gap["efficiency"])
        self.assertIsNone(duel._gap((220, None), (230, 101.0)))

    def test_verdict_needs_both_rivals_beaten(self):
        def games(margin_of_jupiter):
            return [{"id": str(i), "tipoff": f"{i:04d}", "real": (220 + i % 7, 4), "duo": (221 + i % 7, 5), "neptune": (225 + i % 5, 9 + i % 3), "jupiter": (226 + i % 5, margin_of_jupiter)}
                    for i in range(200)]
        self.assertEqual(duel._verdict(games(12))["checkpoints"], {"200": "BETTER: total, margin", "400": "WAITING"})
        self.assertEqual(duel._verdict(games(4))["checkpoints"]["200"], "BETTER: total")
        self.assertEqual(duel._verdict(games(12)[:199])["checkpoints"]["200"], "WAITING")


if __name__ == "__main__":
    unittest.main()
