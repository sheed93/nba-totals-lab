"""Run from the repository root: python -m unittest discover -s JUPITER/tests"""
import re
import sqlite3
import sys
import tempfile
import unittest
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from jupiter import facts as F  # noqa: E402
from jupiter import stats as S  # noqa: E402
from jupiter.archive import Archive  # noqa: E402
from jupiter.espn import read_rows  # noqa: E402
from jupiter.projection import MIN_GAMES, TARGETS, Projector  # noqa: E402

START = datetime(2026, 10, 21, 23, tzinfo=timezone.utc)
LATER = "2027-06-30T00:00:00Z"


def row(player, game, team, opponent, day=0, start=START, **changes):
    base = {"athlete_id": player, "athlete_display_name": f"P{player}", "game_id": game,
            "game_date_time": start + timedelta(days=day), "team_abbreviation": team,
            "opponent_team_abbreviation": opponent, "home_away": "home" if team == "BOS" else "away",
            "starter": True, "minutes": 48.0, "did_not_play": False, "points": 20.0, "rebounds": 9.0,
            "assists": 5.0, "three_point_field_goals_made": 2.0, "steals": 1.0, "blocks": 1.0, "turnovers": 2.0,
            "offensive_rebounds": 2.0, "defensive_rebounds": 7.0, "field_goals_made": 8.0,
            "field_goals_attempted": 16.0, "three_point_field_goals_attempted": 5.0, "free_throws_made": 2.0,
            "free_throws_attempted": 2.0, "fouls": 2.0}
    return {**base, **changes}


def season(games=12, start=START, first=1000, ingested=LATER):
    rows = [row(p + (0 if team == "BOS" else 10), first + g, team, other, g, start)
            for g in range(games) for team, other in (("BOS", "NYK"), ("NYK", "BOS")) for p in range(1, 6)]
    facts, rejected = read_rows(rows, ingested_at=ingested)
    assert not rejected
    return facts


class Records(unittest.TestCase):
    def test_minutes(self):
        self.assertEqual(F.parse_minutes("13:60"), 14 * 60)
        self.assertEqual(F.parse_minutes("13:59"), 13 * 60 + 59)
        self.assertEqual(F.parse_minutes(31.0), 31 * 60)
        self.assertIsNone(F.parse_minutes(float("nan")))
        for bad in ("13:61", "-1:00", -3, 90, "inf", True):
            with self.assertRaises(ValueError):
                F.parse_minutes(bad)

    def test_ids(self):
        self.assertEqual([F.espn_id(v) for v in (12, "12", 12.0)], ["12"] * 3)
        for bad in (None, "", 12.5, float("nan"), "12.0", "abc", 0, True):
            with self.assertRaises(ValueError):
                F.espn_id(bad)

    def test_bad_rows_are_reported_not_repaired(self):
        rows = [row(1, 1, "BOS", "LON"), row(2, 1, "BOS", "NYK", points=-1.0),
                row(3, 1, "BOS", "NYK", field_goals_made=20.0), row(4, 1, "BOS", "NYK", did_not_play=True),
                row(5, 1, "BOS", "NYK")]
        facts, rejected = read_rows(rows, ingested_at=LATER)
        self.assertEqual([f["player_id"] for f in facts], ["5"])
        self.assertEqual(len(rejected), 4)

    def test_absent_player_has_no_statistics(self):
        facts, _ = read_rows([row(1, 1, "BOS", "NYK", did_not_play=True, minutes=None, points=0.0)], ingested_at=LATER)
        self.assertEqual(facts[0]["status"], "DID_NOT_PLAY")
        self.assertIsNone(facts[0]["stats"]["points"])

    def test_team_codes_match_neptune(self):
        source = (ROOT.parent / "engine" / "quant_pipeline.py").read_text(encoding="utf-8")
        mapping = dict(re.findall(r'"(\w+)":"(\w+)"', re.search(r"^ESPN_TO_NBA=\{(.*?)\}", source, re.M).group(1)))
        codes = set(re.findall(r'"([A-Z]{3})":\[', re.search(r"^ALIASES=\{(.*)\}", source, re.M).group(1)))
        self.assertEqual(F.ESPN_TO_NBA, mapping)
        self.assertEqual(F.TEAMS, codes)


class KnownFacts(unittest.TestCase):
    def test_history_imported_later_is_usable_in_replay_only(self):
        facts = season(3)
        cutoff = START + timedelta(days=1, hours=12)
        self.assertEqual(F.known_facts(facts, cutoff), [])
        known = F.known_facts(facts, cutoff, replay=True)
        self.assertEqual({f["game_id"] for f in known}, {"1000", "1001"})
        self.assertEqual({f["basis"] for f in known}, {"RECONSTRUCTED"})

    def test_no_future_or_unfinished_game(self):
        facts = season(3)
        self.assertEqual(F.known_facts(facts, START, replay=True), [])
        self.assertEqual(F.known_facts(facts, START + timedelta(hours=3), replay=True), [])

    def test_really_seen_version_wins_and_correction_does_not_leak(self):
        first = read_rows([row(1, 1, "BOS", "NYK", points=20.0)], ingested_at="2026-10-22T06:00:00Z")[0]
        fixed = read_rows([row(1, 1, "BOS", "NYK", points=22.0)], ingested_at="2026-10-25T06:00:00Z")[0]
        before = F.known_facts(first + fixed, "2026-10-23T00:00:00Z", replay=True)
        after = F.known_facts(first + fixed, "2026-10-26T00:00:00Z", replay=True)
        self.assertEqual([f["stats"]["points"] for f in before + after], [20.0, 22.0])


class Statistics(unittest.TestCase):
    def test_profile_keeps_one_season(self):
        facts = season(12) + season(20, START - timedelta(days=365), 500)
        self.assertEqual(S.player_profile(facts, 1, 2027)["season_total"]["games"], 12)

    def test_advanced_metrics_come_out_of_the_same_facts(self):
        values = S.advanced(season(4), 1, 2027)
        self.assertNotIn(None, values.values())
        self.assertAlmostEqual(values["usage"], 0.2)
        self.assertAlmostEqual(values["rebound_share"], 0.1)
        self.assertAlmostEqual(values["assist_share"], 5 / 32)
        self.assertAlmostEqual(values["team_pace"], 5 * (16 + 0.88 - 2 + 2))

    def test_partial_team_total_is_withheld(self):
        facts, _ = read_rows([row(1, 1, "BOS", "NYK"), row(2, 1, "BOS", "NYK", assists=None)], ingested_at=LATER)
        box = S.team_games(facts)["1", "BOS"]["totals"]
        self.assertIsNone(box["assists"])
        self.assertEqual(box["points"], 40)


class Projections(unittest.TestCase):
    def test_constant_history_projects_itself(self):
        projector = Projector(season(15), START + timedelta(days=20), replay=True)
        player, team = projector.player(1, "NYK"), projector.team("BOS", "NYK")
        self.assertAlmostEqual(player["minutes"], 48)
        self.assertAlmostEqual(player["means"]["points"], 20)
        self.assertAlmostEqual(team["means"]["points"], 100)
        self.assertEqual(set(player["means"]), set(TARGETS))

    def test_later_games_change_nothing(self):
        cutoff = START + timedelta(days=11, hours=12)
        short, full = season(12), season(30)
        for fact in full[len(short):]:
            fact["stats"]["points"] = 90.0
        one, two = Projector(short, cutoff, replay=True), Projector(full, cutoff, replay=True)
        self.assertEqual(one.player(1, "NYK"), two.player(1, "NYK"))
        self.assertEqual(one.team("BOS", "NYK"), two.team("BOS", "NYK"))

    def test_small_sample_is_refused(self):
        projector = Projector(season(MIN_GAMES - 1), START + timedelta(days=20), replay=True)
        self.assertFalse(projector.player(1, "NYK")["available"])
        self.assertFalse(projector.team("BOS", "NYK")["available"])


class Storage(unittest.TestCase):
    def test_append_only_idempotent_and_closed(self):
        with tempfile.TemporaryDirectory() as folder, warnings.catch_warnings():
            warnings.simplefilter("error", ResourceWarning)
            archive, facts = Archive(Path(folder) / "jupiter.sqlite3"), season(2)
            bad = [{"row": 0, "reason": "test"}]
            self.assertTrue(archive.add(b"raw", facts, bad, source="test", ingested_at=LATER))
            self.assertFalse(archive.add(b"raw", facts, bad, source="test", ingested_at=LATER))
            self.assertEqual(archive.facts(), facts)
            self.assertEqual(archive.audit(), {"payloads": 1, "facts": 20, "rejected": 1, "corrupt": []})
            db = sqlite3.connect(archive.path)
            try:
                for query in ("DELETE FROM facts", "UPDATE payloads SET source='x'"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(query)
            finally:
                db.close()

    def test_failed_import_leaves_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            archive, facts = Archive(Path(folder) / "jupiter.sqlite3"), season(1)
            with self.assertRaises(sqlite3.IntegrityError):
                archive.add(b"raw", facts + facts[:1], [], source="test", ingested_at=LATER)
            self.assertEqual(archive.audit()["payloads"], 0)


if __name__ == "__main__":
    unittest.main()
