"""Everything JUPITER said, night after night. Run: python -m unittest discover -s JUPITER/tests"""
import csv
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jupiter import coach, daily, ledger, mail  # noqa: E402

TIP = datetime(2026, 12, 2, 0, tzinfo=timezone.utc)  # the evening of 1 December in New York
BEFORE, AFTER = (TIP - timedelta(hours=2)).isoformat(), (TIP + timedelta(minutes=5)).isoformat()


def forecast(kind, subject, points, usual, at=BEFORE, model="jupiter-2.0-baseline", team="BOS"):
    row = dict.fromkeys(ledger.COLUMNS, "")
    row.update({"game_id": "g", "kind": kind, "subject_id": subject, "tipoff": TIP.isoformat(), "team": team, "points": points, "average_points": usual,
                "average_minutes": 12, "model_version": model, "recorded_at": at})
    return row


def seen(kind, group, subject, stat, line, side, cost):
    row = dict.fromkeys(coach.COLUMNS, "")
    return dict(row, list=kind, group=group, game_id="g", subject_id=subject, stat=stat, line=line, side=side, cost=cost, edge=0.02, tipoff=TIP.isoformat(), recorded_at=BEFORE)


def write(file, columns, rows):
    with file.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, [*columns, "recorded_at"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class Daily(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        blank = dict.fromkeys(daily.STATS)
        base = {"game_id": "g", "tipoff": TIP.isoformat(), "ingested_at": AFTER}
        self.players = [dict(base, player_id="a", status="PLAYED", stats=dict(blank, points=20)), dict(base, player_id="b", status="DNP", stats=dict(blank))]
        self.teams = [dict(base, team=t, stage="REGULAR", totals=dict(blank, points=p)) for t, p in (("BOS", 110), ("NYK", 100))]
        write(self.folder / "forecasts_2026-12.csv", ledger.COLUMNS, [
            forecast("player", "a", 12, 15), forecast("player", "a", 18, 15, model="jupiter-3.0-absences"),
            forecast("player", "a", 20, 15, at=AFTER, model="jupiter-3.0-absences"),  # too late: never counted
            forecast("player", "b", 9, 9), forecast("team", "BOS", 108, 112), forecast("team", "NYK", 104, 101, team="NYK")])
        write(self.folder / "coach_2026-12-01.csv", coach.COLUMNS, [
            seen("SEEN", "props", "a", "points", 17.5, "over", 0.5), seen("CHOICE", "props", "a", "points", 17.5, "over", 0.5),
            seen("SEEN", "props", "b", "points", 8.5, "over", 0.5), seen("SEEN", "total", "GAME", "total", 215.5, "over", 0.4)])

    def test_everything_is_counted_and_coach_apart(self):
        told = daily.report(self.folder, self.players, self.teams, TIP + timedelta(hours=5))
        night = told["nights"][0]
        self.assertEqual((night["day"], night["games"], night["winners"], night["absent"]), ("2026-12-01", 1, 1, 1))
        self.assertEqual((night["total_error"], night["margin_error"]), (2.0, 6.0))
        self.assertEqual(night["forecasts"]["player"]["stats"], {"points": {"figures": 1, "own": 2.0, "usual": 5.0, "closer": 1, "farther": 0}})
        self.assertEqual((night["forecasts"]["team"]["closer"], night["forecasts"]["team"]["farther"]), (0, 1))  # BOS is a tie
        market = night["market"]
        self.assertEqual([(market[k]["won"], market[k]["lines"], market[k]["gain"]) for k in ("all", "coach", "left")], [(1, 2, 0.05), (1, 1, 0.5), (0, 1, -0.4)])
        self.assertEqual(set(market["groups"]), {"props", "total"})
        self.assertEqual({k: v for k, v in night.items() if k != "day"}, told["all"])

    def test_mail_gives_the_totals(self):
        night = daily.report(self.folder, self.players, self.teams, TIP + timedelta(hours=5))["nights"][0]
        page = mail.whole_card(night, "Tout Jupiter")
        for expected in ("3 chiffres prévus", "1 plus justes que la moyenne (33&nbsp;%)", "2 paris possibles", "1 gagné (50 %). Il en fallait 45 %"):
            self.assertIn(expected, page)
        self.assertEqual(mail.whole_words(night), "Tout Jupiter : 1 chiffres sur 3 plus justes que la moyenne, 1 paris gagnés sur 2.")
        self.assertEqual((mail.whole_card(None, ""), mail.whole_words(None)), ("", ""))

    def test_nothing_finished(self):
        told = daily.report(self.folder, [], [], TIP)
        self.assertEqual((told["nights"], told["all"]), ([], None))


if __name__ == "__main__":
    unittest.main()
