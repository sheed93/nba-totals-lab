"""The common journal. Run: python -m unittest discover -s JUPITER/tests"""
import json
import random
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from jupiter import coach, journal, ledger, replay, store  # noqa: E402
from jupiter.espn import make_team  # noqa: E402
from jupiter.stats import team_games  # noqa: E402
from test_ledger import GAME, NOW, history, result  # noqa: E402
from test_coach import item  # noqa: E402

TIPOFF = NOW + timedelta(hours=4)
SEEN = {"pace": 101.0, "shots": 0.9, "three_share": 0.45, "three_accuracy": 0.42, "two_accuracy": 0.5, "free_throw_points": 0.2}
USUAL = {"pace": 99.0, "shots": 0.88, "three_share": 0.4, "three_accuracy": 0.36, "two_accuracy": 0.55, "free_throw_points": 0.17}


class Autopsy(unittest.TestCase):
    def test_causes_add_up_exactly(self):
        parts = journal.split(USUAL, SEEN)
        self.assertAlmostEqual(sum(parts.values()), journal.rebuild(SEEN) - journal.rebuild(USUAL))
        self.assertTrue(parts["three_accuracy"] > 0 > parts["two_accuracy"])
        only_pace = journal.split(USUAL, dict(USUAL, pace=103.0))
        self.assertEqual({name for name, value in only_pace.items() if abs(value) > 1e-9}, {"pace"})
        study = {"base": journal.rebuild(USUAL), "parts": parts, "overtime": 6.0}
        result_points = journal.rebuild(SEEN) + 6
        self.assertAlmostEqual(sum(journal.causes(study, result_points, 108.0).values()), result_points - 108, delta=0.4)

    def test_a_season_of_coherent_boxes(self):
        rng, rows, facts = random.Random(5), {}, {}
        for day in range(14):
            for home, away in (("BOS", "NYK"), ("MIA", "CHI")):
                for own, rival, extra in ((home, away, 1), (away, home, 0)):
                    game, made, threes, free = f"{day}{home}", rng.randint(36, 46), rng.randint(8, 18), rng.randint(10, 25)
                    totals = {"field_goals_attempted": 88, "three_pointers_attempted": 36, "field_goals_made": made, "three_pointers_made": threes,
                              "free_throws_made": free, "free_throws_attempted": 26, "offensive_rebounds": 10, "turnovers": 13, "points": 2 * made + threes + free}
                    rows[game, own] = {"game_id": game, "team": own, "opponent": rival, "stage": "REGULAR", "tipoff": (NOW + timedelta(days=day)).isoformat(), "totals": totals}
                    minutes = 265 if day == 13 else 240  # the last one goes to overtime
                    facts[game, own] = {"game_id": game, "team": own, "status": "PLAYED", "seconds": minutes * 60}
        found = journal.autopsies(facts, rows)
        self.assertEqual({game for game, _ in found}, {f"{day}{home}" for day in range(10, 14) for home in ("BOS", "MIA")})
        for (game, team), study in found.items():
            points = rows[game, team]["totals"]["points"]
            self.assertAlmostEqual(sum(journal.causes(study, points, 110).values()), points - 110, delta=0.4)
            self.assertEqual((study["periods"], study["overtime"] > 0), (1, True) if game.startswith("13") else (0, False))
        rows["12BOS", "BOS"]["totals"]["points"] += 5
        self.assertNotIn(("12BOS", "BOS"), journal.autopsies(facts, rows))

    def test_player(self):
        stats = {"field_goals_attempted": 20, "three_pointers_attempted": 5, "free_throws_attempted": 4, "field_goals_made": 12, "three_pointers_made": 3,
                 "free_throws_made": 4, "points": 31}
        usual = dict(stats, field_goals_made=9, three_pointers_made=2, free_throws_made=3, points=23)
        parts = journal.player_causes({"seconds": 40 * 60, "stats": stats}, {"minutes": "32", "points": "20"}, [{"stats": usual}])
        self.assertAlmostEqual(sum(parts.values()), 31 - 20, delta=0.2)
        self.assertEqual(parts["minutes"], 5.0)
        self.assertGreater(parts["shooting"], 0)

    def test_repeating_errors_are_told_from_luck(self):
        rng, lines = random.Random(4), []
        for day in range(60):
            for team in range(6):
                parts = dict.fromkeys(journal.CAUSES, 0.0) | {"threes": rng.gauss(0, 8), "pace": rng.gauss(4 if team < 3 else -4, 2)}
                lines.append((f"{day:03d}", team, parts))
        view = journal.season_view(lines)["causes"]
        self.assertGreater(view["pace"]["repeats"][1], 0.5)
        self.assertLess(view["threes"]["repeats"][1], 0.05)
        self.assertAlmostEqual(sum(cause["share"] for cause in view.values()), 1, delta=0.01)
        self.assertIsNone(journal.season_view(lines[:50]))


class Journal(unittest.TestCase):
    def test_it_reads_everyone_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as name:
            data = Path(name)
            folder = data / "jupiter"
            facts = history()
            teams = [make_team(game_id=b["game_id"], tipoff=b["tipoff"], stage="REGULAR", team=b["team"], opponent=b["opponent"], is_home=b["is_home"],
                               totals=b["totals"], source="t", ingested_at="2026-11-05T12:00:00Z") for b in team_games(facts).values()]
            folder.mkdir()
            replay.update(folder, facts, 2027, set())
            rows = ledger.forecast(facts, [dict(GAME, tipoff=TIPOFF.isoformat())], {}, NOW)
            ledger.record(folder, rows, NOW)
            start = coach.experience([])
            coach.record(folder, [coach.judge(dict(item(game="9000", who="1", stat="points") | {"name": "p1"}, tipoff=TIPOFF.isoformat()), start)], NOW)
            (data / "predictions_ledger.jsonl").write_text(json.dumps({"event_type": "settlement", "match_id": "9000", "projected_total": 221.5}) + "\n")
            (data / "market_history.json").write_text(json.dumps({"markets": [
                {"away": "NYK", "home": "BOS", "date": journal._day(TIPOFF).isoformat(), "line": line, "over_price": price} for line, price in ((220.5, 0.5), (230.5, 0.36))]}))
            new, new_teams = result(tipoff=TIPOFF, absent=(2,))
            before = {f: f.read_bytes() for f in data.rglob("*") if f.is_file()}
            told = journal.build(folder, data, facts + new, teams + new_teams, 2027, NOW + timedelta(hours=14))
            self.assertEqual({f: f.read_bytes() for f in data.rglob("*") if f.is_file()}, before)
        game = told["games"][0]
        self.assertEqual((game["id"], game["live"], game["score"], game["voices"]["neptune"], game["voices"]["market"]), ("9000", True, [104, 130], 221.5, 220.5))
        self.assertEqual([(late[0], late[2]) for late in game["late"]], [("P2", "NOT_LISTED")])
        self.assertEqual((game["coach"][0][0], game["coach"][0][4], game["wrong"]), ("p1", True, []))
        self.assertEqual(game["causes"], {})  # this box score contradicts itself: never explained
        self.assertEqual(told["scores"]["neptune"]["games"], 1)
        self.assertEqual(sum(told["intake"]["jupiter"].values()), len(rows))
        self.assertEqual(sum(told["intake"]["coach"].values()), 2)


if __name__ == "__main__":
    unittest.main()
