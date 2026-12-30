"""Season files in data/jupiter: players_<season>.csv and teams_<season>.csv.

Append-only: a corrected row is added as a new version, the old one stays. The
version seen at a given date can therefore always be found again.
"""
from __future__ import annotations

import csv

from .facts import STATS, season_of, parse_time

PLAYER = ("game_id", "tipoff", "stage", "team", "opponent", "is_home", "player_id", "player_name", "started",
          "status", "seconds")
TEAM = ("game_id", "tipoff", "stage", "team", "opponent", "is_home")
ORIGIN = ("source", "ingested_at")
KINDS = {"players": (PLAYER, "stats", ("game_id", "player_id")), "teams": (TEAM, "totals", ("game_id", "team"))}


def _text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    return str(value)


def path(folder, kind, season):
    return folder / f"{kind}_{season}.csv"


def load(folder, kind, season):
    file, (columns, numbers, _) = path(folder, kind, season), KINDS[kind]
    if not file.exists():
        return []
    rows = []
    with file.open(encoding="utf-8", newline="") as handle:
        for line in csv.DictReader(handle):
            row = {name: line[name] for name in columns + ORIGIN}
            row["season"] = season_of(parse_time(line["tipoff"]))
            row["is_home"] = line["is_home"] == "1"
            if kind == "players":
                row["started"], row["seconds"] = line["started"] == "1", int(line["seconds"])
            row[numbers] = {name: float(line[name]) if line[name] else None for name in STATS}
            rows.append(row)
    return rows


def _content(kind, row):
    columns, numbers, _ = KINDS[kind]
    return tuple(_text(row[name]) for name in columns) + tuple(_text(row[numbers][name]) for name in STATS)


def latest(kind, rows):
    """Last version of each row."""
    key, out = KINDS[kind][2], {}
    for row in rows:
        out[tuple(row[name] for name in key)] = row
    return out


def append(folder, kind, season, rows):
    """Add new rows and new versions. Returns (added, corrected)."""
    columns, _, key = KINDS[kind]
    known = {name: _content(kind, row) for name, row in latest(kind, load(folder, kind, season)).items()}
    lines, added, corrected = [], 0, 0
    for row in sorted(rows, key=lambda r: (r["tipoff"], *(r[name] for name in key))):
        if row["season"] != season:
            raise ValueError(f"row of season {row['season']} in file {season}")
        name, content = tuple(row[k] for k in key), _content(kind, row)
        if known.get(name) == content:
            continue
        added, corrected = added + (name not in known), corrected + (name in known)
        known[name] = content
        lines.append(content + tuple(_text(row[k]) for k in ORIGIN))
    if lines:
        folder.mkdir(parents=True, exist_ok=True)
        file = path(folder, kind, season)
        fresh = not file.exists()
        with file.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            if fresh:
                writer.writerow(columns + STATS + ORIGIN)
            writer.writerows(lines)
    return added, corrected
