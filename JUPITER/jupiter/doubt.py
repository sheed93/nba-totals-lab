"""Do the players announced as uncertain really play? Counted from the archived announcements.

LUNA and the player engines suppose one chance in two. This only measures it: the
assumption changes when the count proves it wrong, and with the owner's agreement.
"""
from __future__ import annotations

import json
from collections import defaultdict

from .absences import chance_to_play, DOUBTFUL
from .facts import parse_time
from .ledger import EASTERN, MIN_LISTED_MINUTES

REQUIRED = 100                  # announcements before the verdict is read; fixed on 31.12.2026


def announcements(file):
    """{team: [(captured, players)]}, oldest first."""
    out = defaultdict(list)
    if file.exists():
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                out[row["team"]].append((parse_time(row["captured_at"]), row["players"]))
    return {team: sorted(rows, key=lambda r: r[0]) for team, rows in out.items()}


def count(reports, facts, team_rows):
    """{"all" and each word: [announced, played]} over finished games. `facts`, `team_rows`: latest versions."""
    totals, seen = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0, 0])
    present = set()
    for (game, player), fact in facts.items():
        if fact["status"] == "PLAYED":
            present.add((game, player))
            totals[player][0] += fact["seconds"] / 60
            totals[player][1] += 1
    for (game, team), row in team_rows.items():
        tipoff = parse_time(row["tipoff"])
        known = [players for captured, players in reports.get(team, []) if captured < tipoff]
        if not known:
            continue
        for p in known[-1]:
            minutes, games = totals.get(str(p.get("id")), (0, 0))
            if not games or minutes / games < MIN_LISTED_MINUTES:
                continue
            if chance_to_play({"status": p["status"], "return_date": p.get("return_date")}, tipoff.astimezone(EASTERN).date().isoformat()) != DOUBTFUL:
                continue
            for key in {"all", p.get("word") or "all"}:
                seen[key][0] += 1
                seen[key][1] += (game, str(p["id"])) in present
    return dict(seen)


def report(counts):
    announced, played = counts.get("all", (0, 0))
    out = {"announced": announced, "played": played, "required": REQUIRED, "assumed": DOUBTFUL, "status": "WAITING",
           "words": {k: list(v) for k, v in sorted(counts.items()) if k != "all"}}
    if announced:
        share, z = played / announced, 1.96     # Wilson interval: honest even with few cases
        middle = (share + z * z / (2 * announced)) / (1 + z * z / announced)
        half = z * (share * (1 - share) / announced + z * z / (4 * announced ** 2)) ** 0.5 / (1 + z * z / announced)
        out.update(share=round(share, 3), low=round(middle - half, 3), high=round(middle + half, 3))
        if announced >= REQUIRED:
            out["status"] = "KEEP" if middle - half <= DOUBTFUL <= middle + half else "CHANGE"
    return out
