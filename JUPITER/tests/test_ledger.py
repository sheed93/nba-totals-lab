"""Forecast ledger. Run: python -m unittest discover -s JUPITER/tests"""
import json
import re
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import run  # noqa: E402
from jupiter import ledger  # noqa: E402
from jupiter.espn import upcoming_games  # noqa: E402
from jupiter.projection import TARGETS  # noqa: E402
from test_jupiter import START, row, season  # noqa: E402
from jupiter.espn import make_team, read_rows  # noqa: E402
from jupiter.stats import team_games  # noqa: E402

SEEN = "2026-11-05T12:00:00Z"
NOW = START + timedelta(days=16)
TIPOFF = NOW + timedelta(hours=10)
GAME = {"game_id": "9000", "tipoff": TIPOFF.isoformat(), "stage": "REGULAR", "home": "BOS", "away": "NYK"}


def history():
    return season(12, ingested=SEEN)


def result(tipoff=TIPOFF, points=26.0, game=9000, absent=()):
    rows = [row(p + (0 if team == "BOS" else 10), game, team, other, 0, tipoff, points=points,
                **({"did_not_play": True, "minutes": None} if p + (0 if team == "BOS" else 10) in absent else {}))
            for team, other in (("BOS", "NYK"), ("NYK", "BOS")) for p in range(1, 6)]
    facts = read_rows(rows, ingested_at=tipoff + timedelta(hours=8))[0]
    teams = [make_team(game_id=b["game_id"], tipoff=b["tipoff"], stage="REGULAR", team=b["team"], opponent=b["opponent"],
                       is_home=b["is_home"], totals=b["totals"], source="t", ingested_at=tipoff + timedelta(hours=8))
             for b in team_games(facts).values()]
    return facts, teams


class Forecasts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_content(self):
        rows = ledger.forecast(history(), [GAME], {"BOS": {"1": "Out"}}, NOW)
        self.assertEqual((len(rows), sum(r["kind"] == "team" for r in rows)), (12, 2))
        status = {r["subject_id"]: r["listed"] for r in rows if r["kind"] == "player"}
        self.assertEqual((status["1"], status["2"], status["11"]), ("Out", "", "UNKNOWN"))
        self.assertTrue(all(abs(r["points"] - r["average_points"]) < 0.01 for r in rows))

    def test_started_or_distant_games_are_left_out(self):
        for hours in (-1, 0, 0.1, 37):
            game = dict(GAME, tipoff=(NOW + timedelta(hours=hours)).isoformat())
            self.assertEqual(ledger.forecast(history(), [game], {}, NOW), [])
        rows = ledger.forecast(history(), [GAME], {}, NOW)
        with self.assertRaises(ValueError):
            ledger.record(self.folder, rows, TIPOFF)

    def test_facts_not_collected_yet_are_not_used(self):
        self.assertEqual(ledger.forecast(season(12), [GAME], {}, NOW), [])

    def test_traded_player_follows_his_new_team(self):
        moved = read_rows([row(1, 1500, "NYK", "BOS", 13)], ingested_at=SEEN)[0]
        rows = ledger.forecast(history() + moved, [GAME], {}, NOW)
        self.assertEqual([r["team"] for r in rows if r["subject_id"] == "1"], ["NYK"])

    def test_nothing_is_rewritten(self):
        rows = ledger.forecast(history(), [GAME], {}, NOW)
        self.assertEqual(ledger.record(self.folder, rows, NOW), 12)
        file = next(self.folder.glob("forecasts_*.csv"))
        before = file.read_text()
        self.assertEqual(ledger.record(self.folder, rows, NOW + timedelta(hours=1)), 0)
        self.assertEqual(file.read_text(), before)
        rows[0] = dict(rows[0], points=101.0)
        self.assertEqual(ledger.record(self.folder, rows, NOW + timedelta(hours=2)), 1)
        self.assertTrue(file.read_text().startswith(before))

    def test_settlement(self):
        rows = ledger.forecast(history(), [GAME], {"BOS": {"2": "Out"}, "NYK": {}}, NOW)
        ledger.record(self.folder, rows, NOW)
        facts, teams = result(absent=(2,))
        report = ledger.evaluation(ledger.load(self.folder), facts, teams, NOW + timedelta(days=1))
        self.assertEqual((report["games_settled"], report["void_player_forecasts"]), (1, {"total": 1, "listed_out": 1}))
        self.assertEqual(report["players"]["points"]["rows"], 9)
        self.assertAlmostEqual(report["players"]["points"]["engine_mae"], 6, places=1)
        self.assertEqual(report["checkpoints"]["400"], {"status": "WAITING", "games_left": 399})
        # A game played earlier than announced: forecasts recorded after the real start do not count.
        early = result(tipoff=NOW - timedelta(hours=1))
        self.assertEqual(ledger.evaluation(ledger.load(self.folder), *early, NOW + timedelta(days=1))["games_settled"], 0)

    def test_last_forecast_before_tipoff_is_official(self):
        base = {"game_id": "1", "kind": "team", "subject_id": "BOS"}
        rows = [dict(base, recorded_at=t, n=i) for i, t in enumerate(
            ("2026-11-06T10:00:00+00:00", "2026-11-06T20:00:00+00:00", "2026-11-07T00:00:00+00:00"))]
        self.assertEqual(ledger.official(rows, {"1": "2026-11-07T00:00:00+00:00"})["1", "team", "BOS"]["n"], 1)
        self.assertEqual(ledger.official(rows, {}), {})

    def test_checkpoint_is_read_on_its_first_games_only(self):
        rows, facts, teams = [], [], []
        template = [dict({k: str(v) for k, v in r.items()}) for r in ledger.forecast(history(), [GAME], {}, NOW)]
        for i in range(4):
            tipoff = TIPOFF + timedelta(days=i)
            for r in template:
                shift = 1 if i < 2 else -5  # better than the average in two games, far worse afterwards
                changed = {n: str(float(r[f"average_{n}"]) + shift) for n in TARGETS}
                rows.append(dict(r, game_id=str(9000 + i), recorded_at=NOW.isoformat(), **changed))
            f, t = result(tipoff, game=9000 + i)
            for fact in f:
                fact["stats"].update({n: fact["stats"][n] + 2 for n in ("rebounds", "assists")})
            for box in t:
                box["totals"].update({n: box["totals"][n] + 10 for n in ("rebounds", "assists")})
            facts, teams = facts + f, teams + t
        with mock.patch.object(ledger, "CHECKPOINTS", (2, 4)):
            checks = ledger.evaluation(rows, facts, teams, TIPOFF + timedelta(days=9))["checkpoints"]
        self.assertEqual((checks["2"]["status"], checks["4"]["status"]), ("SHOWN", "NOT_SHOWN"))


class Job(unittest.TestCase):
    def test_upcoming(self):
        def event(game, kind=2, state="pre", valid=True, away="NY"):
            return {"id": game, "date": "2026-11-07T00:00Z", "season": {"type": kind}, "status": {"type": {"state": state}},
                    "competitions": [{"timeValid": valid, "competitors": [
                        {"homeAway": "home", "team": {"abbreviation": "BOS"}}, {"homeAway": "away", "team": {"abbreviation": away}}]}]}
        board = {"events": [event("1"), event("2", kind=1), event("3", state="in"), event("4", valid=False), event("5", away="TBD")]}
        self.assertEqual(upcoming_games(board), [{"game_id": "1", "tipoff": "2026-11-07T00:00:00+00:00", "stage": "REGULAR",
                                                  "home": "BOS", "away": "NYK"}])

    def test_no_forecast_when_the_collection_fails(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(run.collect, "main", side_effect=SystemExit("missing")):
            with self.assertRaises(SystemExit):
                run.main(Path(folder), Path(folder))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_last_injury_report_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            lines = [{"team": "BOS", "players": [{"id": "1", "status": "Out"}]}, {"team": "BOS", "players": [{"id": None, "status": "Out"}]}]
            (Path(folder) / "injury_reports.jsonl").write_text("\n".join(map(json.dumps, lines)))
            self.assertEqual(run.injury_status(Path(folder)), {"BOS": {}})

    def test_watchdog_knows_the_job(self):
        root = HERE.parents[1]
        name = re.search(r"^name: (.+)$", (root / ".github/workflows/jupiter_data.yml").read_text(encoding="utf-8"), re.M).group(1)
        self.assertIn(f'"{name}"', (root / ".github/workflows/watchdog.yml").read_text(encoding="utf-8"))
        self.assertIn('"jupiter_data.yml"', (root / "engine/watchdog.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
