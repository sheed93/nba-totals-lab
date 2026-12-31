"""Confidence, site files, e-mail and the site's own computations. Run: python -m unittest discover -s JUPITER/tests"""
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent / "site"
sys.path[:0] = [str(HERE), str(HERE.parent)]

from jupiter import absences, confidence, ledger, mail, markets, odds, projection, publish, replay, store, teams as team_engine  # noqa: E402
from jupiter.facts import parse_time  # noqa: E402
from test_ledger import GAME, NOW, history, result  # noqa: E402
from test_markets import market  # noqa: E402

BASE, CANDIDATE, TEAMS = projection.MODEL_VERSION, absences.MODEL_VERSION, team_engine.MODEL_VERSION
TIPOFF = NOW + timedelta(hours=4)
NEAR = dict(GAME, tipoff=TIPOFF.isoformat())


class Confidence(unittest.TestCase):
    def entry(self, games, useful):
        rng, rows = random.Random(3), []
        for game in range(games):
            for _ in range(5):
                truth = rng.uniform(0.2, 0.8)
                price, chance = (0.5, truth) if useful else (truth, rng.uniform(0.2, 0.8))
                rows.append((str(game), price, chance, rng.random() < truth))
        return confidence._entry(rows, 200)

    def test_stays_at_zero_without_enough_games(self):
        entry = self.entry(confidence.MIN_GAMES - 1, True)
        self.assertEqual((entry["trust"], entry["status"]), (0.0, "COLLECTING"))
        self.assertNotIn("weight", entry)

    def test_needs_a_proof(self):
        good, bad = self.entry(300, True), self.entry(300, False)
        self.assertEqual((good["status"], bad["status"], bad["trust"]), ("PROVEN", "NOT_PROVEN", 0.0))
        self.assertAlmostEqual(good["trust"], good["interval_95"][0])
        self.assertGreater(good["weight"], good["trust"])


class SiteFiles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.folder = self.data / "jupiter"
        facts = history()
        store.append(self.folder, "players", 2027, facts)
        from jupiter.espn import make_team
        from jupiter.stats import team_games
        store.append(self.folder, "teams", 2027, [make_team(
            game_id=b["game_id"], tipoff=b["tipoff"], stage="REGULAR", team=b["team"], opponent=b["opponent"], is_home=b["is_home"],
            totals=b["totals"], source="t", ingested_at="2026-11-05T12:00:00Z") for b in team_games(facts).values()])
        self.reports = {"2": {"status": "Out", "return_date": "2026-12-01"}}
        rows = ledger.forecast(facts, [NEAR], self.reports, NOW)
        ledger.record(self.folder, rows, NOW)
        item = market("team-total-bos-94pt5", "x", 0.4, 0.44, 94.5, outcomes='["Over", "Under"]')
        markets.record(self.folder, markets.read("team_totals", [item], rows, NOW)[0], NOW)
        (self.data / "market_feed.json").write_text(json.dumps({"games": [{"id": "9000", "state": "pre", "marketLine": 201.5, "overProbability": 48,
                                                                          "model": {"available": True, "projected_total": 203.2}}]}))
        team = {"code": "BOS", "out": [{"name": "P2", "points": 20, "minutes": 48}], "uncertain": [], "points": 20}
        (self.data / "luna_index.json").write_text(json.dumps({"games": {"9000": {"level": "Faible", "points": 20, "teams": [team]}}}))

    def build(self, now):
        publish.build(self.folder, self.data, self.reports, now)
        index = json.loads((self.folder / "site/index.json").read_text())
        day = next(d for d in index["days"] if any(g["id"] == "9000" for g in d["games"]))
        return index, next(g for g in day["games"] if g["id"] == "9000"), json.loads((self.folder / "site" / day["file"]).read_text())["games"]["9000"]

    def test_before_and_after_the_game(self):
        index, line, game = self.build(NOW)
        self.assertEqual((line["home"], line["away"], line["status"], line["players"], line["quotes"]), ("BOS", "NYK", "SCHEDULED", 10, 1))
        self.assertEqual((line["points"], line["neptune"]["line"], line["luna"]["out"]), ([100.0, 100.0], 201.5, ["P2"]))
        self.assertEqual(line["gaps"][0][1:4] + line["gaps"][0][6:], ["team", "BOS", "BOS", "over"])
        self.assertEqual([m[:2] for m in line["moves"]], [[f"P{n}", "BOS"] for n in (1, 3, 4, 5)])  # team-mates of P2, never P2
        self.assertGreater(line["game"]["home_wins"], 0.5)  # equal teams: home court decides
        absent = next(p for p in game["players"] if p["id"] == "2")
        self.assertEqual((absent["listed"], absent["return"], len(absent["last"]), absent["actual"]), ("Out", "2026-12-01", 10, None))
        self.assertEqual(game["teams"]["BOS"]["form"][-1][3:], [100, 100])
        self.assertEqual(index["results"]["confidence"], None)

        facts, teams = result(tipoff=TIPOFF, absent=(2,))
        store.append(self.folder, "players", 2027, facts)
        store.append(self.folder, "teams", 2027, teams)
        (self.data / "market_feed.json").write_text('{"games": []}')
        (self.data / "luna_index.json").write_text('{"games": {}}')
        _, line, game = self.build(NOW + timedelta(hours=14))
        self.assertEqual((line["status"], line["score"], line["neptune"]["line"], line["luna"]["level"]), ("FINAL", [104, 130], 201.5, "Faible"))
        actual = {p["id"]: p["actual"] for p in game["players"]}
        self.assertEqual((actual["1"][:2], actual["2"]), ([48, 26.0], "DID_NOT_PLAY"))
        self.assertEqual([p["last"][-1][0] for p in game["players"]].count("2026-11-06"), 0)  # the game itself is not "recent form"

        subject, text, words = mail.build(self.folder, parse_time("2026-11-07T14:00:00Z"))
        self.assertEqual(subject, "JUPITER 07.11 : pas de résultat de Coach cette nuit")
        self.assertRegex(words, r"^Jupiter : [01] vainqueurs trouvés sur 1")
        self.assertIn('src="cid:att0"', mail.body(words))
        self.assertIn(mail.SITE, mail.body(words))
        for expected in ("Les vainqueurs", "Peut-on s'y fier ?", "Aucun match."):
            self.assertIn(expected, text)

    def test_recomputed_games_stay_apart(self):
        """They fill the site's past, are marked, and never reach the ledger, the verdicts or the e-mail."""
        facts = history()
        self.assertGreater(replay.update(self.folder, facts, 2027, set()), 0)
        first = (self.folder / "replay_2027.csv").read_text()
        self.assertEqual(replay.update(self.folder, facts, 2027, set()), 0)
        self.assertEqual((self.folder / "replay_2027.csv").read_text(), first)
        games = {row["game_id"] for row in replay.load(self.folder, 2027)}
        self.assertEqual(replay.compute(facts, 2027, games), [])
        before = ledger.load(self.folder)
        neptune = {"event_type": "settlement", "match_id": max(games), "projected_total": 210.4, "market_line": 208.5,
                   "probability_over": 0.61, "result": "LOSS"}
        (self.data / "predictions_ledger.jsonl").write_text(json.dumps(neptune) + "\n")
        theirs = {f.name: f.read_bytes() for f in self.data.iterdir() if f.is_file()}
        last = max(parse_time(f["tipoff"]) for f in facts)
        publish.build(self.folder, self.data, self.reports, last + timedelta(hours=14))
        index = json.loads((self.folder / "site/index.json").read_text())
        line = next(g for d in index["days"] for g in d["games"] if g["id"] == max(games))
        self.assertEqual((line["recomputed"], line["luna"], line["quotes"]), (True, None, 0))
        self.assertEqual(line["neptune"], {"total": 210.4, "line": 208.5, "over": 61.0, "result": "LOSS"})
        self.assertEqual(ledger.load(self.folder), before)
        self.assertEqual({f.name: f.read_bytes() for f in self.data.iterdir() if f.is_file()}, theirs)  # NEPTUNE's and LUNA's files are only read
        self.assertIn("Aucun résultat cette nuit", mail.build(self.folder, last + timedelta(hours=14))[1])

        lab = json.loads((self.folder / "site/lab.json").read_text())
        self.assertEqual({lab["games"][row[0]][0] for row in lab["players"]}, games)
        self.assertEqual({row[4] for row in lab["players"]}, {0})
        self.assertEqual({len(row) for row in lab["players"]}, {len(lab["columns"])})

    def test_a_forecast_made_in_time_replaces_the_recomputed_one(self):
        facts, teams = result(tipoff=TIPOFF)
        store.append(self.folder, "players", 2027, facts)
        store.append(self.folder, "teams", 2027, teams)
        self.assertNotIn("9000", {row["game_id"] for row in replay.compute(history() + facts, 2027, {"9000"})})
        _, line, _ = self.build(NOW + timedelta(hours=14))
        self.assertFalse(line["recomputed"])
        lab = json.loads((self.folder / "site/lab.json").read_text())
        self.assertEqual({row[4] for row in lab["players"]}, {1})
        self.assertTrue(all(len(row[11]) == 7 for row in lab["players"]))

    def test_mail(self):
        self.build(NOW)
        text = mail.build(self.folder, NOW)[1]
        for expected in ("1 match, dès 04:00", ">BOS</span>", "les intuitions arrivent dans le mail de 19h", "pas un conseil de pari"):
            self.assertIn(expected, text)
        self.assertNotIn("données anciennes", text)
        self.assertIn("données anciennes", mail.build(self.folder, NOW + timedelta(hours=7))[1])

    def test_evening_mail(self):
        self.build(NOW)
        pick = {"group": "props", "stat": "points", "name": "P1", "opponent": "NYK", "tipoff": TIPOFF.isoformat(), "line": 9.5, "side": "over", "chance": 0.55, "share": 100}
        mood = {"mood": "balanced", "mean": 8.0, "ahead": 0.55, "good": 80.0, "bad": -100.0, "picks": [pick]}
        day = json.loads((self.folder / "site/index.json").read_text())["today"]
        file = self.folder / "site/coach.json"
        file.write_text(json.dumps({"intuitions": {"live": [{"day": day, "moods": [mood]}]}}))
        subject, page, words = mail.evening(self.folder, NOW)
        self.assertRegex(subject, r"^JUPITER SOIR \d\d\.\d\d : 1 match, 1 intuition du Coach$")
        for expected in ("L'équilibrée", "100&nbsp;%</b> <b>P1</b>", "plus de 9,5 points<br>55&nbsp;% de chance", "Qui devrait gagner"):
            self.assertIn(expected, page)
        self.assertIn("100&nbsp;%</b> <b>P1</b>", mail.build(self.folder, NOW)[1])  # the morning e-mail ends with them too
        file.write_text("{}")
        self.assertIn("pas encore prêtes", mail.evening(self.folder, NOW)[2])
        self.assertIn("aucun match", mail.evening(self.folder, TIPOFF + timedelta(minutes=1))[0])  # nothing is proposed once a game has started

    def test_mail_judges_the_choices_of_coach(self):
        def line(name, side, won, night="2026-11-05", kind="CHOICE", chance=0.6, **more):
            return dict({"list": kind, "group": "props", "stat": "points", "name": name, "opponent": "NYK", "tipoff": night + "T23:00:00+00:00", "line": "9.5", "side": side,
                         "cost": "0.5", "coach": str(chance if side == "over" else 1 - chance), "edge": "0.1"}, **more), won, 12
        found = mail.choices([line("P1", "over", True), line("P2", "under", False), line("P3", "over", None), line("P4", "over", True, kind="WATCH")])
        self.assertEqual([(p["name"], p["won"], round(p["chance"], 2), p["night"]) for p in found], [("P1", True, 0.6, "2026-11-05"), ("P2", False, 0.6, "2026-11-05")])
        told = mail.sums(found)
        self.assertEqual((told["count"], told["won"], round(told["told"], 2), round(told["gain"], 6)), (2, 1, 1.2, 0.0))
        text = mail.summary(found, [], None) + mail.coach_card(found) + mail.trust(found, {})
        for expected in ("1/2", "✓</b> <b>P1</b>", "✗</b> <b>P2</b>", "</b> / 10 points", "</b> points, 9 au plus", ">50 %</b>", ">60 %</b>", "<b>2</b> / 300"):
            self.assertIn(expected, text)
        self.assertIn("<b>120</b>–99 ", mail.winners_card([{"home": "BOS", "away": "NYK", "score": [99.0, 120.0], "found": True}]))
        gains = mail.mood_card({"calm": {"gain": -20.0}, "bold": {"gain": 40.0}, "steady": {"gain": None}})
        self.assertEqual((gains.count("<tr>"), "−20&nbsp;%" in gains, "+40&nbsp;%" in gains), (2, True, True))
        self.assertNotRegex(text, "P3|P4")
        self.assertEqual(mail.what(line("BOS", "under", True, group="winner")[0]), ("<b>NYK</b>", "gagne le match"))


class Site(unittest.TestCase):
    def test_every_file_the_page_needs_exists(self):
        page, worker = (SITE / "index.html").read_text(), (SITE / "sw.js").read_text()
        wanted = set(re.findall(r'(?:src|href)="([\w./-]+\.(?:js|css|svg|json))(?:\?v=\d+)?"', page)) | set(re.findall(r"'([\w-]+\.\w+)'", worker))
        self.assertTrue(wanted >= {"app.js", "odds.js", "style.css"})
        self.assertEqual([name for name in wanted if not (SITE / name).exists()], [])
        # One number for the page, its files and its cache: a visitor never mixes two versions.
        self.assertEqual(set(re.findall(r"\?v=(\d+)", page)), set(re.findall(r"jupiter-v(\d+)", worker)))
        self.assertEqual(page.count("?v="), 4)
        json.loads((SITE / "manifest.json").read_text())
        self.assertEqual(json.loads((SITE / "replay.json").read_text())["games"], 347)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_live_box_score(self):
        side = lambda code, where, score: {"homeAway": where, "score": score, "team": {"id": code}}
        summary = {"header": {"competitions": [{"competitors": [side("1", "home", "50"), side("2", "away", "48")]}]},
                   "boxscore": {"teams": [{"team": {"id": "1"}, "statistics": [{"name": "totalRebounds", "displayValue": "20"},
                                                                               {"name": "threePointFieldGoalsMade-threePointFieldGoalsAttempted", "displayValue": "6-15"}]}],
                                "players": [{"team": {"id": "1"}, "statistics": [{"names": ["MIN", "PTS", "3PT", "REB"], "athletes": [
                                    {"athlete": {"id": "9"}, "stats": ["17", "12", "2-5", "4"]}, {"athlete": {"id": "8"}, "didNotPlay": True, "stats": []}]}]}]},
                   "plays": [{"period": {"number": 1}, "clock": {"displayValue": "6:00"}, "awayScore": 10, "homeScore": 12},
                             {"period": {"number": 2}, "clock": {"displayValue": "0.0"}, "awayScore": 48, "homeScore": 50}]}
        script = """const L=require(process.argv[1]),s=JSON.parse(require('fs').readFileSync(0));
        console.log(JSON.stringify({b:L.box(s),e:[L.elapsed(1,'12:00'),L.elapsed(3,'6:00'),L.elapsed(4,'30.0'),L.elapsed(5,'2:00')],f:L.finish(10,20,.75),empty:L.box({})}))"""
        done = subprocess.run(["node", "-e", script, str(SITE / "live.js")], input=json.dumps(summary), capture_output=True, text=True, check=True)
        answer = json.loads(done.stdout)
        self.assertEqual(answer["b"]["players"], {"9": {"minutes": 17, "values": [12, 4, 0, 2, 0, 0, 0]}})
        self.assertEqual(answer["b"]["teams"]["home"], [50, 20, 0, 6, 0, 0, 0])
        self.assertEqual(answer["b"]["track"], [[0.125, 10, 12], [0.5, 48, 50]])
        self.assertEqual((answer["e"][0], answer["e"][1], answer["e"][3], answer["f"]), (0, 0.625, 1, 15))
        self.assertEqual(answer["empty"], {"players": {}, "teams": {}, "track": []})

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_site_and_engine_give_the_same_chances(self):
        cases = [["player", stat, mean, line, model] for stat in odds.STATS for model in ("base", "candidate")
                 for mean, line in ((0.02, 0.5), (1.3, 1.5), (8.4, 7.5), (31.2, 24.5), (31.2, 45.5))]
        cases += [["team", stat, mean, line, "base"] for stat in projection.TARGETS for mean, line in ((8.2, 7.5), (44.0, 47.5), (113.0, 99.5))]
        cases += [["team", stat, mean, line, "candidate"] for stat in projection.TARGETS for mean, line in ((8.2, 7.5), (44.0, 47.5), (113.0, 99.5))]
        script = """const O=require(process.argv[1]),i=JSON.parse(require('fs').readFileSync(0));
        console.log(JSON.stringify({c:i.cases.map(c=>O.over(i.odds,...c)),b:O.best(i.rule,.6,.4,.44),r:O.range(i.odds,'player','points',20,'base'),t:O.total(i.odds,224,218.5)}))"""
        given = {"odds": odds.constants(BASE, CANDIDATE), "rule": {"fee": markets.FEE}, "cases": cases}
        done = subprocess.run(["node", "-e", script, str(SITE / "odds.js")], input=json.dumps(given), capture_output=True, text=True, check=True)
        answer = json.loads(done.stdout)
        for case, value in zip(cases, answer["c"]):
            kind, stat, mean, line, model = case
            self.assertAlmostEqual(value, odds.over(kind, stat, mean, line, BASE if model == "base" else TEAMS if kind == "team" else CANDIDATE), places=5, msg=str(case))
        self.assertAlmostEqual(answer["b"]["edge"], markets.best_side(0.6, 0.4, 0.44)[0])
        low, _, _, high = answer["r"]
        self.assertGreater(odds.over("player", "points", 20, low - 0.5, BASE), 0.9)
        self.assertLessEqual(odds.over("player", "points", 20, high + 0.5, BASE), 0.1)
        self.assertGreater(answer["t"], 0.5)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_simulation_follows_the_announced_chances(self):
        script = """const O=require(process.argv[1]),i=JSON.parse(require('fs').readFileSync(0)),n=20000;
        const run=O.simulate(i.odds,i.game,n,7),same=O.simulate(i.odds,i.game,50,7),again=O.simulate(i.odds,i.game,50,7);
        const share=f=>{let k=0;for(let j=0;j<n;j++)if(f(j))k++;return k/n;},[p,r,a]=run.lines[0];
        console.log(JSON.stringify({home:share(j=>run.home[j]>run.away[j]),total:share(j=>run.home[j]+run.away[j]>225.5),tie:share(j=>run.home[j]===run.away[j]),
          points:share(j=>p[j]>20.5),rebounds:share(j=>r[j]>8.5),sum:share(j=>p[j]+r[j]+a[j]>38.5),same:String(same.home)===String(again.home)}))"""
        game = {"home": 114.0, "away": 110.0, "model": "candidate", "players": [{"model": "candidate", "means": [21.0, 8.0, 5.0]}]}
        done = subprocess.run(["node", "-e", script, str(SITE / "odds.js")], input=json.dumps({"odds": odds.constants(BASE, CANDIDATE), "game": game}),
                              capture_output=True, text=True, check=True)
        got = json.loads(done.stdout)
        self.assertEqual((got["tie"], got["same"]), (0, True))
        self.assertAlmostEqual(got["home"], odds.home_wins(114, 110, TEAMS), delta=0.015)
        self.assertAlmostEqual(got["total"], odds.total_over(224, 225.5, TEAMS), delta=0.015)
        self.assertAlmostEqual(got["points"], odds.over("player", "points", 21, 20.5, CANDIDATE), delta=0.02)
        self.assertAlmostEqual(got["rebounds"], odds.over("player", "rebounds", 8, 8.5, CANDIDATE), delta=0.02)
        self.assertAlmostEqual(got["sum"], odds.over("player", odds.SUM, 34, 38.5, CANDIDATE), delta=0.02)


if __name__ == "__main__":
    unittest.main()
