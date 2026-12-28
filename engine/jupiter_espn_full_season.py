"""Full-season exact-ID NBA Stats vs ESPN player boxscore reconciliation.

This is a comparison layer only: no source wins, no names are joined, and no
canonical player facts are written. Every field keeps both provider values.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
import math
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


def _confidence(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _crosswalk_audit(
    rows: list[dict[str, Any]],
    source: str,
    target: str,
    *,
    context_fields: tuple[str, ...] = (),
) -> dict[str, Any]:
    exact_pairs = Counter()
    identity_pairs = Counter()
    pair_contexts: dict[tuple[str, str], set[tuple[str | None, ...]]] = defaultdict(set)
    for row in rows:
        source_id, target_id = _id(row.get(source)), _id(row.get(target))
        if not source_id or not target_id:
            continue
        identity_pair = (source_id, target_id)
        context = tuple(_id(row.get(field)) for field in context_fields)
        exact_pairs[(source_id, target_id, context)] += 1
        identity_pairs[identity_pair] += 1
        pair_contexts[identity_pair].add(context)
    invalid_confidence = [
        index for index, row in enumerate(rows)
        if row.get("match_confidence") not in (None, "")
        and _confidence(row.get("match_confidence")) is None
    ]
    out_of_range_confidence = [
        index for index, row in enumerate(rows)
        if _confidence(row.get("match_confidence")) is not None
        and not 0.0 <= _confidence(row.get("match_confidence")) <= 1.0
    ]
    source_targets: dict[str, set[str]] = defaultdict(set)
    for source_id, target_id in identity_pairs:
        source_targets[source_id].add(target_id)
    repeated_across_contexts = [
        {
            "source_id": source_id,
            "target_id": target_id,
            "contexts": [list(context) for context in sorted(contexts, key=str)],
            "row_count": identity_pairs[(source_id, target_id)],
        }
        for (source_id, target_id), contexts in pair_contexts.items()
        if len(contexts) > 1
    ]
    return {
        "row_count": len(rows),
        "context_fields_for_duplicate_test": list(context_fields),
        "rows_missing_source_id": sum(_id(row.get(source)) is None for row in rows),
        "rows_missing_target_id": sum(_id(row.get(target)) is None for row in rows),
        "rows_missing_match_method": sum(_id(row.get("match_method")) is None for row in rows),
        "rows_missing_match_confidence": sum(row.get("match_confidence") in (None, "") for row in rows),
        "invalid_match_confidence_rows": invalid_confidence,
        "out_of_range_match_confidence_rows": out_of_range_confidence,
        "duplicate_exact_pair_count": sum(count - 1 for count in exact_pairs.values() if count > 1),
        "repeated_identity_pair_across_contexts_count": len(repeated_across_contexts),
        "repeated_identity_pair_across_contexts_samples": repeated_across_contexts[:20],
        "ambiguous_source_key_count": sum(len(targets) > 1 for targets in source_targets.values()),
    }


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
                    confidence for r in entries
                    if (confidence := _confidence(r.get("match_confidence"))) is not None
                }),
                "invalid_confidence_count": sum(
                    r.get("match_confidence") not in (None, "")
                    and _confidence(r.get("match_confidence")) is None
                    for r in entries
                ),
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
    espn_minute_precision = Counter()
    minute_candidate_matches = Counter()
    minute_mismatch_samples = []
    nba_key_counts = Counter(
        (_id(row.get("game_id")), _id(row.get("person_id")), _id(row.get("team_id")))
        for row in nba
    )
    m60_total = sum(
        1 for row in nba if str(row.get("minutes") or "").strip().endswith(":60")
    )
    method_counts = {name: Counter() for name in ("schedule", "player", "team")}
    player_crosswalk_confidence_counts = Counter()
    player_crosswalk_review_samples = []
    for index, crosswalk_row in enumerate(players):
        method = str(crosswalk_row.get("match_method") or "UNKNOWN")
        confidence = _confidence(crosswalk_row.get("match_confidence"))
        player_crosswalk_confidence_counts[
            "MISSING" if crosswalk_row.get("match_confidence") in (None, "")
            else "INVALID" if confidence is None
            else str(confidence)
        ] += 1
        if method == "name_order" or confidence is None:
            if len(player_crosswalk_review_samples) < conflict_sample_limit:
                player_crosswalk_review_samples.append({
                    "row_index": index,
                    "nba_player_id": _id(crosswalk_row.get("nba_player_id")),
                    "nba_player_name": crosswalk_row.get("nba_player_name"),
                    "espn_athlete_id": _id(crosswalk_row.get("espn_athlete_id")),
                    "espn_full_name": crosswalk_row.get("espn_full_name"),
                    "match_method": method,
                    "match_confidence": crosswalk_row.get("match_confidence"),
                    "match_keys": crosswalk_row.get("match_keys"),
                })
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
        if espn_min is None:
            espn_minute_precision["MISSING_OR_INVALID"] += 1
        elif espn_min == espn_min.to_integral_value():
            espn_minute_precision["INTEGER_WHOLE_MINUTE"] += 1
        else:
            espn_minute_precision["FRACTIONAL_MINUTE"] += 1

        minute_status = None
        candidate_methods = []
        if nba_min is None or espn_min is None:
            minute_status = "MISSING_OR_INVALID"
        elif abs(nba_min - espn_min) <= Decimal("0.01"):
            minute_status = "EXACT_DECIMAL_MATCH"
            minute_candidate_matches["EXACT_DECIMAL"] += 1
        elif espn_min == espn_min.to_integral_value():
            floor_value = nba_min.to_integral_value(rounding=ROUND_FLOOR)
            nearest_value = nba_min.to_integral_value(rounding=ROUND_HALF_UP)
            ceiling_value = nba_min.to_integral_value(rounding=ROUND_CEILING)
            if floor_value == espn_min:
                candidate_methods.append("FLOOR")
                minute_candidate_matches["FLOOR"] += 1
            if nearest_value == espn_min:
                candidate_methods.append("NEAREST_HALF_UP")
                minute_candidate_matches["NEAREST_HALF_UP"] += 1
            if ceiling_value == espn_min:
                candidate_methods.append("CEILING")
                minute_candidate_matches["CEILING"] += 1
            minute_status = (
                "WHOLE_MINUTE_CANDIDATE_MATCH" if candidate_methods
                else "MISMATCH_AFTER_WHOLE_MINUTE_CANDIDATES"
            )
            if candidate_methods:
                minute_candidate_matches["ANY_WHOLE_MINUTE_CANDIDATE"] += 1
        else:
            minute_status = "MISMATCH_FRACTIONAL_MINUTE"
        field_counts["minutes"][minute_status] += 1

        if minute_status.startswith("MISMATCH") and len(minute_mismatch_samples) < conflict_sample_limit:
            minute_mismatch_samples.append({
                "nba_game_id": game,
                "nba_player_id": player,
                "nba_team_id": team,
                "espn_game_id": espn_game,
                "espn_athlete_id": espn_athlete,
                "nba_minutes_raw": row.get("minutes"),
                "nba_minutes_exact_decimal": str(nba_min) if nba_min is not None else None,
                "espn_minutes": str(espn_min) if espn_min is not None else None,
                "whole_minute_candidate_methods": candidate_methods,
            })
        if str(row.get("minutes") or "").strip().endswith(":60"):
            if espn_min is not None and nba_min is not None and abs(nba_min - espn_min) <= Decimal("0.01"):
                m60_round_up_match += 1
            else:
                m60_round_up_mismatch += 1

    reverse_game_map = _map(schedules, "espn_game_id", "nba_game_id")
    reverse_player_map = _map(players, "espn_athlete_id", "nba_player_id")
    reverse_team_map = _map(teams, "espn_team_id", "nba_team_id")
    espn_unmatched_counts = Counter()
    espn_unmatched_samples = []
    espn_reverse_matched_rows = 0
    espn_reverse_keys = Counter()
    for row in espn:
        espn_game = _id(row.get("game_id"))
        espn_player = _id(row.get("athlete_id"))
        espn_team = _id(row.get("team_id"))
        if not espn_game or not espn_player or not espn_team:
            status = "ESPN_PLAYER_ROW_MISSING_ID"
        else:
            gm = reverse_game_map.get(espn_game)
            pm = reverse_player_map.get(espn_player)
            tm = reverse_team_map.get(espn_team)
            if not gm:
                status = "NO_NBA_GAME_CROSSWALK"
            elif "target" not in gm:
                status = "AMBIGUOUS_NBA_GAME_CROSSWALK"
            elif not pm:
                status = "NO_NBA_PLAYER_CROSSWALK"
            elif "target" not in pm:
                status = "AMBIGUOUS_NBA_PLAYER_CROSSWALK"
            elif not tm:
                status = "NO_NBA_TEAM_CROSSWALK"
            elif "target" not in tm:
                status = "AMBIGUOUS_NBA_TEAM_CROSSWALK"
            else:
                player_team_ids = {
                    _id(crosswalk_row.get("espn_team_id"))
                    for crosswalk_row in pm["rows"]
                    if _id(crosswalk_row.get("espn_team_id")) is not None
                }
                if espn_team not in player_team_ids:
                    status = "ESPN_PLAYER_TEAM_CROSSWALK_DISAGREEMENT"
                else:
                    nba_key = (gm["target"], pm["target"], tm["target"])
                    espn_reverse_keys[nba_key] += 1
                    nba_count = nba_key_counts[nba_key]
                    if nba_count == 0:
                        minutes_value = _decimal(row.get("minutes"))
                        activity_fields = (
                            "points", "rebounds", "assists", "steals", "blocks", "turnovers",
                            "field_goals_made", "field_goals_attempted",
                            "three_point_field_goals_made", "three_point_field_goals_attempted",
                            "free_throws_made", "free_throws_attempted",
                            "offensive_rebounds", "defensive_rebounds",
                        )
                        has_nonzero_activity = any(
                            (value := _decimal(row.get(field))) is not None and value != 0
                            for field in activity_fields
                        )
                        if row.get("did_not_play") is True:
                            status = (
                                "ESPN_DNP_FLAG_CONFLICTS_WITH_ACTIVITY"
                                if (minutes_value is not None and minutes_value > 0) or has_nonzero_activity
                                else "ESPN_ONLY_EXPLICIT_NONPARTICIPATION"
                            )
                        elif (minutes_value is not None and minutes_value > 0) or has_nonzero_activity:
                            status = "ESPN_ONLY_PLAYER_GAME_ACTIVITY_WITHOUT_NBA_COUNTERPART"
                        elif minutes_value == 0:
                            status = "ESPN_ONLY_ZERO_MINUTES_ZERO_STATS"
                        else:
                            status = "ESPN_ONLY_ZERO_STATS_NO_MINUTES_PARTICIPATION_UNRESOLVED"
                    elif nba_count > 1:
                        status = "DUPLICATE_NBA_COUNTERPART_PLAYER_GAME_TEAM_KEY"
                    else:
                        status = "MATCHED_UNIQUE_NBA_COUNTERPART"
        if status == "MATCHED_UNIQUE_NBA_COUNTERPART":
            espn_reverse_matched_rows += 1
        else:
            espn_unmatched_counts[status] += 1
            if len(espn_unmatched_samples) < conflict_sample_limit:
                espn_unmatched_samples.append({
                    "status": status,
                    "espn_game_id": espn_game,
                    "espn_athlete_id": espn_player,
                    "espn_team_id": espn_team,
                    "minutes": row.get("minutes"),
                    "did_not_play": row.get("did_not_play"),
                    "reason": row.get("reason"),
                    "points": row.get("points"),
                    "steals": row.get("steals"),
                })
    unmatched_espn_player_ids = {
        sample["espn_athlete_id"]
        for sample in espn_unmatched_samples
        if sample["status"] == "NO_NBA_PLAYER_CROSSWALK" and sample["espn_athlete_id"] is not None
    }
    duplicate_espn_reverse_keys = {
        "duplicate_key_count": sum(count - 1 for count in espn_reverse_keys.values() if count > 1),
        "duplicate_key_samples": [
            {"nba_game_id": key[0], "nba_player_id": key[1], "nba_team_id": key[2], "row_count": count}
            for key, count in espn_reverse_keys.items() if count > 1
        ][:20],
    }

    return {
        "status": "FULL_SEASON_SOURCE_RECONCILIATION_NO_NORMALIZATION",
        "season": season,
        "nba_player_game_rows": len(nba),
        "espn_player_game_rows": len(espn),
        "matched_exact_id_and_team_rows": matched_rows,
        "espn_reverse_matched_unique_nba_counterpart_rows": espn_reverse_matched_rows,
        "unmatched_espn_player_game_row_counts": dict(sorted(espn_unmatched_counts.items())),
        "unmatched_espn_player_game_row_samples": espn_unmatched_samples,
        "unmatched_espn_player_identity_count_in_sample": len(unmatched_espn_player_ids),
        "duplicate_espn_reverse_player_game_team_keys": duplicate_espn_reverse_keys,
        "unmatched_or_ambiguous_counts": dict(sorted(counts.items())),
        "field_comparison_counts": {
            field: dict(sorted(values.items())) for field, values in field_counts.items()
        },
        "minutes_format_counts": dict(sorted(minute_formats.items())),
        "espn_minute_precision_counts": dict(sorted(espn_minute_precision.items())),
        "minute_precision_diagnostics": {
            "candidate_match_counts": dict(sorted(minute_candidate_matches.items())),
            "comparison_basis": "NBA_STATS_MM_SS_EXACT_DECIMAL_AND_WHOLE_MINUTE_CANDIDATES; NO_ROUNDING_RULE_SELECTED",
            "mismatch_samples": minute_mismatch_samples,
        },
        "m60_rows": m60_total,
        "m60_round_up_matches": m60_round_up_match,
        "m60_round_up_mismatches": m60_round_up_mismatch,
        "crosswalk_method_counts": {
            key: dict(sorted(values.items())) for key, values in method_counts.items()
        },
        "player_crosswalk_audit": _crosswalk_audit(
            players, "nba_player_id", "espn_athlete_id", context_fields=("espn_team_id",)
        ),
        "player_crosswalk_confidence_counts": dict(sorted(player_crosswalk_confidence_counts.items())),
        "player_crosswalk_review_samples": player_crosswalk_review_samples,
        "nba_participation_comment_counts": dict(sorted(participation_counts["nba_comment"].items())),
        "espn_did_not_play_counts": dict(sorted(participation_counts["espn_did_not_play"].items())),
        "duplicate_nba_player_game_team_keys": sum(duplicate_nba_keys.values()),
        "player_stat_conflict_sample": conflicts,
        "join_policy": "EXACT_NBA_GAME_PLAYER_TEAM_IDS_VIA_PUBLISHED_CROSSWALKS_NO_NAME_JOIN",
        "source_policy": "KEEP_BOTH_PROVIDER_VALUES_NO_AUTOMATIC_WINNER_NO_NORMALIZATION",
    }
