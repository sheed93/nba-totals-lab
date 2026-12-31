"""Team engine 4.0 and COACH. Run: python -m unittest discover -s JUPITER/tests"""
import json
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from jupiter import absences, coach, ledger, projection, store, teams  # noqa: E402
from jupiter.markets import cost  # noqa: E402
from jupiter.projection import TARGETS  # noqa: E402
from test_ledger import result  # noqa: E402

NOW = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
TIPOFF = NOW + timedelta(hours=5)


def league(rounds=20, codes=("BOS", "NYK", "MIA", "CHI", "LAL", "DEN"), strong="BOS", bonus=12):
    """Team lines of a small league where one team scores more."""
    rng, boxes = random.Random(2), []
    for day in range(rounds):
        order = list(codes)
        rng.shuffle(order)
        for home, away in zip(order[::2], order[1::2]):
            for own, rival, at_home in ((home, away, True), (away, home, False)):
                points = 110 + 4 * at_home + bonus * (own == strong) + rng.randint(-6, 6)
                totals = dict.fromkeys(TARGETS, 10) | {"points": points, "rebounds": 40 + 5 * (own == strong), "field_goals_attempted": 90,
                                                      "free_throws_attempted": 20, "offensive_rebounds": 10, "turnovers": 13}
                boxes.append({"game_id": f"{day}{home}", "team": own, "opponent": rival, "is_home": at_home,
                              "tipoff": (NOW - timedelta(days=rounds - day)).isoformat(), "totals": totals})
    return boxes


class Teams(unittest.TestCase):
    def engine(self, boxes):
        return teams.TeamEngine(boxes, [], absences.Rotation([]), NOW)

    def test_ratings_find_the_strong_team_and_the_home_court(self):
        engine = self.engine(league(24))
        strong = engine.team("BOS", "NYK", True, TIPOFF, {})["means"]
        weak = engine.team("MIA", "NYK", True, TIPOFF, {})["means"]
        away = engine.team("BOS", "NYK", False, TIPOFF, {})["means"]
        self.assertGreater(strong["points"], weak["points"] + 5)
        self.assertGreater(strong["rebounds"], weak["rebounds"] + 2)
        self.assertGreater(strong["points"], away["points"])

    def test_nothing_before_enough_games(self):
        self.assertFalse(self.engine(league(5)).team("BOS", "NYK", True, TIPOFF, {})["available"])

    def test_back_to_back_and_solver(self):
        engine = self.engine(league(24))
        rested = engine.features("BOS", "NYK", True, NOW + timedelta(days=3), {})["points"]
        tired = engine.features("BOS", "NYK", True, NOW, {})["points"]
        self.assertEqual((rested[1:3], tired[1:3]), ((0.0, 0.0), (1.0, 1.0)))
        self.assertEqual([round(v, 9) for v in teams._solve([[4.0, 1.0], [1.0, 3.0]], [1.0, 2.0])], [round(1 / 11, 9), round(7 / 11, 9)])
        self.assertEqual(set(teams.WEIGHTS), set(TARGETS))
        self.assertTrue(all(len(w) == len(teams.FEATURES) + 1 for w in teams.WEIGHTS.values()))


def item(game="1", who="p1", stat="points", group="props", bid=0.48, ask=0.50, jupiter=0.62, line=20.5):
    return {"group": group, "game_id": game, "subject_id": who, "stat": stat, "line": line, "name": who, "team": "BOS", "opponent": "NYK",
            "tipoff": TIPOFF.isoformat(), "bid": bid, "ask": ask, "liquidity": 100, "neptune": None, "jupiter": jupiter, "without_luna": 0.6}


class Coach(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.start = coach.experience([])

    def judge(self, **changes):
        return coach.judge(item(**changes), self.start)

    def test_margin_is_measured_at_the_payable_price(self):
        seen = self.judge()
        self.assertEqual((seen["side"], seen["weight"]), ("over", 0.65))
        self.assertAlmostEqual(seen["coach"], 0.49 + 0.65 * 0.13)
        self.assertAlmostEqual(seen["edge"], seen["coach"] - cost(0.50))
        under = self.judge(stat="steals", group="defense", jupiter=0.30)
        self.assertAlmostEqual(under["edge"], (1 - (0.49 - 0.4 * 0.15)) - cost(1 - 0.48))  # the gap is capped at 15 points

    def test_experience_forbids_what_never_worked(self):
        for changes in ({"jupiter": 0.30}, {"group": "team"}, {"group": "total"}, {"group": "winner"}):
            seen = self.judge(**changes)
            self.assertLess(seen["edge"], 0, changes)
            self.assertAlmostEqual(seen["coach"], seen["market"])

    def test_choices_are_spread_out(self):
        many = [self.judge(game=str(g), who=f"p{p}", stat=stat, jupiter=0.6 + p / 100)
                for g in range(8) for p in range(6) for stat in ("points", "rebounds", "assists")]
        choices, watch = coach.choose(many)
        self.assertEqual((len(choices), watch), (coach.MAX_CHOICES, []))
        for key, limit in ((lambda i: i["game_id"], coach.PER_GAME), (lambda i: i["stat"], coach.PER_STAT), (lambda i: (i["game_id"], i["subject_id"]), 1)):
            self.assertLessEqual(max(sum(key(i) == key(j) for j in choices) for i in choices), limit)
        self.assertEqual(coach.choose([self.judge(bid=0.02, ask=0.08, jupiter=0.3)])[0], [])  # too far from even
        self.assertEqual(len(coach.choose([self.judge(group="team", who="BOS"), self.judge(group="team", who="NYK")])[1]), 1)

    def test_a_line_is_written_once_and_before_the_game(self):
        items = [self.judge(), self.judge(group="team", who="BOS")]
        self.assertEqual(coach.record(self.folder, items, NOW), {"CHOICE": 1, "WATCH": 1, "SEEN": 2})
        before = coach.load(self.folder)
        self.assertEqual(sum(coach.record(self.folder, [self.judge(jupiter=0.7), items[1]], NOW + timedelta(hours=1)).values()), 0)
        self.assertEqual(coach.load(self.folder), before)
        with self.assertRaises(ValueError):
            coach.record(self.folder, items, TIPOFF)

    def test_settlement_and_report(self):
        facts, team_rows = result(tipoff=TIPOFF, points=26.0, absent=(2,))
        items = [self.judge(game="9000", who="1"), self.judge(game="9000", who="2"), self.judge(game="9000", who="3", line=30.5)]
        items += [self.judge(game="9000", who=who, stat=stat, group=group, line=line, jupiter=0.7)
                  for who, stat, group, line in (("GAME", "total", "total", 230.5), ("BOS", "points", "team", 110.5), ("NYK", "winner", "winner", 0.0),
                                                 ("BOS", "margin", "spread", -30.5))]
        coach.record(self.folder, items, NOW)
        settled = {(r["subject_id"], r["stat"]): (won, value) for r, won, value in coach.settle(coach.load(self.folder), facts, team_rows)}
        self.assertEqual(settled, {("1", "points"): (True, 26.0), ("2", "points"): (None, None), ("3", "points"): (False, 26.0),
                                   ("GAME", "total"): (True, 234), ("BOS", "points"): (False, 104), ("NYK", "winner"): (True, 26),
                                   ("BOS", "margin"): (True, -26)})
        told = coach.report(self.folder, facts, team_rows, TIPOFF + timedelta(hours=10))
        self.assertEqual((told["score"]["choices"]["settled"], told["score"]["choices"]["won"], told["score"]["void"]), (2, 1, 1))
        self.assertEqual({line["result"] for line in told["lines"]}, {"WON", "LOST", "VOID"})
        self.assertEqual(told["score"]["checkpoints"]["300"], {"status": "WAITING", "left": 298})

    def test_live_results_slowly_replace_the_archive(self):
        def history(count, won):
            row = {"group": "props", "side": "over", "stat": "points", "subject_id": "p", "jupiter": "0.60", "market": "0.50", "recorded_at": NOW.isoformat()}
            return [(dict(row, game_id=str(i)), won(i), 0) for i in range(count)]
        lost = coach.experience(history(400, lambda i: False))["props", "over"]
        fair = coach.experience(history(400, lambda i: i % 10 < 6))["props", "over"]
        self.assertEqual((lost["weight"], lost["lines"]), (0.0, 400))
        self.assertGreater(fair["weight"], 0.65)
        few = coach.experience(history(10, lambda i: False))["props", "over"]["weight"]
        self.assertTrue(0.2 < few < 0.65)

    def test_game_markets(self):
        rows = [{"game_id": "9", "kind": "team", "subject_id": code, "team": code, "opponent": other, "is_home": home, "tipoff": TIPOFF.isoformat(),
                 "points": points, "model_version": version} for code, other, home, points in (("BOS", "NYK", 1, 120.0), ("NYK", "BOS", 0, 108.0))
                for version in (projection.MODEL_VERSION, teams.MODEL_VERSION)]
        voices, games = coach._forecasts(rows, NOW)
        market = {"slug": "nba-ny-bos-2026-12-01", "outcomes": '["Knicks", "Celtics"]', "bestBid": 0.3, "bestAsk": 0.32, "acceptingOrders": True, "liquidityNum": 9}
        found = [dict(market, kind="moneyline"), dict(market, kind="spreads", slug="nba-ny-bos-2026-12-01-spread-home-5pt5", outcomes='["Celtics", "Knicks"]', line=-5.5),
                 dict(market, kind="totals", slug="nba-ny-bos-2026-12-01-total-225pt5", outcomes='["Over", "Under"]', line=225.5),
                 dict(market, kind="moneyline", outcomes='["Knicks", "Lakers"]'), dict(market, kind="totals", slug="nba-ny-bos-2026-12-02-total-1pt5", line=1.5)]
        feed = {"games": [{"id": "9", "model": {"available": True, "projected_total": 220}}]}
        winner, spread, total = coach.from_games(found, voices, games, feed)
        self.assertEqual((winner["subject_id"], spread["subject_id"], spread["line"], total["line"]), ("NYK", "BOS", 5.5, 225.5))
        self.assertLess(winner["jupiter"], 0.3)
        self.assertAlmostEqual(winner["jupiter"], 1 - coach.odds.home_wins(120, 108, teams.MODEL_VERSION))
        self.assertTrue(0.5 < spread["jupiter"] < 1 - winner["jupiter"])
        self.assertTrue(total["neptune"] < 0.5 < total["jupiter"])

    def test_silent_when_the_data_is_old(self):
        (self.folder / "quality.json").write_text(json.dumps({"generated_at": (NOW - timedelta(hours=10)).isoformat()}))
        self.assertIn("paused", coach.speak(self.folder, self.folder, [], [], None, [], [], NOW))
        self.assertEqual(coach.load(self.folder), [])



class Board(unittest.TestCase):
    def line(self, group, stat, market, jupiter, edge, who="1", game="g", neptune=None, side=None):
        return {"group": group, "stat": stat, "game_id": game, "subject_id": who, "name": who, "team": "BOS", "opponent": "NYK", "tipoff": TIPOFF.isoformat(), "line": 10.5,
                "bid": market - 0.01, "ask": market + 0.01, "market": market, "jupiter": jupiter, "without_luna": jupiter, "neptune": neptune, "coach": market,
                "weight": 0.5, "liquidity": 100, "edge": edge, "side": side or ("over" if jupiter > market else "under")}

    def test_every_kind_is_there_and_what_experience_supports_comes_first(self):
        items = [self.line("props", "points", 0.45, 0.60, 0.03, "a"), self.line("props", "rebounds", 0.45, 0.60, -0.01, "b"), self.line("team", "points", 0.45, 0.60, -0.01, "BOS"),
                 self.line("total", "total", 0.45, 0.60, -0.01, "GAME"), self.line("winner", "winner", 0.45, 0.60, -0.01, "NYK"), self.line("spread", "margin", 0.45, 0.70, -0.01, "NYK")]
        board = coach.board(items)
        top = [board["lines"][i] for i in board["top"]]
        self.assertEqual((top[0]["group"], top[0]["backed"]), ("props", True))
        self.assertEqual({v["group"] for v in top}, {"props", "team", "total", "winner"})  # the spread tells the same story as the winner
        self.assertEqual({v["group"] for v in board["lines"]}, {"props", "team", "total", "winner", "spread"})
        self.assertFalse(any(v["backed"] for v in top[1:]))

    def test_neptune_speaks_first_on_a_total(self):
        view = coach.board([self.line("total", "total", 0.50, 0.60, 0.02, "GAME", neptune=0.40)])["lines"][0]
        self.assertEqual((view["lead"], view["side"], view["backed"]), ("neptune", "under", False))
        self.assertEqual(coach.board([self.line("total", "total", 0.52, 0.6, 0, "GAME"), self.line("total", "total", 0.3, 0.6, 0, "GAME", "h")])["totals"], {"g": 10.5})

    def test_long_shots_come_last_and_a_gap_eaten_by_the_price_is_left_out(self):
        board = coach.board([self.line("winner", "winner", 0.20, 0.32, -0.01, "NYK"), self.line("total", "total", 0.55, 0.62, -0.01, "GAME", "h"), self.line("props", "points", 0.50, 0.51, -0.02, "a")])
        self.assertEqual([board["lines"][i]["likely"] for i in board["top"]], [True, False])


if __name__ == "__main__":
    unittest.main()
