#!/usr/bin/env python3
"""Collect every player statistic of every official game into data/jupiter.

First run: past seasons and the season so far, from SportsDataverse files
(needs pyarrow). Then: finished games read from ESPN, with the last days read
again to catch corrections. Nothing is published when too many games are missing.
"""
from __future__ import annotations

import io
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from jupiter import quality, store  # noqa: E402
from jupiter.espn import finished_games, read_rows, read_summary, read_team_rows  # noqa: E402
from jupiter.facts import STAGES, TEAMS, espn_id, parse_time, season_of, team_code  # noqa: E402

DATA = HERE.parent / "data"
OUT = DATA / "jupiter"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
FILES = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
PAST_SEASONS = 2
REREAD_DAYS = 4


def download(url, attempts=4):
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "NBA-Totals-Lab JUPITER/2.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404 or attempt == attempts - 1:
                raise
        except OSError:
            if attempt == attempts - 1:
                raise
        time.sleep(2 ** attempt)


def table(url):
    import pyarrow.parquet
    return pyarrow.parquet.read_table(io.BytesIO(download(url))).to_pylist()


def calendar(rows):
    """Finished official games between two NBA teams."""
    games = set()
    for row in rows:
        try:
            team_code(row["home_abbreviation"]), team_code(row["away_abbreviation"])
        except ValueError:
            continue
        if row["season_type"] in STAGES and row["status_type_completed"]:
            games.add(espn_id(row["game_id"]))
    return games


def import_season(folder, season, now):
    """Import one season file. Returns (expected games, rejected rows)."""
    facts, rejected = read_rows(table(f"{FILES}/espn_nba_player_boxscores/player_box_{season}.parquet"), ingested_at=now)
    teams = read_team_rows(table(f"{FILES}/espn_nba_team_boxscores/team_box_{season}.parquet"), ingested_at=now)
    expected = calendar(table(f"{FILES}/espn_nba_schedules/nba_schedule_{season}.parquet"))
    store.append(folder, "players", season, facts)
    store.append(folder, "teams", season, teams)
    official = {row["game_id"] for row in teams}
    return expected, [r for r in rejected if r["game_id"].removesuffix(".0") in official]


def read_game(game, now):
    try:
        return game, read_summary(json.loads(download(f"{ESPN}/summary?event={game}")), ingested_at=now), None
    except (OSError, KeyError, IndexError, TypeError, ValueError) as error:
        return game, None, f"{type(error).__name__}: {error}"[:200]


def neptune_games(data, first_tipoff):
    """Second list of finished games: NEPTUNE's archive, read only."""
    file = data / "game_history.json"
    if not file.exists() or not first_tipoff:
        return set()
    events = [game["event"] for game in json.loads(file.read_text(encoding="utf-8"))["games"].values()]
    return {str(e["id"]) for e in events if e.get("completed") and {e["homeCode"], e["awayCode"]} <= TEAMS
            and parse_time(e["date"]) >= parse_time(first_tipoff)}


def update_season(folder, data, season, now):
    """Read the finished games not stored yet and the recent ones again."""
    teams = store.load(folder, "teams", season)
    known = {row["game_id"] for row in teams}
    tipoffs = [row["tipoff"] for row in teams]
    last = parse_time(max(tipoffs)).date() if tipoffs else None
    day = min(last, now.date()) - timedelta(days=REREAD_DAYS) if last else datetime(season - 1, 10, 15).date()
    recent = set()
    while day <= now.date():
        recent.update(finished_games(json.loads(download(f"{ESPN}/scoreboard?dates={day:%Y%m%d}"))))
        day += timedelta(days=1)
    expected = known | recent | neptune_games(data, min(tipoffs, default=None))
    facts, totals, rejected, errors = [], [], [], {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for game, result, error in pool.map(lambda g: read_game(g, now), sorted(recent | (expected - known))):
            if error:
                errors[game] = error
                continue
            facts += result[0]
            totals += result[1]
            rejected += result[2]
    players = store.append(folder, "players", season, facts)
    store.append(folder, "teams", season, totals)
    return expected, rejected, {"games_read": len(recent | (expected - known)), "player_rows_added": players[0],
                                "player_rows_corrected": players[1], "errors": errors}


def report(folder, season, expected, rejected):
    return quality.season_report(store.load(folder, "players", season), store.load(folder, "teams", season),
                                 expected, rejected)


def main(folder=OUT, data=DATA, now=None):
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    file = folder / "quality.json"
    seasons = json.loads(file.read_text(encoding="utf-8"))["seasons"] if file.exists() else {}
    current, run = season_of(now), {}
    for season in range(current - PAST_SEASONS, current + 1):
        old = seasons.get(str(season), {})
        expected, rejected = set(), old.get("rejected_rows", [])
        if not old:
            try:
                expected, rejected = import_season(folder, season, now)
            except urllib.error.HTTPError as error:
                if season < current or error.code != 404:
                    raise  # Only the season starting now may have no file yet.
        elif season < current:
            continue
        if season == current:
            seen, refused, run = update_season(folder, data, season, now)
            expected |= seen
            rejected = [r for r in rejected if r not in refused] + refused
        if expected:
            seasons[str(season)] = report(folder, season, expected, rejected)
            if not quality.acceptable(seasons[str(season)]):
                raise SystemExit(f"Season {season}: missing games {seasons[str(season)]['missing_games'][:20]} "
                                 f"{run.get('errors')}. Nothing published.")
    folder.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"generated_at": now.isoformat(), "last_run": run, "seasons": seasons},
                               ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for season, item in sorted(seasons.items()):
        print(f"{season}: {item['games_complete']}/{item['games_expected']} games, {item['played_rows']} player lines, "
              f"{len(item['differences'])} differences out of {item['comparisons']} totals, "
              f"{len(item['rejected_rows'])} rejected rows")
    print("Last run:", json.dumps(run))


if __name__ == "__main__":
    main()
