"""LUNA 1.1, beside LUNA 1.0: a star weighs more, and each player has his own influence.

An absence does not remove the points of a player, his teammates make up for most of them:
96 % for an 8-12 point scorer, 80 % above 25 points (7,419 missed games, 2024-25 to 2026-27).
Three effects on the total of a game, for each player missing or back tonight:
- star: grows with the square of his usual points;
- protection: his usual blocks, as in LUNA 1.0;
- personal: what the totals really did in the past games without him, compared with VENUS
  without LUNA. Pulled strongly towards zero while he has missed few games.

Recorded before every game, judged at 200 games. It never changes NEPTUNE's total.
data/luna_influence.json is the memory of the personal effect, extended once a day.
"""
from __future__ import annotations

import json
from collections import defaultdict

VERSION = "luna-1.1"
FILE = "luna_influence.json"
# Points on the total. Fitted by study_1_1.py on 2024-25 and 2025-26.
STAR, PROTECTION, PERSONAL = -0.100, 1.695, 0.260
CALM = 25                   # games of doubt added to every player's record
REGULAR = 18                # usual minutes needed for a personal effect
COUNTED = 0.3               # smaller changes teach nothing about a player
WARMUP = 10                 # games of each team before a season teaches anything
FIRST_SEASON = 2025


def personal(record):
    weight, total = record
    return total / (weight + CALM)


def features(gaps, people):
    """(star, blocks, personal) summed over the players of both teams."""
    star = sum(gap * usual["points"] ** 2 / 20 for _, gap, _, usual in gaps)
    blocks = sum(gap * usual["blocks"] for _, gap, _, usual in gaps)
    own = sum(gap * personal(people[player]) for player, gap, minutes, _ in gaps if minutes >= REGULAR and player in people)
    return star, blocks, own


def effect(gaps, people):
    return sum(weight * value for weight, value in zip((STAR, PROTECTION, PERSONAL), features(gaps, people)))


def learn(people, gaps, surprise):
    """`surprise`: real total - what VENUS expected without LUNA."""
    for player, gap, _, _ in gaps:
        if abs(gap) > COUNTED:
            weight, total = people.get(player, (0.0, 0.0))
            people[player] = (weight + gap * gap, total + gap * surprise)


def load(data):
    """{player_id: (weight, total)}, or None when the memory does not exist yet."""
    file = data / FILE
    if not file.exists():
        return None
    state = json.loads(file.read_text(encoding="utf-8"))
    return {player: tuple(record) for player, record in state["people"].items()} if state.get("version") == VERSION else None


def past_games(folder, year, done=frozenset()):
    """Finished games of a season not in `done`, day by day: (day, [(game, home, away, forecast or None, gaps)])."""
    import venus
    replay, days, count = venus.Replay(folder, year), defaultdict(dict), defaultdict(int)
    for line in replay.lines:
        days[line["day"]].setdefault(line["game"], {})[line["home"]] = line
    for day, games in sorted(days.items()):
        found = []
        for game, pair in sorted(games.items()):
            home, away = pair[True], pair[False]
            ready = min(count[home["team"]], count[away["team"]]) >= WARMUP
            if game not in done:
                forecast = replay.forecast(game, home["team"], away["team"], day) if ready else None
                gaps = []
                if forecast:
                    for team in (home["team"], away["team"]):
                        known = {p for key in replay.memory.lens.rotation.team_games[team] for p in replay.memory.lens.rotation.present[key, team]}
                        gaps += replay.memory.lens.gaps(team, {p: float(p in replay.played[game]) for p in known})
                found.append((game, home, away, forecast, gaps))
            count[home["team"]] += 1
            count[away["team"]] += 1
        if found:
            yield day, found


def update(data, last_season):
    """Learn from the games finished since the last run. Returns how many were read."""
    file, folder = data / FILE, data / "jupiter"
    state = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if state.get("version") != VERSION:
        state = {"version": VERSION, "games": [], "people": {}}
    people, done, read = dict(state["people"]), set(state["games"]), 0
    for year in range(FIRST_SEASON, last_season + 1):
        for _, games in past_games(folder, year, done):
            for game, home, away, forecast, gaps in games:
                if forecast:
                    learn(people, gaps, home["points"] + away["points"] - forecast["level"] - forecast["matchup"])
                done.add(game)
                read += 1
    if read:
        people = {player: [round(weight, 4), round(total, 3)] for player, (weight, total) in sorted(people.items())}
        file.write_text(json.dumps({"version": VERSION, "games": sorted(done), "people": people}, separators=(",", ":")) + "\n", encoding="utf-8")
    return read
