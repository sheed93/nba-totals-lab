"""Full-season exact-ID NBA Stats vs ESPN player boxscore reconciliation.

This is a comparison layer only: no source wins, no names are joined, and no
canonical player facts are written. Every field keeps both provider values.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Mapping


STAT_FIELDS = (
    ("points", "points"),
    ("rebounds_total", "rebounds"),
    ("assists", "assists"),
    ("steals", "steals"),
    ("blocks", "blocks"),
    ("three_pointers_made", "three_point_field_goals_made"),
    ("three_pointers_attempted", "three_point_field_goals_attempted"),
)


def _id(value: Any) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    return str(value).strip()


def _season(rows: Iterable[Mapping[str, Any]], season: int) -> list[dict[str, Any]]:
    return [dict(row) for row in rows if _id(row.get("season")) == str(season)]


def _map(rows: list[dict[str, Any]], source: str, target: str) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        a, b = _id(row.get(source)), _id(row.get(target))
        if a and b:
            grouped[a].append(row)
    result = {}
    for key, entries in grouped.items():
        targets = sorted({_id(row.get(target)) for row in entries})
        if len(targets) == 1:
            result[key] = {
                "target": targets[0],
                "rows": entries,
                "methods": sorted({str(r.get("match_method") or "UNKNOWN") for r in entries}),
                "confidences": sorted({
                    float(r["match_confidence"]) for r in entries
                    if r.get("match_confidence") not in (None, "")
                }),
            }
        else:
            result[key] = {"ambiguous": targets, "rows": entries}
    return result


def _decimal(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _nba_minutes(value: Any) -> tuple[Decimal | None, str]:
    if value in (None, ""):
        return None, "MISSING"
    raw = str(value).strip()
    if ":" in raw:
        parts = raw.split(":")
        if len(parts) != 2:
            return None, "INVALID"
        try:
            minutes, seconds = int(parts[0]), int(parts[1])
        except ValueError:
            return None, "INVALID"
        if minutes < 0 or not 0 <= seconds <= 60:
            return None, "INVALID"
        if seconds == 60:
            return Decimal(minutes + 1), "MM_SS_ROUNDING_OVERFLOW"
        return Decimal(minutes) + Decimal(seconds) / Decimal(60), "MM_SS"
    number = _decimal(raw)
    return (number, "NUMERIC") if number is not None else (None, "INVALID")


def audit_full_season_player_boxscores(
    nba_rows: Iterable[Mapping[str, Any]],
    espn_rows: Iterable[Mapping[str, Any]],
    schedule_crosswalk: Iterable[Mapping[str, Any]],
    player_crosswalk: Iterable[Mapping[str, Any]],
    team_crosswalk: Iterable[Mapping[str, Any]],
    *,
    season: int = 2025,
    conflict_sample_limit: int = 200,
) -> dict[str, Any]:
    """Audit every NBA player-game row with exact game/player/team ID joins."""
    nba = [dict(row) for row in nba_rows]
    espn = _season(espn_rows, season)
    schedules = _season(schedule_crosswalk, season)
    players = _season(player_crosswalk, season)
    teams = _season(team_crosswalk, season)

    game_map = _map(schedules, "nba_game_id", "espn_game_id")
    player_map = _map(players, "nba_player_id", "espn_athlete_id")
    team_map = _map(teams, "nba_team_id", "espn_team_id")

    espn_index: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    espn_game_player_index: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in espn:
        game, athlete, team = _id(row.get("game_id")), _id(row.get("athlete_id")), _id(row.get("team_id"))
        if game and athlete:
            espn_game_player_index[(game, athlete)].append(row)
        if game and athlete and team:
            espn_index[(game, athlete, team)].append(row)

    counts = Counter()
    field_counts = {name: Counter() for name in [field for field, _ in STAT_FIELDS] + ["minutes"]}
    minute_formats = Counter()
    nba_key_counts = Counter(
        (_id(row.get("game_id")), _id(row.get("person_id")), _id(row.get("team_id")))
        for row in nba
    )
    m60_total = sum(
        1 for row in nba if str(row.get("minutes") or "").strip().endswith(":60")
    )
    method_counts = {name: Counter() for name in ("schedule", "player", "team")}
    participation_counts = {"nba_comment": Counter(), "espn_did_not_play": Counter()}
    conflicts = []
    m60_round_up_match = 0
    m60_round_up_mismatch = 0
    matched_rows = 0
    duplicate_nba_keys = Counter()

    for row in nba:
        game, player, team = _id(row.get("game_id")), _id(row.get("person_id")), _id(row.get("team_id"))
        key = (game, player, team)
        if not game or not player or not team:
            counts["NBA_PLAYER_ROW_MISSING_ID"] += 1
            continue
        if nba_key_counts[key] > 1:
            duplicate_nba_keys[key] += 1
            counts["DUPLICATE_NBA_PLAYER_GAME_TEAM_KEY"] += 1
            continue
        gm, pm, tm = game_map.get(game or ""), player_map.get(player or ""), team_map.get(team or "")
        if not gm:
            counts["NO_GAME_CROSSWALK"] += 1
            continue
        if "target" not in gm:
            counts["AMBIGUOUS_GAME_CROSSWALK"] += 1
            continue
        if not pm:
            counts["NO_PLAYER_CROSSWALK"] += 1
            continue
        if "target" not in pm:
            counts["AMBIGUOUS_PLAYER_CROSSWALK"] += 1
            continue
        if not tm:
            counts["NO_TEAM_CROSSWALK"] += 1
            continue
        if "target" not in tm:
            counts["AMBIGUOUS_TEAM_CROSSWALK"] += 1
            continue

        espn_game, espn_athlete, espn_team = gm["target"], pm["target"], tm["target"]
        player_team_ids = sorted({
            _id(r.get("espn_team_id")) for r in pm["rows"]
            if _id(r.get("espn_team_id")) is not None
        })
        if espn_team not in player_team_ids:
            counts["PLAYER_CROSSWALK_TEAM_DISAGREEMENT"] += 1
            continue

        for kind, mapping in (("schedule", gm), ("player", pm), ("team", tm)):
            method_counts[kind].update(mapping["methods"])
        exact_key = (espn_game, espn_athlete, espn_team)
        candidates = espn_index.get(exact_key, [])
        if not candidates:
            nearby = espn_game_player_index.get((espn_game, espn_athlete), [])
            counts["ESPN_PLAYER_BOX_MISSING" if not nearby else "ESPN_TEAM_ID_DISAGREEMENT"] += 1
            continue
        if len(candidates) > 1:
            counts["DUPLICATE_ESPN_PLAYER_GAME_TEAM_ROWS"] += 1
            continue

        source = candidates[0]
        matched_rows += 1
        counts["MATCHED_EXACT_ID_AND_TEAM"] += 1
        comment = str(row.get("comment") or "").strip()
        participation_counts["nba_comment"][comment or "BLANK"] += 1
        did_not_play = source.get("did_not_play")
        participation_counts["espn_did_not_play"][str(did_not_play)] += 1

        for nba_field, espn_field in STAT_FIELDS:
            left, right = _decimal(row.get(nba_field)), _decimal(source.get(espn_field))
            if left is None or right is None:
                field_counts[nba_field]["MISSING_ON_ONE_OR_BOTH"] += 1
            elif left == right:
                field_counts[nba_field]["MATCH"] += 1
            else:
                field_counts[nba_field]["MISMATCH"] += 1
                if len(conflicts) < conflict_sample_limit:
                    conflicts.append({
                        "nba_game_id": game,
                        "nba_player_id": player,
                        "nba_team_id": team,
                        "espn_game_id": espn_game,
                        "espn_athlete_id": espn_athlete,
                        "field": nba_field,
                        "nba_value": str(row.get(nba_field)),
                        "espn_value": str(source.get(espn_field)),
                        "schedule_crosswalk_methods": gm["methods"],
                        "player_crosswalk_methods": pm["methods"],
                        "team_crosswalk_methods": tm["methods"],
                    })

        nba_min, minute_format = _nba_minutes(row.get("minutes"))
        espn_min = _decimal(source.get("minutes"))
        minute_formats[minute_format] += 1
        if nba_min is None or espn_min is None:
            field_counts["minutes"]["MISSING_OR_INVALID"] += 1
        elif abs(nba_min - espn_min) <= Decimal("0.01"):
            field_counts["minutes"]["MATCH"] += 1
        else:
            field_counts["minutes"]["MISMATCH"] += 1
        if str(row.get("minutes") or "").strip().endswith(":60"):
            if espn_min is not None and nba_min is not None and abs(nba_min - espn_min) <= Decimal("0.01"):
                m60_round_up_match += 1
            else:
                m60_round_up_mismatch += 1

    return {
        "status": "FULL_SEASON_SOURCE_RECONCILIATION_NO_NORMALIZATION",
        "season": season,
        "nba_player_game_rows": len(nba),
        "espn_player_game_rows": len(espn),
        "matched_exact_id_and_team_rows": matched_rows,
        "unmatched_or_ambiguous_counts": dict(sorted(counts.items())),
        "field_comparison_counts": {
            field: dict(sorted(values.items())) for field, values in field_counts.items()
        },
        "minutes_format_counts": dict(sorted(minute_formats.items())),
        "m60_rows": m60_total,
        "m60_round_up_matches": m60_round_up_match,
        "m60_round_up_mismatches": m60_round_up_mismatch,
        "crosswalk_method_counts": {
            key: dict(sorted(values.items())) for key, values in method_counts.items()
        },
        "nba_participation_comment_counts": dict(sorted(participation_counts["nba_comment"].items())),
        "espn_did_not_play_counts": dict(sorted(participation_counts["espn_did_not_play"].items())),
        "duplicate_nba_player_game_team_keys": sum(duplicate_nba_keys.values()),
        "player_stat_conflict_sample": conflicts,
        "join_policy": "EXACT_NBA_GAME_PLAYER_TEAM_IDS_VIA_PUBLISHED_CROSSWALKS_NO_NAME_JOIN",
        "source_policy": "KEEP_BOTH_PROVIDER_VALUES_NO_AUTOMATIC_WINNER_NO_NORMALIZATION",
    }
