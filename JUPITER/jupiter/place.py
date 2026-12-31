"""Who is missing, who takes the place: the account of one team before a game.

Everything adds up, in minutes and in points:
  usual team - what the absent bring + what the named teammates gain + rest of the squad = tonight
"Rest of the squad" is what remains, the opponent included; nothing is forced onto the players' own forecasts, because
doing so made them worse (README, "Cohérence"). Read only, for the site.
"""
from __future__ import annotations

from collections import defaultdict

NAMED = 6                       # teammates shown
OFTEN = 0.75                    # share of the team's games below which a player is back or new
GAIN_MINUTES, GAIN_POINTS = 1.0, 0.5
BRINGS = 1.0                    # minutes per team game below which an absent is not worth a line
MIN_GAMES = 5


def season_lines(facts):
    """{team: (games, {player: {"games", "minutes", "points", "name"}})}. `facts`: this season's, latest version."""
    games, people = defaultdict(set), defaultdict(dict)
    last = {}
    for fact in sorted((f for f in facts if f["status"] == "PLAYED" and f["stage"] == "REGULAR"), key=lambda f: f["tipoff"]):
        team, player = fact["team"], fact["player_id"]
        games[team].add(fact["game_id"])
        line = people[team].setdefault(player, {"games": 0, "minutes": 0.0, "points": 0.0, "name": fact["player_name"]})
        line["games"] += 1
        line["minutes"] += fact["seconds"] / 60
        line["points"] += fact["stats"]["points"] or 0
        last[player] = team
    return {team: (len(games[team]), {p: line for p, line in lines.items()}, {p for p in lines if last[p] == team}) for team, lines in people.items()}


def account(lines, out, players, tonight):
    """`lines`: season_lines()[team]; `out`: ids announced out; `players`: published rows of the team; `tonight`: points forecast."""
    if not lines or lines[0] < MIN_GAMES or tonight is None:
        return None
    games, people, present = lines
    usual = {k: sum(line[k] for line in people.values()) / games for k in ("minutes", "points")}
    missing = []
    for player in sorted(out & present):
        line = people[player]
        if line["minutes"] / games >= BRINGS:
            missing.append({"id": player, "name": line["name"], "games": line["games"],
                            "minutes": round(line["minutes"] / line["games"], 1), "points": round(line["points"] / line["games"], 1),
                            "brings": [round(line["minutes"] / games, 1), round(line["points"] / games, 1)]})
    missing.sort(key=lambda p: (-p["brings"][1], p["name"]))
    takers = []
    for p in players:
        if p["listed"] or not p["candidate"]:
            continue
        line = people.get(p["id"], {"games": 0, "minutes": 0.0, "points": 0.0})
        after, before = (p["minutes"][1], p["candidate"][0]), (p["average_minutes"], p["average"][0])
        # Back from injury or new in the team: the season's team did without him most nights.
        back = line["games"] / games < OFTEN
        start = (line["minutes"] / games, line["points"] / games) if back else before
        gain = [round(after[i] - start[i], 1) for i in (0, 1)]
        if gain[0] >= GAIN_MINUTES and gain[1] >= GAIN_POINTS:
            takers.append({"id": p["id"], "name": p["name"], "games": line["games"], "back": back, "gain": gain,
                           "minutes": [round(before[0], 1), round(after[0], 1)], "points": [round(before[1], 1), round(after[1], 1)]})
    takers = sorted(takers, key=lambda p: (-p["gain"][0], p["name"]))[:NAMED] if missing else []
    out = {"games": games, "out": missing, "takers": takers, "maybe": [p["name"] for p in players if p["listed"] == "Day-To-Day"]}
    for i, key in enumerate(("minutes", "points")):
        start, end = round(usual[key], 1), round(usual[key] if key == "minutes" else tonight, 1)
        lost = round(sum(p["brings"][i] for p in missing), 1)
        taken = round(sum(p["gain"][i] for p in takers), 1)
        out[key] = {"usual": start, "lost": lost, "taken": taken, "rest": round(end - start + lost - taken, 1), "tonight": end}
    return out
