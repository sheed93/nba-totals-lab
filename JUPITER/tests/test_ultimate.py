"""The ultimate intuition and its watcher. Run: python -m unittest discover -s JUPITER/tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import watch  # noqa: E402
from jupiter import intuition, ledger, mail, ultimate  # noqa: E402
from test_intuition import NOW, box, item, score  # noqa: E402

DAY, FIRST = "2026-12-01", NOW + timedelta(hours=5)
NIGHTS = {DAY: {"g": FIRST}}


class Ultimate(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())

    def run_at(self, minutes, items, nights=NIGHTS):
        now = NOW + timedelta(minutes=minutes)
        pools, lines = ultimate.look(items, nights, now)
        written = ultimate.save(self.folder, pools, lines, now)
        return ultimate.live(self.folder, nights, now)[0], written

    def names(self, night):
        return {p["name"] for p in night["picks"]}

    def test_waits_for_two_hours_then_keeps_what_comes_back(self):
        steady, flash = item("a", 0.6, 0.5), item("b", 0.7, 0.5)
        gone = dict(flash, edge=-0.01)
        for minutes in range(0, 120, 5):
            self.assertEqual(self.run_at(minutes, [steady, gone])[0]["picks"], [])
        night, written = self.run_at(120, [steady, flash])
        self.assertEqual((self.names(night), written, night["slots"]), ({"a"}, 1, 25))
        self.assertEqual((night["picks"][0]["seen"], night["picks"][0]["slots"], night["picks"][0]["share"]), (25, 25, 100))
        # Dropped as soon as the last price is bad: the former version is taken back.
        night, written = self.run_at(125, [dict(steady, edge=-0.01), gone])
        self.assertEqual((night["picks"], written), ([], 1))
        self.assertEqual(ultimate.report(self.folder, [], [], NOW + timedelta(days=1))["nights"], [])
        self.assertEqual(self.run_at(130, [dict(steady, edge=-0.01), gone])[1], 0)

    def test_two_jobs_at_the_same_time_count_once_and_a_moved_line_is_the_same_pick(self):
        for minutes in (0, 1, 2, 60, 61):
            self.run_at(minutes, [item("a", 0.6, 0.5)])
        self.run_at(90, [item("a", 0.6, 0.5)])
        night, _ = self.run_at(120, [dict(item("a", 0.6, 0.5), line=11.5)])
        self.assertEqual([(p["seen"], p["slots"], p["line"]) for p in night["picks"]], [(4, 4, 11.5)])

    def test_a_game_that_opens_late_is_counted_from_its_opening(self):
        first, late = item("a", 0.6, 0.5), item("z", 0.6, 0.5)
        for minutes in range(0, 120, 30):
            self.run_at(minutes, [first])
        for minutes in range(120, 239, 30):
            night, _ = self.run_at(minutes, [first, late])
        self.assertEqual(self.names(night), {"a"})
        for minutes in (235, 239):
            night, _ = self.run_at(minutes, [first, late])
        self.assertEqual(self.names(night), {"a"})  # less than two hours for the late one

    def test_shares(self):
        many = [item(f"p{i}", 0.52 + i / 100, 0.5, stat=("points", "rebounds")[i % 2]) for i in range(9)]
        for minutes in (0, 30, 60, 120):
            night, _ = self.run_at(minutes, many)
        self.assertEqual((len(night["picks"]), sum(p["share"] for p in night["picks"])), (ultimate.MAX_PICKS, 100))
        self.assertEqual(self.names(night), {"p4", "p5", "p6", "p7", "p8"})

    def test_locked_one_hour_before_the_first_game_and_judged_like_the_others(self):
        items = [item("a", 0.6, 0.5), item("b", 0.6, 0.5)]
        for minutes in (0, 60, 120, 180, 239):
            before, _ = self.run_at(minutes, items)
        self.assertEqual(before["lock"], (FIRST - timedelta(hours=1)).isoformat())
        files = {f.name: f.read_text() for f in self.folder.iterdir()}
        after, written = self.run_at(240, [item("c", 0.8, 0.5)])
        self.assertEqual((after["picks"], written), (before["picks"], 0))
        self.assertEqual({f.name: f.read_text() for f in self.folder.iterdir()}, files)
        told = ultimate.publish(self.folder, NIGHTS, [box("a", 20), box("b", 5)], score("a") + score("b"), NOW + timedelta(days=1))
        self.assertEqual((told["nights"][0]["moods"]["ultimate"]["gain"], told["score"]["ultimate"]["nights"], told["live"]), (0.0, 1, []))
        self.assertEqual(told["checkpoints"]["ultimate"]["50"]["left"], 49)

    def test_a_night_starts_when_the_one_before_is_over(self):
        nights = {DAY: {"g": FIRST, "h": FIRST + timedelta(hours=3)}, "2026-12-02": {"k": FIRST + timedelta(days=1)}}
        end = FIRST + timedelta(hours=6)
        self.assertEqual(ultimate.open_nights(nights, NOW), [DAY])
        self.assertEqual(ultimate.open_nights(nights, FIRST), [])
        self.assertEqual(ultimate.open_nights(nights, FIRST, early=True), ["2026-12-02"])
        self.assertEqual(ultimate.open_nights(nights, end), ["2026-12-02"])
        self.assertEqual(watch.pause(end - timedelta(minutes=30), nights, False), 1800)
        self.assertIsNone(watch.pause(end - timedelta(hours=2), nights, False))
        self.assertEqual(watch.pause(NOW + timedelta(minutes=2), nights, False), 180)
        self.assertEqual(watch.pause(FIRST - timedelta(minutes=63), nights, False), 90)  # the last pass, just before the lock

    def test_the_five_others_do_not_see_it(self):
        items = [item(n, 0.6, 0.5) for n in "abc"]
        alone = intuition.speak(self.folder, items, [], NOW)[0]
        for minutes in (0, 60, 90, 120):
            self.run_at(minutes, items)
        self.assertEqual(intuition.propose(intuition.pool(items)), alone["live"][0]["moods"])
        self.assertEqual(set(intuition.report(self.folder, [], [], NOW)["nights"][0]["moods"]), {m["mood"] for m in alone["live"][0]["moods"]})

    def test_mail(self):
        for minutes in (0, 60, 120, 239):
            self.run_at(minutes, [item("a", 0.6, 0.5)])
        late = NOW + timedelta(minutes=245)
        ultimate.publish(self.folder, NIGHTS, [], [], late)
        self.assertEqual(mail.ultimate_time(self.folder, NOW), FIRST - timedelta(minutes=45))
        subject, page, words = mail.ultimate(self.folder, late)
        self.assertEqual(subject, "JUPITER - L'ultime")
        self.assertRegex(words, r"^L'ultime est bloquée : 1 pari, choisis sur 4 calculs\. Premier match à \d\d:\d\d\.$")
        for expected in ("<b>a</b>", "plus de 10,5 points", "vu dans 100&nbsp;% des calculs", "100&nbsp;%"):
            self.assertIn(expected, page)
        self.assertIn("pas encore bloquée", mail.ultimate(self.folder, NOW + timedelta(minutes=200))[2])
        self.assertIsNone(mail.ultimate_time(self.folder, FIRST))
        for file in self.folder.glob("*.csv"):
            file.unlink()
        ultimate.publish(self.folder, NIGHTS, [], [], late)
        self.assertIn("Pas d'ultime ce soir", mail.ultimate(self.folder, late)[2])


class Watch(unittest.TestCase):
    """The whole loop on a real git branch, with a clock that jumps instead of waiting."""

    def test_from_the_first_pass_to_the_lock(self):
        root = Path(tempfile.mkdtemp())

        def git(*words, at=root / "code"):
            return subprocess.run(["git", "-C", str(at), "-c", "user.name=t", "-c", "user.email=t@t", *words], check=True, capture_output=True, text=True).stdout
        subprocess.run(["git", "init", "-q", "--bare", str(root / "origin")], check=True)
        subprocess.run(["git", "clone", "-q", str(root / "origin"), str(root / "code")], check=True, capture_output=True)
        git("config", "user.name", "t"), git("config", "user.email", "t@t")
        folder = root / "code" / "data" / "jupiter"
        folder.mkdir(parents=True)
        (folder / "quality.json").write_text(json.dumps({"generated_at": NOW.isoformat()}))
        rows = [",".join([*ledger.COLUMNS, "recorded_at"])]
        for version in ("jupiter-2.0-baseline", "jupiter-3.0-absences"):
            row = dict.fromkeys(ledger.COLUMNS, "10")
            row.update(game_id="g", kind="player", subject_id="7", name="Al Pha", tipoff=FIRST.isoformat(), team="BOS", opponent="NYK", is_home="0", listed="", points="20", model_version=version)
            rows.append(",".join([*row.values(), NOW.isoformat()]))
        (folder / "forecasts_2026-12.csv").write_text("\n".join(rows) + "\n")
        git("checkout", "-q", "-b", "data"), git("add", "-A"), git("commit", "-qm", "data"), git("push", "-q", "origin", "data")

        time, real = [NOW], watch.Branch

        def fetch(download, kind):
            if kind != "points":
                return []
            return [{"slug": f"nba-bos-nyk-{DAY}-points", "question": "Al Pha: points", "bestBid": 0.5, "bestAsk": 0.52, "line": 17.5, "id": 1,
                     "outcomes": '["Over", "Under"]', "acceptingOrders": True, "liquidityNum": 1, "volumeNum": 1}]

        def sleep(seconds):
            time[0] += timedelta(seconds=seconds)
        with mock.patch.object(watch, "clock", lambda: time[0].replace(microsecond=0)), mock.patch.object(watch.markets, "fetch", fetch), \
                mock.patch.object(watch.time, "sleep", sleep), mock.patch.object(watch, "Branch", lambda: real(root / "code")), mock.patch("builtins.print"):
            self.assertEqual(watch.main(), 0)
        self.assertLess(time[0], FIRST - timedelta(minutes=50))
        told = json.loads(git("show", "data:data/jupiter/site/ultimate.json", at=root / "origin"))
        night = told["live"][0]
        self.assertEqual((night["day"], [p["name"] for p in night["picks"]], night["picks"][0]["share"]), (DAY, ["Al Pha"], 100))
        self.assertGreaterEqual(night["slots"], 47)
        self.assertTrue(timedelta(0) < datetime.fromisoformat(night["lock"]) - datetime.fromisoformat(night["last_pass"]) <= timedelta(seconds=90))
        self.assertEqual(night["picks"][0]["seen"], night["slots"])


if __name__ == "__main__":
    unittest.main()
