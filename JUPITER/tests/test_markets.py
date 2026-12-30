"""Chances and market prices. Run: python -m unittest discover -s JUPITER/tests"""
import json
import math
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import run  # noqa: E402
from jupiter import absences, ledger, markets, odds, projection  # noqa: E402
from test_ledger import GAME, NOW, history, result  # noqa: E402

BASE, CANDIDATE = projection.MODEL_VERSION, absences.MODEL_VERSION
NEAR = dict(GAME, tipoff=(NOW + timedelta(hours=4)).isoformat())
SLUG = "nba-nyk-bos-2026-11-06-"  # tip-off is 03:00 UTC on the 7th, still the 6th in New York


def market(slug, question, bid, ask, line, **changes):
    return {"id": slug, "slug": SLUG + slug, "question": question, "outcomes": '["Yes", "No"]', "bestBid": bid,
            "bestAsk": ask, "line": line, "acceptingOrders": True, "liquidityNum": 900.4, "volumeNum": 50, **changes}


def quote(recorded, **changes):
    base = {"game_id": "1", "kind": "team", "subject_id": "BOS", "stat": "points", "line": "110.5", "tipoff": "2026-11-07T00:00:00+00:00",
            "bid": "0.4", "ask": "0.44", "chance_2_0": "0.6", "chance_3_0": "", "listed": "", "recorded_at": f"2026-11-06T{recorded}:00:00+00:00"}
    return {**base, **changes}


class Odds(unittest.TestCase):
    def test_count_law(self):
        spread, mean = 0.15, 20.0
        chance = [odds.over_count(mean, spread, k - 0.5) - odds.over_count(mean, spread, k + 0.5) for k in range(1, 200)]
        average = sum(k * c for k, c in enumerate(chance, 1))
        self.assertAlmostEqual(average, mean, places=3)
        self.assertAlmostEqual(sum(k * k * c for k, c in enumerate(chance, 1)) - average ** 2, mean + spread * mean ** 2, places=1)
        self.assertAlmostEqual(odds.over_count(1e-9, 0.1, 0.5), 1 - math.exp(-odds.MIN_MEAN), delta=0.001)

    def test_over(self):
        self.assertAlmostEqual(odds.over("team", "points", 110.48, 110.5, BASE), 0.5)
        self.assertGreater(odds.over("player", "points", 25, 19.5, CANDIDATE), odds.over("player", "points", 25, 24.5, CANDIDATE))
        self.assertIsNone(odds.over("player", "points", 25, 20, BASE))      # a tie is possible
        self.assertIsNone(odds.over("team", odds.SUM, 180, 180.5, BASE))    # never fitted

    def test_reliability(self):
        table = odds.reliability([(0.1, False)] * 9 + [(0.1, True)] + [(1.0, True)])
        self.assertEqual(table, [[0.1, 0.1, 10], [1.0, 1.0, 1]])

    def test_calibration_is_reported(self):
        rows = [{k: str(v) for k, v in r.items()} for r in ledger.forecast(history(), [NEAR], {}, NOW)]
        facts, teams = result()
        report = ledger.evaluation([dict(r, recorded_at=NOW.isoformat()) for r in rows], facts, teams, NOW + timedelta(days=1))
        chances = report["models"][BASE]["chances"]
        self.assertEqual(chances["player.points"]["cases"], 10)
        self.assertEqual(chances["team.points"]["cases"], 2)
        self.assertNotIn("team." + odds.SUM, chances)
        self.assertEqual(chances["player.points"]["announced_observed_cases"][0][1], 1.0)  # everyone scored 26


class Quotes(unittest.TestCase):
    def setUp(self):
        self.rows = ledger.forecast(history(), [NEAR], {"3": {"status": "Out", "return_date": None}}, NOW)

    def read(self, *items, kind="points"):
        return markets.read(kind, items, self.rows, NOW)

    def test_names(self):
        self.assertEqual(markets.plain_name("Luka Dončić"), "luka doncic")
        self.assertEqual(markets.plain_name("Trey Murphy III"), "trey murphy")
        self.assertEqual(markets.plain_name("De'Aaron Fox"), "deaaron fox")
        self.assertEqual(markets.plain_name("Nicolas Claxton"), markets.plain_name("Nic Claxton"))

    def test_player_quote(self):
        self.rows = [dict(r, name=f"Player {'abcdefghijklmnop'[int(r['subject_id'])]}") if r["kind"] == "player" else r for r in self.rows]
        good = market("points-player-b-19pt5", "Player B: Points O/U 19.5", 0.45, 0.5, 19.5)
        quotes, summary = self.read(good, market("points-x-9pt5", "Unknown Man: Points O/U 9.5", 0.5, 0.55, 9.5),
                                    market("points-player-b-24pt5", "Player B: Points O/U 24.5", 0.1, 0.5, 24.5),
                                    market("points-player-b-1pt5", "Player B: Points O/U 1.5", None, 0.9, 1.5),
                                    market("points-player-b-4pt5", "Player B: Points O/U 4.5", 0.97, 0.99, 4.5),
                                    dict(good, slug="nba-lal-bos-2026-11-06-points-player-b-19pt5"),
                                    dict(good, outcomes='["No", "Yes"]'), dict(good, acceptingOrders=False))
        self.assertEqual([(q["subject_id"], q["stat"], q["line"], q["bid"], q["ask"]) for q in quotes], [("1", "points", 19.5, 0.45, 0.5)])
        self.assertTrue(0 < quotes[0]["chance_2_0"] < 1 and 0 < quotes[0]["chance_3_0"] < 1)
        self.assertNotEqual(quotes[0]["chance_2_0"], quotes[0]["chance_3_0"])  # a teammate is out
        self.assertEqual((summary["markets"], summary["two_sided"], summary["without_forecast"]), (7, 4, ["Unknown Man"]))

    def test_two_players_with_one_name_are_left_out(self):
        self.rows = [dict(r, name="Same Name") if r["kind"] == "player" else r for r in self.rows]
        self.assertEqual(self.read(market("points-same-name-19pt5", "Same Name: Points O/U 19.5", 0.45, 0.5, 19.5))[0], [])

    def test_team_quote_and_distant_game(self):
        item = market("team-total-bos-99pt5", "Celtics Team Total: O/U 99.5", 0.5, 0.52, 99.5, outcomes='["Over", "Under"]')
        quotes = self.read(item, kind="team_totals")[0]
        self.assertEqual([(q["kind"], q["subject_id"], q["chance_3_0"]) for q in quotes], [("team", "BOS", "")])
        self.rows = ledger.forecast(history(), [dict(GAME, tipoff=(NOW + timedelta(hours=20)).isoformat())], {}, NOW)
        self.assertEqual(self.read(item, kind="team_totals")[0], [])

    def test_only_changes_are_added(self):
        quotes = self.read(market("team-total-bos-99pt5", "x", 0.5, 0.52, 99.5, outcomes='["Over", "Under"]'), kind="team_totals")[0]
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.assertEqual(markets.record(folder, quotes, NOW), 1)
            self.assertEqual(markets.record(folder, [dict(quotes[0], volume=99)], NOW + timedelta(hours=1)), 0)
            self.assertEqual(markets.record(folder, [dict(quotes[0], ask=0.53)], NOW + timedelta(hours=2)), 1)
            self.assertEqual([f.name for f in folder.iterdir()], ["quotes_2026-11-06.csv"])
            self.assertEqual([r["ask"] for r in markets.load(folder)], ["0.52", "0.53"])
            with self.assertRaises(ValueError):
                markets.record(folder, quotes, NOW + timedelta(hours=9))

    def test_a_truncated_list_is_refused(self):
        page = json.dumps({"markets": [], "next_cursor": "a"})
        self.assertEqual(markets.fetch(lambda url: json.dumps({"markets": [1], "next_cursor": "LTE="}), "points"), [1])
        counter = iter(range(99))
        with self.assertRaises(ValueError):
            markets.fetch(lambda url: page.replace('"a"', f'"{next(counter)}"'), "points")


class PaperRule(unittest.TestCase):
    def test_edge_uses_the_price_really_paid(self):
        self.assertAlmostEqual(markets.cost(0.5), 0.5125)
        edge, side, price = markets.best_side(0.6, 0.40, 0.44)
        self.assertEqual((side, round(price, 5)), ("over", 0.45232))
        self.assertAlmostEqual(edge, 0.6 - 0.45232)
        edge, side, price = markets.best_side(0.2, 0.40, 0.44)
        self.assertEqual((side, round(price, 3)), ("under", 0.612))

    def test_one_position_taken_once(self):
        rows = [quote("10", chance_2_0="0.47"), quote("12"), quote("12", line="112.5", bid="0.3", ask="0.34", chance_2_0="0.55"),
                quote("14", ask="0.41"), quote("12", subject_id="NYK", listed="Out"), quote("12", game_id="2", tipoff="2026-11-06T11:00:00+00:00")]
        held = markets.positions(rows)
        self.assertEqual([(p["recorded_at"][11:13], p["line"], p["side"]) for p in held], [("12", "112.5", "over")])

    def test_settlement(self):
        facts, teams = result(points=26.0, absent=(2,))  # 104 for BOS, four players
        tipoff = teams[0]["tipoff"]
        base = dict(game_id="9000", tipoff=tipoff, recorded_at=NOW.isoformat())
        player = dict(base, kind="player", stat="points", line="19.5", chance_3_0="0.7", chance_2_0="0.6")
        rows = [quote("10", **base), quote("10", **dict(player, subject_id="1")), quote("10", **dict(player, subject_id="2"))]
        report = markets.evaluation(rows, facts, teams)
        self.assertEqual((report["not_played"], report["all"]["positions"], report["all"]["won"]), (1, 2, 1))
        self.assertAlmostEqual(report["by_statistic"]["team.points"]["mean_gain"], -0.4523)
        self.assertAlmostEqual(report["by_statistic"]["player.points"]["mean_gain"], 0.5477)
        self.assertEqual(report["checkpoints"]["200"], {"status": "WAITING", "games_left": 199})
        self.assertEqual(report["last_quote"]["team.points"], {"lines": 1, "market_brier": 0.1764, "jupiter_brier": 0.36})
        self.assertEqual(markets.evaluation([], facts, teams)["all"], None)


class Job(unittest.TestCase):
    def test_a_market_failure_never_cancels_the_forecasts(self):
        rows = ledger.forecast(history(), [NEAR], {}, NOW)
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"), \
                mock.patch.object(run.collect, "download", side_effect=OSError("down")):
            run.quote(Path(folder), rows, NOW)
            report = json.loads((Path(folder) / "markets.json").read_text())
            self.assertIn("error", report["last_capture"]["points"])
            self.assertEqual(list(Path(folder).glob("quotes*")), [])

    def test_collection_every_three_hours(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.assertTrue(run.collection_due(folder, NOW))
            (folder / "quality.json").write_text(json.dumps({"generated_at": NOW.isoformat()}))
            self.assertFalse(run.collection_due(folder, NOW + timedelta(hours=2)))
            self.assertTrue(run.collection_due(folder, NOW + timedelta(hours=3)))


if __name__ == "__main__":
    unittest.main()
