"""The single JUPITER record: one player in one game, identified by ESPN ids.

ESPN ids are the reference because NEPTUNE and LUNA already use them.
A missing statistic stays None; it is never turned into zero.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

STATS = ("points", "rebounds", "assists", "three_pointers_made", "steals", "blocks", "turnovers",
         "offensive_rebounds", "defensive_rebounds", "field_goals_made", "field_goals_attempted",
         "three_pointers_attempted", "free_throws_made", "free_throws_attempted", "fouls")
STAGES = {2: "REGULAR", 3: "PLAYOFFS", 5: "PLAY_IN"}  # ESPN season types; preseason is never kept
TEAMS = frozenset("ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK "
                  "OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split())
ESPN_TO_NBA = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "UTAH": "UTA", "SA": "SAS", "WSH": "WAS"}
# A replayed box score counts as published this long after tip-off.
PUBLICATION_DELAY = timedelta(hours=6)


def parse_time(value):
    """Timezone-aware datetime in UTC; anything else is refused."""
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("timezone required")
    return moment.astimezone(timezone.utc)


def parse_minutes(value):
    """Seconds played from minutes or MM:SS, or None when absent.

    NBA Stats writes a rounded-up minute as 13:60; it means 14:00.
    """
    if value is None or value == "" or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, bool):
        raise ValueError("invalid minutes")
    if isinstance(value, str) and ":" in value:
        minutes, seconds = (int(part) for part in value.split(":"))
        if minutes < 0 or not 0 <= seconds <= 60:
            raise ValueError("invalid minutes")
        total = minutes * 60 + seconds
    else:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("invalid minutes")
        total = round(number * 60)
    if not 0 <= total <= 70 * 60:
        raise ValueError("invalid minutes")
    return total


def espn_id(value):
    """ESPN id as digits. Some files store ids as decimals: 4432573.0 is 4432573."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value if value is not None else "")
    if isinstance(value, bool) or not (text.isascii() and text.isdigit()) or int(text) == 0:
        raise ValueError("ESPN player and game ids are required")
    return text


def team_code(code):
    """Three-letter NBA code; refuses exhibition teams."""
    code = str(code or "").upper()
    code = ESPN_TO_NBA.get(code, code)
    if code not in TEAMS:
        raise ValueError(f"unknown team: {code}")
    return code


def season_of(tipoff):
    """Season named by its final year: October 2026 belongs to 2027."""
    return tipoff.year + (tipoff.month >= 8)


def _statistic(name, value):
    if value is None or value == "" or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, bool):
        raise ValueError(f"invalid {name}")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"invalid {name}")
    return number


def make_fact(*, player_id, player_name, game_id, tipoff, team, opponent, is_home, started, minutes,
              did_not_play, stats, source, ingested_at, stage="REGULAR"):
    """Validate one row and return the canonical record."""
    player_id, game_id = espn_id(player_id), espn_id(game_id)
    unknown = set(stats) - set(STATS)
    if unknown:
        raise ValueError(f"unknown statistics: {sorted(unknown)}")
    start, seen = parse_time(tipoff), parse_time(ingested_at)
    team, opponent = team_code(team), team_code(opponent)
    if stage not in STAGES.values():
        raise ValueError(f"unknown stage: {stage}")
    if team == opponent:
        raise ValueError("a team cannot play itself")
    seconds = parse_minutes(minutes)
    if did_not_play and seconds:
        raise ValueError("did not play, yet has minutes")
    status = "DID_NOT_PLAY" if did_not_play else "PLAYED" if seconds else "UNKNOWN"
    values = {name: _statistic(name, stats.get(name)) if status == "PLAYED" else None for name in STATS}
    for made, tried in (("field_goals_made", "field_goals_attempted"),
                        ("three_pointers_made", "three_pointers_attempted"),
                        ("free_throws_made", "free_throws_attempted")):
        if None not in (values[made], values[tried]) and values[made] > values[tried]:
            raise ValueError(f"{made} exceeds {tried}")
    return {"player_id": player_id, "player_name": player_name, "game_id": game_id,
            "tipoff": start.isoformat(), "season": season_of(start), "stage": stage, "team": team, "opponent": opponent,
            "is_home": bool(is_home), "started": bool(started), "status": status, "seconds": seconds or 0,
            "stats": values, "source": source, "ingested_at": seen.isoformat()}


def known_facts(facts, cutoff, *, replay=False):
    """Facts usable for a forecast made at `cutoff`, one version per player and game.

    Normally a fact must already have been ingested. With replay=True, a game
    imported later is also accepted once PUBLICATION_DELAY has passed after its
    tip-off, and is marked RECONSTRUCTED: its values may include later corrections.
    """
    cutoff = parse_time(cutoff)
    chosen = {}
    for fact in facts:
        tipoff, ingested = parse_time(fact["tipoff"]), parse_time(fact["ingested_at"])
        if tipoff >= cutoff:
            continue
        if ingested <= cutoff:
            rank = (1, ingested.timestamp())       # latest version really seen
        elif replay and tipoff + PUBLICATION_DELAY <= cutoff:
            rank = (0, -ingested.timestamp())      # else the version closest to the game
        else:
            continue
        key = (fact["player_id"], fact["game_id"])
        if key not in chosen or rank > chosen[key][0]:
            chosen[key] = (rank, fact)
    rows = [dict(fact, basis="OBSERVED" if rank[0] else "RECONSTRUCTED") for rank, fact in chosen.values()]
    return sorted(rows, key=lambda row: (row["tipoff"], row["game_id"], row["player_id"]))


def played(facts, *, season=None):
    return [f for f in facts if f["status"] == "PLAYED" and (season is None or f["season"] == season)]
