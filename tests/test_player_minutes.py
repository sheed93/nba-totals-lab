import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from player_minutes import parse_players


class ParsePlayersTests(unittest.TestCase):
    def test_keeps_only_players_who_played(self):
        summary = {"boxscore": {"players": [{"team": {"abbreviation": "GS"}, "statistics": [{
            "names": ["MIN", "PTS"], "athletes": [
                {"athlete": {"id": "1", "displayName": "A"}, "stats": ["31", "20"]},
                {"athlete": {"id": "2", "displayName": "B"}, "didNotPlay": True, "stats": []}]}]}]}}
        self.assertEqual(parse_players(summary), {"GSW": {"1": [31.0, 20.0, "A"]}})


if __name__ == "__main__":
    unittest.main()
