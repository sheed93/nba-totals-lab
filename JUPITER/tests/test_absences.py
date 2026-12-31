"""Absences and returns. Run: python -m unittest discover -s JUPITER/tests"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from jupiter import absences as A  # noqa: E402
from test_jupiter import season  # noqa: E402


def without(facts, player, games):
    return [f for f in facts if not (f["player_id"] == player and f["game_id"] in games)]


class Absences(unittest.TestCase):
    def setUp(self):
        self.facts = sorted(season(12), key=lambda f: f["tipoff"])  # five players per team, 48 minutes each

    def test_chance_to_play(self):
        chance = lambda status, back=None: A.chance_to_play({"status": status, "return_date": back}, "2026-12-31")  # noqa: E731
        self.assertEqual((chance("Out"), chance("Out", "2027-01-02")), (0.0, 0.0))
        self.assertEqual((chance("Out", "2026-12-31"), chance("Day-To-Day", "2027-01-05")), (A.DOUBTFUL, A.DOUBTFUL))
        self.assertIsNone(A.chance_to_play(None, "2026-12-31"))
        self.assertIsNone(chance("Active"))

    def test_nobody_missing_changes_nothing(self):
        minutes, stats = A.Rotation(self.facts).shift("1", "BOS", {})
        self.assertAlmostEqual(minutes, 0)
        self.assertAlmostEqual(stats["points"], 0)

    def test_announced_absence_frees_minutes_for_his_team_only(self):
        rotation = A.Rotation(self.facts)
        minutes, stats = rotation.shift("1", "BOS", {"2": 0.0})
        self.assertAlmostEqual(minutes, 48)
        self.assertAlmostEqual(stats["points"], 20)
        self.assertAlmostEqual(rotation.shift("1", "BOS", {"2": A.DOUBTFUL})[0], 24)
        self.assertAlmostEqual(rotation.shift("11", "NYK", {"2": 0.0})[0], 0)

    def test_long_absence_is_already_in_recent_games_and_return_takes_minutes_back(self):
        last = {str(1000 + g) for g in range(4, 12)}
        rotation = A.Rotation(without(self.facts, "2", last))
        self.assertLess(rotation.shift("1", "BOS", {"2": 0.0})[0], 13)
        self.assertLess(rotation.shift("1", "BOS", {})[0], -35)
        self.assertEqual((rotation.missed("2", "BOS"), rotation.missed("1", "BOS")), (8, 0))

    def test_traded_teammate_is_forgotten(self):
        moved = [dict(f, game_id="2000", tipoff="2026-11-20T00:00:00+00:00", team="NYK", opponent="BOS")
                 for f in self.facts if f["player_id"] == "2" and f["game_id"] == "1000"]
        self.assertNotIn("2", A.Rotation(self.facts + moved).teammates("BOS"))

    def test_adjustment(self):
        base = {"minutes": 30.0, "model_version": "x", "means": {"points": 15.0, "rebounds": 6.0}}
        calm = A.adjust(base, 30, 0, {"points": 0, "rebounds": 0}, 0)
        busy = A.adjust(base, 30, 60, {"points": 40, "rebounds": 15}, 0)
        back = A.adjust(base, 30, 0, {"points": 0, "rebounds": 0}, 8)
        self.assertEqual(busy["model_version"], A.MODEL_VERSION)
        self.assertAlmostEqual(calm["minutes"], 30, delta=0.5)
        self.assertTrue(1 < busy["minutes"] - calm["minutes"] < 4)
        self.assertTrue(-6 < back["minutes"] - calm["minutes"] < -3)
        self.assertGreater(busy["means"]["points"] / busy["minutes"], 0.5)      # more shots to take
        self.assertAlmostEqual(busy["means"]["rebounds"] / busy["minutes"], 0.2)  # no such effect shown
        self.assertEqual(base["minutes"], 30.0)
        self.assertLessEqual(A.adjust(dict(base, minutes=43.0), 43, 400, {"points": 0, "rebounds": 0}, 0)["minutes"], A.MAX_MINUTES)


class Replacements(unittest.TestCase):
    """Engine 5.0: who takes the place."""

    def setUp(self):
        self.facts = sorted(season(20), key=lambda f: f["tipoff"])

    def test_nobody_missing_changes_nothing(self):
        same, personal, started = A.Rotation(self.facts).details("1", "BOS", {})
        self.assertAlmostEqual(same, 0)
        self.assertAlmostEqual(personal, 0)
        self.assertTrue(0 <= started <= 1)

    def test_a_player_who_plays_alike_frees_more_room(self):
        def big(fact):  # Player 2 becomes an inside player.
            return dict(fact, stats=dict(fact["stats"], rebounds=20.0, blocks=5.0, assists=0.0)) if fact["player_id"] == "2" else fact
        alike = A.Rotation(self.facts).details("1", "BOS", {"2": 0.0})[0]
        other = A.Rotation([big(f) for f in self.facts]).details("1", "BOS", {"2": 0.0})[0]
        self.assertGreater(alike, 5 * other)

    def test_his_own_history_without_the_absent_counts_little_by_little(self):
        def history(gone):
            kept = without(self.facts, "2", gone)
            return A.Rotation([dict(f, seconds=f["seconds"] // 2) if f["player_id"] == "1" and f["game_id"] not in gone else f for f in kept])
        few, many = (history({str(1000 + g) for g in games}).details("1", "BOS", {"2": 0.0})[1] for games in ((3,), (1, 3, 5, 7, 9)))
        self.assertTrue(0 < few < many)
        self.assertEqual(A.Rotation(self.facts).details("1", "BOS", {"2": 0.0})[1], 0)  # never seen without him

    def test_forecast(self):
        base = {"minutes": 14.0, "model_version": "x", "means": {"points": 6.0, "rebounds": 3.0}}
        nothing = {"points": 0, "rebounds": 0}
        calm, helped = A.replace(base, 14, 30, nothing, 0, (0, 0, 0)), A.replace(base, 14, 30, nothing, 0, (30, 5, 0))
        self.assertEqual(helped["model_version"], A.NEXT_VERSION)
        self.assertGreater(helped["minutes"], calm["minutes"] + 2)
        self.assertAlmostEqual(helped["means"]["points"] / helped["minutes"], 6 / 14)
        self.assertLessEqual(A.replace(dict(base, minutes=43.0), 43, 400, nothing, 0, (400, 50, 1))["minutes"], A.MAX_MINUTES)
        self.assertGreaterEqual(A.replace(dict(base, minutes=1.0), 10, -400, nothing, 9, (-400, -50, 0))["minutes"], 0)


if __name__ == "__main__":
    unittest.main()
