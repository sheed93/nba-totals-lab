"""Collection, without network. Run: python -m unittest discover -s JUPITER/tests"""
import copy
import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import collect  # noqa: E402
from jupiter import espn, quality, store  # noqa: E402

NOW = datetime(2026, 11, 3, 9, tzinfo=timezone.utc)
LABELS = ["MIN", "PTS", "FG", "3PT", "FT", "REB", "AST", "TO", "STL", "BLK", "OREB", "DREB", "PF", "+/-"]
LINE = ["48", "20", "8-16", "2-5", "2-2", "9", "5", "2", "1", "1", "2", "7", "2", "+4"]


def summary(game="501", day="2026-11-02", points="20"):
    line = [LINE[0], points] + LINE[2:]
    names = {"BOS": 1, "NY": 11}
    players = [{"team": {"abbreviation": code}, "statistics": [{"names": LABELS, "athletes": [
        {"athlete": {"id": str(first + i), "displayName": f"P{first + i}"}, "starter": True, "didNotPlay": False,
         "stats": line if i == 0 else LINE} for i in range(5)] + [
        {"athlete": {"id": str(first + 9), "displayName": "Bench"}, "starter": False, "didNotPlay": True, "stats": []}]}]}
        for code, first in names.items()]
    score = str(80 + int(points))
    official = [("fieldGoalsMade-fieldGoalsAttempted", "40-80"), ("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "10-25"),
                ("freeThrowsMade-freeThrowsAttempted", "10-10"), ("totalRebounds", "45"), ("offensiveRebounds", "10"),
                ("defensiveRebounds", "35"), ("assists", "25"), ("steals", "5"), ("blocks", "5"), ("turnovers", "10"),
                ("fouls", "10"), ("fieldGoalPct", "50")]
    return {"header": {"id": game, "season": {"type": 2}, "competitions": [{
                "date": f"{day}T23:30Z", "status": {"type": {"completed": True}},
                "competitors": [{"homeAway": "home", "score": score, "team": {"abbreviation": "BOS"}},
                                {"homeAway": "away", "score": score, "team": {"abbreviation": "NY"}}]}]},
            "boxscore": {"players": players, "teams": [
                {"team": {"abbreviation": code}, "statistics": [{"name": n, "displayValue": v} for n, v in official]}
                for code in names]}}


def event(game, kind=2, done=True, away="NY"):
    return {"id": game, "season": {"type": kind}, "status": {"type": {"completed": done}},
            "competitions": [{"competitors": [{"team": {"abbreviation": "BOS"}}, {"team": {"abbreviation": away}}]}]}


class LiveReading(unittest.TestCase):
    def test_summary(self):
        facts, teams, rejected = espn.read_summary(summary(), ingested_at=NOW)
        self.assertEqual((len(facts), len(teams), rejected), (12, 2, []))
        first = next(f for f in facts if f["player_id"] == "11")
        self.assertEqual((first["team"], first["opponent"], first["is_home"], first["seconds"]), ("NYK", "BOS", False, 2880))
        self.assertEqual(first["stats"], {
            "points": 20, "rebounds": 9, "assists": 5, "three_pointers_made": 2, "steals": 1, "blocks": 1, "turnovers": 2,
            "offensive_rebounds": 2, "defensive_rebounds": 7, "field_goals_made": 8, "field_goals_attempted": 16,
            "three_pointers_attempted": 5, "free_throws_made": 2, "free_throws_attempted": 2, "fouls": 2})
        self.assertNotIn(None, teams[0]["totals"].values())

    def test_unusable_games_are_refused(self):
        def changed(edit):
            data = summary()
            edit(data)
            return data
        cases = [changed(lambda d: d["header"]["season"].update(type=1)),
                 changed(lambda d: d["header"]["competitions"][0]["status"]["type"].update(completed=False)),
                 changed(lambda d: d["boxscore"]["players"].pop()),
                 changed(lambda d: d["boxscore"]["teams"].pop()),
                 changed(lambda d: d["header"]["competitions"][0]["competitors"][1]["team"].update(abbreviation="LON"))]
        for data in cases:
            with self.assertRaises(ValueError):
                espn.read_summary(data, ingested_at=NOW)

    def test_shifted_columns_are_rejected(self):
        data = summary()
        data["boxscore"]["players"][0]["statistics"][0]["athletes"].append(
            {"athlete": {"id": "7"}, "didNotPlay": False, "stats": LINE[1:]})
        self.assertEqual(espn.read_summary(data, ingested_at=NOW)[2][0]["player_id"], "7")

    def test_scoreboard(self):
        board = {"events": [event("1"), event("2", kind=1), event("3", done=False), event("4", away="LON"), event("5", kind=3)]}
        self.assertEqual(espn.finished_games(board), ["1", "5"])


class Store(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_round_trip_and_versions(self):
        facts, teams, _ = espn.read_summary(summary(), ingested_at=NOW)
        self.assertEqual(store.append(self.folder, "players", 2027, facts), (12, 0))
        self.assertEqual(store.append(self.folder, "teams", 2027, teams), (2, 0))
        order = lambda rows: sorted(rows, key=lambda r: r["player_id"])  # noqa: E731
        self.assertEqual(order(store.load(self.folder, "players", 2027)), order(facts))
        later = [dict(f, ingested_at="2026-11-04T09:00:00+00:00") for f in copy.deepcopy(facts)]
        self.assertEqual(store.append(self.folder, "players", 2027, later), (0, 0))
        next(f for f in later if f["player_id"] == "1")["stats"]["points"] = 22.0
        self.assertEqual(store.append(self.folder, "players", 2027, later), (0, 1))
        rows = store.load(self.folder, "players", 2027)
        self.assertEqual([r["stats"]["points"] for r in rows if r["player_id"] == "1"], [20.0, 22.0])
        self.assertEqual(store.latest("players", rows)["501", "1"]["stats"]["points"], 22.0)

    def test_quality(self):
        facts, teams, _ = espn.read_summary(summary(), ingested_at=NOW)
        good = quality.season_report(facts, teams, {"501"})
        self.assertEqual((good["coverage"], good["differences"], good["comparisons"]), (1.0, [], 30))
        facts[0]["stats"]["rebounds"] = 8.0
        bad = quality.season_report(facts, teams, {"501", "502", "503"})
        self.assertEqual(bad["differences"], [["501", "BOS", "rebounds", 44, 45]])
        self.assertEqual(bad["missing_games"], ["502", "503"])
        self.assertFalse(quality.acceptable(bad))


class Nightly(unittest.TestCase):
    def run_collect(self, games, boards, archive=()):
        def answer(url, attempts=4):
            if "scoreboard" in url:
                return json.dumps({"events": boards.get(url[-8:], [])}).encode()
            game = url.split("=")[1]
            if game not in games:
                raise urllib.error.URLError("down")
            return json.dumps(games[game]).encode()
        (self.data / "game_history.json").write_text(json.dumps({"games": {g: {"event": {
            "id": g, "date": day, "completed": True, "homeCode": "BOS", "awayCode": "NYK"}} for g, day in archive}}))
        with mock.patch.object(collect, "download", answer), mock.patch("builtins.print"):
            collect.main(self.folder, self.data, NOW)
        return json.loads((self.folder / "quality.json").read_text())

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.folder = self.data / "jupiter"
        facts, teams, _ = espn.read_summary(summary("500", "2026-11-01"), ingested_at="2026-11-02T09:00:00Z")
        store.append(self.folder, "players", 2027, facts)
        store.append(self.folder, "teams", 2027, teams)
        block = quality.season_report(facts, teams, {"500"})
        (self.folder / "quality.json").write_text(json.dumps({"seasons": {"2025": block, "2026": block, "2027": block}}))

    def test_new_corrected_and_forgotten_games(self):
        games = {"500": summary("500", "2026-11-01", "22"), "501": summary(), "499": summary("499", "2026-11-01")}
        boards = {"20261101": [event("500")], "20261102": [event("501")]}
        # 499 is only known to NEPTUNE; 100 is a preseason game and stays out.
        result = self.run_collect(games, boards, [("499", "2026-11-01T23:30Z"), ("100", "2026-10-05T23:30Z")])
        self.assertEqual(result["seasons"]["2027"]["games_complete"], 3)
        self.assertEqual((result["last_run"]["player_rows_added"], result["last_run"]["player_rows_corrected"]), (24, 2))
        self.assertEqual(result["seasons"]["2027"]["differences"], [])
        again = self.run_collect(games, boards)
        self.assertEqual((again["last_run"]["player_rows_added"], again["last_run"]["player_rows_corrected"]), (0, 0))

    def test_too_many_missing_games_publish_nothing(self):
        before = (self.folder / "quality.json").read_text()
        with self.assertRaises(SystemExit):
            self.run_collect({"500": summary("500", "2026-11-01")}, {"20261102": [event("501"), event("502")]})
        self.assertEqual((self.folder / "quality.json").read_text(), before)


if __name__ == "__main__":
    unittest.main()
