"""VENUS 2.0 and LUNA 1.0: memory, opponents, luck, absences, and a safe return to VENUS 1.2."""
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "LUNA" / "LUNA-1.0"), str(ROOT / "JUPITER")]

import influence  # noqa: E402
import lens  # noqa: E402
import quant_pipeline as qp  # noqa: E402
import venus  # noqa: E402
from jupiter import absences  # noqa: E402

START = date(2026, 11, 1)
TEAMS = ("ATL", "BOS", "CHI", "DEN")


def line(day, team, rival, home, scored=110.0, pace=100.0, fair=110.0):
    return {"game": f"{day}{min(team, rival)}", "day": START + timedelta(days=day), "team": team, "rival": rival, "home": home, "points": scored * pace / 100,
            "pace": pace, "scored": scored, "fair": fair, "overtimes": 0}


def season(days=30, boost=None):
    rows = []
    for day in range(days):
        pairs = [(TEAMS[0], TEAMS[1 + day % 3]), tuple(t for t in TEAMS[1:] if t != TEAMS[1 + day % 3])]
        for home, away in pairs:
            for team, rival, at_home in ((home, away, True), (away, home, False)):
                points = 110.0 + (boost(day, team, rival) if boost else 0)
                rows.append(line(day, team, rival, at_home, points, fair=points))
    return rows


def facts(days=20, absent=(), blocks=3.0):
    out = []
    for day in range(days):
        for player, points, swats in (("scorer", 30, 0), ("tower", 6, blocks), ("bench", 10, 0)):
            if (player, day) in absent:
                continue
            out.append({"game_id": str(day), "team": "ATL", "player_id": player, "player_name": player.title(), "status": "PLAYED", "stage": "REGULAR", "seconds": 1800,
                        "tipoff": datetime(2026, 11, 1, 23, tzinfo=timezone.utc).isoformat() if day == 0 else (datetime(2026, 11, 1, 23, tzinfo=timezone.utc) + timedelta(days=day)).isoformat(),
                        "stats": {"points": points, "blocks": swats, "rebounds": 5, "assists": 2, "three_pointers_made": 1, "steals": 1, "turnovers": 1}})
    return out


class MemoryTests(unittest.TestCase):
    def rate(self, rows, days=40):
        return venus.ratings(rows, START + timedelta(days=30), days, "scored")

    def test_recent_games_weigh_more_and_old_ones_never_vanish(self):
        late = self.rate(season(boost=lambda d, t, r: 12 if t == "BOS" and d >= 20 else 0), 10)["attack"]["BOS"]
        early = self.rate(season(boost=lambda d, t, r: 12 if t == "BOS" and d < 10 else 0), 10)["attack"]["BOS"]
        self.assertGreater(late, 3 * early)
        self.assertGreater(early, 0)

    def test_a_weak_defence_is_not_credited_to_the_attack_that_met_it(self):
        found = self.rate(season(boost=lambda d, t, r: 10 if r == "CHI" else 0))
        self.assertGreater(found["defence"]["CHI"], 5)
        self.assertLess(max(abs(found["attack"][t]) for t in TEAMS), 3)

    def test_last_season_is_only_the_starting_point(self):
        start = {"home": 2.0, "attack": {"BOS": 8.0}, "defence": {}}
        few, many = (venus.ratings(season(n), START + timedelta(days=n), 40, "scored", start)["attack"]["BOS"] for n in (3, 30))
        self.assertGreater(few, many)
        self.assertGreater(many, 0)

    def test_three_point_luck_is_removed(self):
        def rows(made):
            stats = {"field_goals_attempted": 90, "three_pointers_attempted": 40, "field_goals_made": 30 + made, "three_pointers_made": made, "free_throws_made": 15,
                     "free_throws_attempted": 20, "offensive_rebounds": 10, "turnovers": 12, "points": 75 + 3 * made}
            return {("g", t): {"stage": "REGULAR", "tipoff": "2026-11-05T00:00Z", "team": t, "opponent": o, "is_home": t == "BOS", "totals": stats} for t, o in (("BOS", "NYK"), ("NYK", "BOS"))}
        cold, hot = (venus.lines_of(rows(made), {}, 0.36)[0] for made in (8, 20))
        self.assertAlmostEqual(cold["fair"], hot["fair"])
        self.assertLess(cold["scored"], hot["scored"])

    def test_nothing_from_tonight_or_later_is_used(self):
        rows, tonight = season(40), START + timedelta(days=30)
        memory = venus.Memory(rows, {}, facts(40), tonight)
        self.assertTrue(all(row["day"] < tonight for row in memory.lines))
        same = venus.Memory([r for r in rows if r["day"] < tonight], {}, facts(30), tonight)
        self.assertEqual(memory.forecast("ATL", "BOS", {})["memory_total"], same.forecast("ATL", "BOS", {})["memory_total"])
        self.assertAlmostEqual(memory.forecast("ATL", "BOS", {})["memory_total"], 220, delta=1)
        self.assertIsNone(memory.forecast("ATL", "XXX", {}))
        self.assertFalse(venus.Memory(rows[:20], {}, [], tonight).ready)

    def test_overtime_is_rare(self):
        self.assertLess(venus.overtime_chance(12), venus.overtime_chance(1))
        self.assertTrue(all(0.03 < venus.overtime_chance(m) < 0.08 for m in range(30)))


class LensTests(unittest.TestCase):
    def view(self, chances, absent=()):
        return lens.Lens(absences.Rotation(facts(absent=absent))).game("ATL", "BOS", chances)

    def test_a_scorer_and_a_shot_blocker_pull_in_opposite_ways(self):
        self.assertLess(self.view({"scorer": 0.0})["effect"], -3)
        self.assertGreater(self.view({"tower": 0.0})["effect"], 3)
        self.assertEqual(self.view({})["effect"], 0)
        self.assertAlmostEqual(self.view({"scorer": 0.5})["effect"], self.view({"scorer": 0.0})["effect"] / 2, places=1)

    def test_a_long_absence_is_already_in_the_form_and_a_return_counts_the_other_way(self):
        gone = {("scorer", d) for d in range(2, 20)}
        self.assertGreater(self.view({"scorer": 0.0}, gone)["effect"], -0.6)
        self.assertGreater(self.view({"scorer": 0.0}, gone)["effect"], self.view({"scorer": 0.0})["effect"])


class InfluenceTests(unittest.TestCase):
    """LUNA 1.1, recorded beside LUNA 1.0."""

    def effect(self, chances, people=None):
        return influence.effect(lens.Lens(absences.Rotation(facts())).gaps("ATL", chances), people or {})

    def test_a_star_weighs_more_than_his_points(self):
        star, bench = self.effect({"scorer": 0.0}), self.effect({"bench": 0.0})
        self.assertAlmostEqual(star / bench, 9, places=3)  # three times the points
        self.assertLess(star, -4)
        self.assertGreater(self.effect({"tower": 0.0}), 3)
        self.assertEqual(self.effect({}), 0)

    def test_the_personal_effect_needs_many_games(self):
        people, gaps = {}, [("scorer", 1.0, 32, {}), ("bench", 0.1, 20, {})]
        influence.learn(people, gaps, -10)
        first = influence.personal(people["scorer"])
        for _ in range(50):
            influence.learn(people, gaps, -10)
        self.assertGreater(first, -0.5)
        self.assertLess(influence.personal(people["scorer"]), -6)
        self.assertNotIn("bench", people)  # too small a change to teach anything
        self.assertLess(self.effect({"scorer": 0.0}, people), self.effect({"scorer": 0.0}))

    def test_memory_file(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(influence.load(Path(folder)))
            (Path(folder) / influence.FILE).write_text('{"version": "luna-1.1", "games": ["1"], "people": {"7": [2.0, -9.0]}}')
            self.assertEqual(influence.load(Path(folder)), {"7": (2.0, -9.0)})
            (Path(folder) / influence.FILE).write_text('{"version": "other", "people": {}}')
            self.assertIsNone(influence.load(Path(folder)))

    def test_neptune_total_is_the_same_with_or_without_it(self):
        def ask(people):
            entry = venus.Venus.__new__(venus.Venus)
            entry.data, entry.people, day = Path("/nowhere"), people, START + timedelta(days=20)
            entry.memories = {day: (venus.Memory(season(20), {}, facts(), day), {"scorer": 0.0})}
            return entry.forecast("ATL", "BOS", f"{day}T23:00Z")
        plain, beside, broken = ask(None), ask({"scorer": (10.0, -80.0)}), ask({"scorer": None})
        self.assertNotIn("luna_1_1", plain)
        self.assertLess(beside["luna_1_1"], -4)
        self.assertNotIn("luna_1_1", broken)
        self.assertEqual(plain["memory_total"], beside["memory_total"])
        self.assertEqual(plain["memory_total"], broken["memory_total"])


class ProductionTests(unittest.TestCase):
    MODEL = {"available": True, "model_version": qp.FORM_VERSION, "projected_total": 220.0, "challenger_total": 215.0}
    FOUND = {"memory_total": 228.0, "level": 224.0, "pace": 99.0, "efficiency": [114.0, 112.0], "margin": 1.98, "overtime": 0.05,
             "luna": {"effect": -4.0, "margin": 1.0, "attack": -4.0, "protection": 0.0, "points": 32.8, "blocks": 0.0, "teams": {}, "version": "luna-1.0"}}

    def test_blend_keeps_the_previous_version_beside(self):
        new = qp.with_memory(self.MODEL, self.FOUND)
        self.assertEqual((new["model_version"], new["projected_total"], new["challenger_total"], new["luna_effect"]), (qp.MODEL_VERSION, 226.0, 220.0, -3.0))
        self.assertAlmostEqual(new["predictive_mean"] + new["p_ot"] * new["ot_points_mean"], new["projected_total"], places=1)
        self.assertEqual(qp.with_memory(self.MODEL, None), self.MODEL)
        beside = qp.with_memory(self.MODEL, dict(self.FOUND, luna_1_1=-6.0))
        self.assertEqual(beside.pop("luna_1_1_total"), 224.5)  # 226 - 0.75 x 2
        self.assertEqual(beside, new)

    def test_a_missing_memory_leaves_the_previous_version_in_charge(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(qp, "DATA", Path(folder)):
            self.assertEqual(qp.open_venus([], datetime.now(timezone.utc))["status"], "error")
            self.assertIsNone(qp.VENUS)

    def test_a_late_collection_is_noticed(self):
        memory = venus.Venus.__new__(venus.Venus)
        memory.lines, memory.known = season(3), {"1"}
        event = {"id": "2", "completed": True, "date": "2026-11-03T00:00Z"}
        now = datetime(2026, 11, 3, 8, tzinfo=timezone.utc)
        self.assertEqual(memory.missing([event], now), [])  # still within the delay
        self.assertEqual(memory.missing([event, dict(event, id="1")], now + timedelta(hours=8)), ["2"])
        self.assertEqual(memory.missing([event], now + timedelta(days=5)), [])  # an old hole does not stop everything


if __name__ == "__main__":
    unittest.main()
