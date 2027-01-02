"""THE BRIDGE: what JUPITER could take from VENUS, written before each game and judged beside JUPITER.

On 1,432 replayed games VENUS is closer than JUPITER on the total (-0.37 point in 2025-26, -0.43 in
2026-27). JUPITER keeps its own split between the teams; the bridge moves its points by 75 % towards
VENUS. It changes nothing in JUPITER: a verdict at 200 then 400 games decides (see README).
"""
from __future__ import annotations

import csv
from collections import defaultdict

from jupiter import duel, ledger, odds, projection, teams
from jupiter.facts import parse_time
from jupiter.scoring import mean, summarize
from jupiter.store import latest

from .coach import split, voices

VERSION, SHARE, MOVE = "bridge-1.0", 0.75, 0.3
CHECKPOINTS = (200, 400)        # games; fixed on 02.01.2027 before the first one
WHO = ("jupiter", "venus", "bridge")
COLUMNS = ("game_id", "tipoff", "home", "away", "jupiter_home", "jupiter_away", "venus_home", "venus_away", "bridge_home", "bridge_away", "version", "recorded_at")


def load(folder):
    rows = []
    for file in sorted(folder.glob("bridge_*.csv")):
        with file.open(encoding="utf-8", newline="") as handle:
            rows += csv.DictReader(handle)
    return rows


def record(folder, data, rows, now):
    """`rows`: JUPITER's forecasts of this pass. Appends what is new or has moved."""
    sides, games = defaultdict(dict), {}
    for row in rows:
        if row["kind"] == "team" and parse_time(row["tipoff"]) > now:
            sides[row["game_id"]][row["model_version"], row["team"]] = float(row["points"])
            if int(row["is_home"]):
                games[row["game_id"]] = row["tipoff"], row["team"], row["opponent"]
    known, said, files = {r["game_id"]: r for r in load(folder)}, voices(data, now), defaultdict(list)
    for game, (tipoff, home, away) in sorted(games.items()):
        own = next(([sides[game][m, t] for t in (home, away)] for m in (teams.MODEL_VERSION, projection.MODEL_VERSION)
                    if {(m, home), (m, away)} <= sides[game].keys()), None)
        if not own or game not in said:
            continue
        theirs = split(said[game]["total"], said[game]["margin"])
        figures = [*own, *theirs, *((1 - SHARE) * j + SHARE * v for j, v in zip(own, theirs))]
        old = known.get(game)
        if not old or old["tipoff"] != tipoff or any(abs(float(old[k]) - v) >= MOVE for k, v in zip(COLUMNS[4:10], figures)):
            files[folder / f"bridge_{parse_time(tipoff):%Y-%m}.csv"].append([game, tipoff, home, away, *(round(v, 2) for v in figures), VERSION, now.isoformat()])
    for file, lines in files.items():
        new = not file.exists()
        with file.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            if new:
                writer.writerow(COLUMNS)
            writer.writerows(lines)
    return sum(map(len, files.values()))


def report(folder, team_rows, now):
    """Errors of the three on the same games, and the coming games."""
    seen = latest("teams", team_rows)
    official, coming = {}, {}
    for row in load(folder):
        done = seen.get((row["game_id"], row["home"])), seen.get((row["game_id"], row["away"]))
        if all(done):
            if parse_time(row["recorded_at"]) < parse_time(done[0]["tipoff"]):
                official[row["game_id"]] = row, [d["totals"]["points"] for d in done]
        elif parse_time(row["tipoff"]) > now:
            coming[row["game_id"]] = row

    def points(row, who):
        return [float(row[f"{who}_{side}"]) for side in ("home", "away")]

    def compare(games):
        teams_, totals = defaultdict(list), defaultdict(list)
        for row, real in games:
            gaps = {who: [a - b for a, b in zip(points(row, who), real)] for who in WHO}
            teams_[row["game_id"]] += [(abs(b), abs(j)) for b, j in zip(gaps["bridge"], gaps["jupiter"])]
            totals[row["game_id"]].append((abs(sum(gaps["bridge"])), abs(sum(gaps["jupiter"]))))
        return summarize({"team": teams_, "total": totals}, names=("bridge", "jupiter"))

    games = sorted(official.values(), key=lambda g: (g[0]["tipoff"], g[0]["game_id"]))
    checks = {str(n): "WAITING" if len(games) < n else "BETTER" if compare(games[:n])["team"]["difference_95"][1] < 0 else "NOT PROVEN" for n in CHECKPOINTS}
    score = {who: {"team": round(mean(abs(a - b) for r, real in games for a, b in zip(points(r, who), real)), 2),
                   "total": round(mean(abs(sum(points(r, who)) - sum(real)) for r, real in games), 2)} for who in WHO} if games else None
    return {"version": VERSION, "share": SHARE, "generated_at": now.isoformat(), "games": len(games), "score": score, "checkpoints": checks,
            "against": compare(games) if games else None,
            "coming": [{"id": r["game_id"], "tipoff": r["tipoff"], "home": r["home"], "away": r["away"], **{who: points(r, who) for who in WHO}}
                       for r in sorted(coming.values(), key=lambda r: (r["tipoff"], r["game_id"]))]}
