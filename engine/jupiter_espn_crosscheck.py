"""Exact-ID ESPN cross-checks for anomalous NBA Stats player rows.

No name-based joins are performed here. Provider-published crosswalks are
treated as candidate mappings and independently checked against team IDs.
No source wins automatically and no source values are rewritten.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import math
import re
from typing import Any, Iterable, Mapping


def _key(value: Any) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    return str(value).strip()


def _season_rows(rows: Iterable[Mapping[str, Any]], season: int) -> list[dict[str, Any]]:
    return [dict(row) for row in rows if _key(row.get("season")) == str(season)]


def _finite_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _same_count(left: Any, right: Any) -> bool | None:
    if left in (None, "") or right in (None, ""):
        return None
    try:
        left_number, right_number = float(left), float(right)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(left_number) or not math.isfinite(right_number):
        return None
    return left_number == right_number


def _crosswalk_audit(rows: list[dict[str, Any]], source_field: str, target_field: str) -> dict[str, Any]:
    pair_counts = Counter(
        (_key(row.get(source_field)), _key(row.get(target_field)))
        for row in rows
        if _key(row.get(source_field)) is not None and _key(row.get(target_field)) is not None
    )
    invalid_confidence = [
        index for index, row in enumerate(rows)
        if row.get("match_confidence") not in (None, "")
        and _finite_number(row.get("match_confidence")) is None
    ]
    out_of_range_confidence = [
        index for index, row in enumerate(rows)
        if _finite_number(row.get("match_confidence")) is not None
        and not 0.0 <= _finite_number(row.get("match_confidence")) <= 1.0
    ]
    return {
        "row_count": len(rows),
        "rows_missing_source_id": sum(_key(row.get(source_field)) is None for row in rows),
        "rows_missing_target_id": sum(_key(row.get(target_field)) is None for row in rows),
        "rows_missing_match_method": sum(_key(row.get("match_method")) is None for row in rows),
        "rows_missing_match_confidence": sum(row.get("match_confidence") in (None, "") for row in rows),
        "invalid_match_confidence_rows": invalid_confidence,
        "out_of_range_match_confidence_rows": out_of_range_confidence,
        "duplicate_exact_pair_count": sum(count - 1 for count in pair_counts.values() if count > 1),
        "ambiguous_source_key_count": len({
            source for source in {pair[0] for pair in pair_counts}
            if len({target for pair_source, target in pair_counts if pair_source == source}) > 1
        }),
    }


def _mapping(rows: list[dict[str, Any]], source_field: str, target_field: str):
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        source, target = _key(row.get(source_field)), _key(row.get(target_field))
        if source is not None and target is not None:
            grouped[source].append(row)
    result = {}
    for source, entries in grouped.items():
        targets = sorted({_key(row.get(target_field)) for row in entries})
        if len(targets) == 1:
            result[source] = {
                "target_id": targets[0],
                "crosswalk_rows": entries,
                "match_methods": sorted({str(r.get("match_method") or "UNKNOWN") for r in entries}),
                "match_confidences": sorted({
                    confidence for r in entries
                    if (confidence := _finite_number(r.get("match_confidence"))) is not None
                }),
                "invalid_match_confidence_count": sum(
                    r.get("match_confidence") not in (None, "")
                    and _finite_number(r.get("match_confidence")) is None
                    for r in entries
                ),
            }
        else:
            result[source] = {"ambiguous_target_ids": targets, "crosswalk_rows": entries}
    return result


def audit_m60_minute_crosscheck(
    nba_rows: Iterable[Mapping[str, Any]],
    espn_rows: Iterable[Mapping[str, Any]],
    schedule_crosswalk: Iterable[Mapping[str, Any]],
    player_crosswalk: Iterable[Mapping[str, Any]],
    team_crosswalk: Iterable[Mapping[str, Any]],
    *,
    season: int = 2025,
) -> dict[str, Any]:
    """Compare M:60 rows using game/player crosswalks plus team-ID corroboration."""
    nba = [
        dict(r) for r in nba_rows
        if re.fullmatch(r"\d+:60", str(r.get("minutes") or "").strip())
    ]
    espn = _season_rows(espn_rows, season)
    schedules = _season_rows(schedule_crosswalk, season)
    players = _season_rows(player_crosswalk, season)
    teams = _season_rows(team_crosswalk, season)

    game_map = _mapping(schedules, "nba_game_id", "espn_game_id")
    player_map = _mapping(players, "nba_player_id", "espn_athlete_id")
    team_map = _mapping(teams, "nba_team_id", "espn_team_id")

    crosswalk_audits = {
        "schedule": _crosswalk_audit(schedules, "nba_game_id", "espn_game_id"),
        "player": _crosswalk_audit(players, "nba_player_id", "espn_athlete_id"),
        "team": _crosswalk_audit(teams, "nba_team_id", "espn_team_id"),
    }

    espn_index: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in espn:
        game_id, athlete_id = _key(row.get("game_id")), _key(row.get("athlete_id"))
        if game_id and athlete_id:
            espn_index[(game_id, athlete_id)].append(row)

    comparisons = []
    outcome_counts = Counter()
    identity_counts = Counter()
    stat_conflict_counts = Counter()
    for row in nba:
        nba_game_id = _key(row.get("game_id"))
        nba_player_id = _key(row.get("person_id"))
        nba_team_id = _key(row.get("team_id"))
        game_mapping = game_map.get(nba_game_id or "")
        player_mapping = player_map.get(nba_player_id or "")
        team_mapping = team_map.get(nba_team_id or "")
        item: dict[str, Any] = {
            "nba_game_id": nba_game_id,
            "nba_player_id": nba_player_id,
            "nba_team_id": nba_team_id,
            "nba_minutes_raw": row.get("minutes"),
            "nba_points": row.get("points"),
            "nba_rebounds": row.get("rebounds_total"),
            "nba_assists": row.get("assists"),
            "nba_steals": row.get("steals"),
            "nba_blocks": row.get("blocks"),
            "nba_3pm": row.get("three_pointers_made"),
            "nba_3pa": row.get("three_pointers_attempted"),
        }

        if not game_mapping:
            item["comparison_status"] = "NO_GAME_CROSSWALK"
        elif "target_id" not in game_mapping:
            item["comparison_status"] = "AMBIGUOUS_GAME_CROSSWALK"
            item["ambiguous_espn_game_ids"] = game_mapping.get("ambiguous_target_ids")
        elif not player_mapping:
            item["comparison_status"] = "NO_PLAYER_CROSSWALK"
        elif "target_id" not in player_mapping:
            item["comparison_status"] = "AMBIGUOUS_PLAYER_CROSSWALK"
            item["ambiguous_espn_athlete_ids"] = player_mapping.get("ambiguous_target_ids")
        elif not team_mapping:
            item["comparison_status"] = "NO_TEAM_CROSSWALK"
        elif "target_id" not in team_mapping:
            item["comparison_status"] = "AMBIGUOUS_TEAM_CROSSWALK"
            item["ambiguous_espn_team_ids"] = team_mapping.get("ambiguous_target_ids")
        else:
            espn_game_id = game_mapping["target_id"]
            espn_athlete_id = player_mapping["target_id"]
            expected_espn_team_id = team_mapping["target_id"]
            player_crosswalk_team_ids = sorted({
                _key(r.get("espn_team_id")) for r in player_mapping["crosswalk_rows"]
                if _key(r.get("espn_team_id")) is not None
            })
            item.update({
                "espn_game_id": espn_game_id,
                "espn_athlete_id": espn_athlete_id,
                "expected_espn_team_id_from_team_crosswalk": expected_espn_team_id,
                "player_crosswalk_espn_team_ids": player_crosswalk_team_ids,
                "schedule_crosswalk_match_methods": game_mapping["match_methods"],
                "schedule_crosswalk_match_confidences": game_mapping["match_confidences"],
                "player_crosswalk_match_methods": player_mapping["match_methods"],
                "player_crosswalk_match_confidences": player_mapping["match_confidences"],
                "team_crosswalk_match_methods": team_mapping["match_methods"],
                "team_crosswalk_match_confidences": team_mapping["match_confidences"],
            })
            if expected_espn_team_id not in player_crosswalk_team_ids:
                item["identity_crosscheck_status"] = "PLAYER_VS_TEAM_CROSSWALK_DISAGREEMENT"
                item["comparison_status"] = "PLAYER_TEAM_CROSSWALK_DISAGREEMENT"
            else:
                item["player_crosswalk_team_id_match"] = True
                candidates = espn_index.get((espn_game_id, espn_athlete_id), [])
                if not candidates:
                    item["comparison_status"] = "NO_ESPN_PLAYER_BOX_ROW"
                elif len(candidates) > 1:
                    item["comparison_status"] = "DUPLICATE_ESPN_PLAYER_BOX_ROWS"
                    item["espn_candidate_row_count"] = len(candidates)
                else:
                    source = candidates[0]
                    espn_team_id = _key(source.get("team_id"))
                    item["espn_team_id"] = espn_team_id
                    if espn_team_id != expected_espn_team_id:
                        item["identity_crosscheck_status"] = "ESPN_BOX_TEAM_ID_DISAGREES"
                        item["comparison_status"] = "ESPN_BOX_TEAM_ID_DISAGREEMENT"
                    else:
                        item["identity_crosscheck_status"] = "TEAM_ID_CROSSCHECK_PASSED"
                        espn_minutes = _finite_number(source.get("minutes"))
                        item.update({
                            "espn_minutes": espn_minutes,
                            "espn_did_not_play": source.get("did_not_play"),
                            "espn_reason": source.get("reason"),
                            "espn_points": source.get("points"),
                            "espn_rebounds": source.get("rebounds"),
                            "espn_assists": source.get("assists"),
                            "espn_steals": source.get("steals"),
                            "espn_blocks": source.get("blocks"),
                            "espn_3pm": source.get("three_point_field_goals_made"),
                            "espn_3pa": source.get("three_point_field_goals_attempted"),
                        })
                        try:
                            minute_part, second_part = str(row.get("minutes")).strip().split(":", 1)
                            rounded_candidate = float(minute_part) + 1.0 if second_part == "60" else None
                        except (TypeError, ValueError):
                            rounded_candidate = None
                        item["nba_minutes_if_rounded_up_candidate"] = rounded_candidate
                        if source.get("did_not_play") is True:
                            item["participation_comparison_status"] = "ESPN_SAYS_DID_NOT_PLAY"
                        elif source.get("did_not_play") is False:
                            item["participation_comparison_status"] = "CONSISTENT_PLAYED"
                        else:
                            item["participation_comparison_status"] = "ESPN_PARTICIPATION_STATUS_MISSING"

                        if espn_minutes is None:
                            item["minutes_comparison_status"] = "ESPN_MINUTES_MISSING_OR_INVALID"
                        elif rounded_candidate is not None and abs(espn_minutes - rounded_candidate) <= 0.01:
                            item["minutes_comparison_status"] = "ESPN_MATCHES_ROUNDED_UP_CANDIDATE"
                        else:
                            item["minutes_comparison_status"] = "MINUTES_DISAGREEMENT_REQUIRES_REVIEW"

                        for nba_field, espn_field, label in (
                            ("points", "points", "points"),
                            ("rebounds_total", "rebounds", "rebounds"),
                            ("assists", "assists", "assists"),
                            ("steals", "steals", "steals"),
                            ("blocks", "blocks", "blocks"),
                            ("three_pointers_made", "three_point_field_goals_made", "3pm"),
                            ("three_pointers_attempted", "three_point_field_goals_attempted", "3pa"),
                        ):
                            left, right = row.get(nba_field), source.get(espn_field)
                            item[label + "_match"] = _same_count(left, right)

                        stat_labels = ("points", "rebounds", "assists", "steals", "blocks", "3pm", "3pa")
                        conflicts = [label for label in stat_labels if item.get(label + "_match") is False]
                        incomplete = [label for label in stat_labels if item.get(label + "_match") is None]
                        item["player_stat_conflict_fields"] = conflicts
                        item["player_stat_incomplete_fields"] = incomplete
                        for label in conflicts:
                            stat_conflict_counts[label] += 1
                        if item["minutes_comparison_status"] == "ESPN_MATCHES_ROUNDED_UP_CANDIDATE":
                            if item["participation_comparison_status"] == "ESPN_SAYS_DID_NOT_PLAY":
                                item["comparison_status"] = "MINUTES_MATCH_WITH_PARTICIPATION_CONFLICT"
                            elif conflicts:
                                item["comparison_status"] = "MINUTES_MATCH_WITH_PLAYER_STAT_CONFLICTS"
                            elif incomplete:
                                item["comparison_status"] = "MINUTES_MATCH_WITH_INCOMPLETE_PLAYER_STATS"
                            else:
                                item["comparison_status"] = "MINUTES_AND_PLAYER_STATS_MATCH"
                        else:
                            item["comparison_status"] = item["minutes_comparison_status"]

        outcome_counts[item["comparison_status"]] += 1
        if item.get("identity_crosscheck_status"):
            identity_counts[item["identity_crosscheck_status"]] += 1
        comparisons.append(item)

    return {
        "status": "COMPARISON_ONLY_NO_SOURCE_WINNER_NO_NORMALIZATION",
        "season": season,
        "nba_m60_rows": len(nba),
        "espn_season_rows_loaded": len(espn),
        "schedule_crosswalk_rows": len(schedules),
        "player_crosswalk_rows": len(players),
        "team_crosswalk_rows": len(teams),
        "unique_game_crosswalk_keys": len(game_map),
        "unique_player_crosswalk_keys": len(player_map),
        "unique_team_crosswalk_keys": len(team_map),
        "crosswalk_audits": crosswalk_audits,
        "ambiguous_crosswalk_key_counts": {
            "schedule": sum("target_id" not in value for value in game_map.values()),
            "player": sum("target_id" not in value for value in player_map.values()),
            "team": sum("target_id" not in value for value in team_map.values()),
        },
        "espn_player_game_keys": len(espn_index),
        "identity_crosscheck_counts": dict(sorted(identity_counts.items())),
        "player_stat_conflict_counts": dict(sorted(stat_conflict_counts.items())),
        "outcome_counts": dict(sorted(outcome_counts.items())),
        "comparisons": comparisons,
        "join_policy": "EXACT_NBA_ID_TO_ESPN_ID_CROSSWALKS_WITH_TEAM_ID_CORROBORATION_NO_NAME_JOIN",
        "source_policy": "PRESERVE_BOTH_SOURCES_NO_AUTOMATIC_WINNER_NO_VALUE_REWRITE",
    }


def _int_or_none(value: Any) -> int | None:
    number = _finite_number(value)
    if number is None or not number.is_integer():
        return None
    return int(number)


def _minutes_seconds(value: Any) -> float | None:
    if value in (None, ""):
        return None
    raw = str(value).strip()
    if ":" in raw:
        parts = raw.split(":")
        if len(parts) != 2:
            return None
        try:
            minutes, seconds = int(parts[0]), int(parts[1])
        except ValueError:
            return None
        if minutes < 0 or not 0 <= seconds <= 60:
            return None
        return float(minutes * 60 + seconds)
    iso = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", raw.upper())
    if iso and any(iso.groups()):
        return (
            int(iso.group(1) or 0) * 3600
            + int(iso.group(2) or 0) * 60
            + float(iso.group(3) or 0)
        )
    number = _finite_number(value)
    return number * 60.0 if number is not None and number >= 0 else None


def _is_nonparticipation_comment(value: Any) -> bool:
    comment = str(value or "").strip().upper()
    return (
        comment.startswith(("DNP", "DND", "NWT"))
        or comment in {"INACTIVE", "NOT WITH TEAM"}
    )


def _sum_player_stat(rows: list[dict[str, Any]], game_field: str, team_field: str,
                     player_field: str, game_id: str, team_id: str,
                     stat_field: str, *, source_kind: str,
                     minutes_field: str = "minutes") -> dict[str, Any]:
    selected = [
        row for row in rows
        if _key(row.get(game_field)) == game_id and _key(row.get(team_field)) == team_id
    ]
    played_rows = []
    excluded_nonparticipation = 0
    unknown_participation = 0
    participation_conflicts = 0
    unknown_rows = []
    for row in selected:
        minutes = _minutes_seconds(row.get(minutes_field))
        if source_kind == "espn":
            did_not_play = row.get("did_not_play")
            if did_not_play is True:
                if minutes is not None and minutes > 0:
                    participation_conflicts += 1
                    unknown_participation += 1
                    unknown_rows.append(row)
                else:
                    excluded_nonparticipation += 1
                continue
            if minutes == 0:
                excluded_nonparticipation += 1
                continue
            if minutes is None:
                unknown_participation += 1
                unknown_rows.append(row)
                continue
        else:
            nonparticipation = _is_nonparticipation_comment(row.get("comment"))
            if nonparticipation:
                if minutes is not None and minutes > 0:
                    participation_conflicts += 1
                    unknown_participation += 1
                    unknown_rows.append(row)
                else:
                    excluded_nonparticipation += 1
                continue
            if minutes == 0:
                excluded_nonparticipation += 1
                continue
            if minutes is None:
                unknown_participation += 1
                unknown_rows.append(row)
                continue
        played_rows.append(row)

    values = [_int_or_none(row.get(stat_field)) for row in played_rows]
    player_ids = [_key(row.get(player_field)) for row in played_rows]
    id_counts = Counter(player_id for player_id in player_ids if player_id is not None)
    missing_id_count = sum(player_id is None for player_id in player_ids)
    duplicate_key_count = sum(count - 1 for count in id_counts.values() if count > 1)
    missing_value_count = sum(value is None for value in values)
    complete = (
        bool(played_rows)
        and unknown_participation == 0
        and missing_id_count == 0
        and duplicate_key_count == 0
        and missing_value_count == 0
    )
    unknown_samples = [
        {
            "player_id": _key(row.get(player_field)),
            "minutes": row.get(minutes_field),
            "participation_status": (
                row.get("did_not_play") if source_kind == "espn"
                else row.get("comment")
            ),
            "stat_value": row.get(stat_field),
        }
        for row in unknown_rows[:20]
    ]
    return {
        "row_count": len(selected),
        "played_row_count": len(played_rows),
        "excluded_nonparticipation_count": excluded_nonparticipation,
        "unknown_participation_count": unknown_participation,
        "participation_conflict_count": participation_conflicts,
        "unknown_participation_samples": unknown_samples,
        "missing_player_id_count": missing_id_count,
        "duplicate_player_key_count": duplicate_key_count,
        "missing_value_count": missing_value_count,
        "sum": sum(values) if complete else None,
    }


def audit_team_steals_for_m60_games(
    nba_m60_rows: Iterable[Mapping[str, Any]],
    nba_player_rows: Iterable[Mapping[str, Any]],
    espn_player_rows: Iterable[Mapping[str, Any]],
    nba_team_rows: Iterable[Mapping[str, Any]],
    espn_team_rows: Iterable[Mapping[str, Any]],
    schedule_crosswalk: Iterable[Mapping[str, Any]],
    team_crosswalk: Iterable[Mapping[str, Any]],
    *,
    nba_schedule_rows: Iterable[Mapping[str, Any]] | None = None,
    player_crosswalk: Iterable[Mapping[str, Any]] | None = None,
    season: int = 2025,
) -> dict[str, Any]:
    """Compare team steals and player-sum reconciliation for teams in M:60 games."""
    m60 = [dict(r) for r in nba_m60_rows]
    nba_players = [dict(r) for r in nba_player_rows]
    espn_players = _season_rows(espn_player_rows, season)
    nba_teams = [dict(r) for r in nba_team_rows]
    espn_teams = _season_rows(espn_team_rows, season)
    schedules = _season_rows(schedule_crosswalk, season)
    teams = _season_rows(team_crosswalk, season)
    game_map = _mapping(schedules, "nba_game_id", "espn_game_id")
    team_map = _mapping(teams, "nba_team_id", "espn_team_id")
    player_maps = (
        _mapping(_season_rows(player_crosswalk, season), "espn_athlete_id", "nba_player_id")
        if player_crosswalk is not None else {}
    )

    m60_game_ids = {
        _key(row.get("game_id")) for row in m60 if _key(row.get("game_id"))
    }
    schedule_rows = [dict(row) for row in (nba_schedule_rows or [])]
    schedule_by_game = {
        _key(row.get("game_id")): row
        for row in schedule_rows
        if _key(row.get("game_id")) in m60_game_ids
    }
    games_missing_schedule_pairing = []
    expected_pairs = set()
    if nba_schedule_rows is not None:
        for game_id in sorted(m60_game_ids):
            schedule_row = schedule_by_game.get(game_id)
            home_id = _key(schedule_row.get("home_team_id")) if schedule_row else None
            away_id = _key(schedule_row.get("away_team_id")) if schedule_row else None
            if not home_id or not away_id or home_id == away_id:
                games_missing_schedule_pairing.append(game_id)
                continue
            expected_pairs.add((game_id, home_id))
            expected_pairs.add((game_id, away_id))
        pairing_basis = "NBA_STATS_SCHEDULE_HOME_AWAY_IDS"
    else:
        expected_pairs = {
            (_key(row.get("game_id")), _key(row.get("team_id")))
            for row in nba_teams
            if _key(row.get("game_id")) in m60_game_ids and _key(row.get("team_id"))
        }
        pairing_basis = "OBSERVED_TEAM_BOX_ROWS_FALLBACK_NOT_COMPLETE"
    pairs = sorted(expected_pairs)
    results = []
    statuses = Counter()
    for nba_game_id, nba_team_id in pairs:
        gm, tm = game_map.get(nba_game_id), team_map.get(nba_team_id)
        item = {"nba_game_id": nba_game_id, "nba_team_id": nba_team_id}
        if not gm or "target_id" not in gm:
            item["status"] = "GAME_CROSSWALK_MISSING_OR_AMBIGUOUS"
        elif not tm or "target_id" not in tm:
            item["status"] = "TEAM_CROSSWALK_MISSING_OR_AMBIGUOUS"
        else:
            espn_game_id, espn_team_id = gm["target_id"], tm["target_id"]
            item.update({
                "espn_game_id": espn_game_id,
                "espn_team_id": espn_team_id,
                "schedule_match_methods": gm["match_methods"],
                "schedule_match_confidences": gm["match_confidences"],
                "team_match_methods": tm["match_methods"],
                "team_match_confidences": tm["match_confidences"],
            })
            nba_box = [
                r for r in nba_teams
                if _key(r.get("game_id")) == nba_game_id and _key(r.get("team_id")) == nba_team_id
            ]
            espn_box = [
                r for r in espn_teams
                if _key(r.get("game_id")) == espn_game_id and _key(r.get("team_id")) == espn_team_id
            ]
            if len(nba_box) != 1 or len(espn_box) != 1:
                item["nba_team_box_row_count"] = len(nba_box)
                item["espn_team_box_row_count"] = len(espn_box)
                item["status"] = "TEAM_BOX_MISSING_OR_DUPLICATED"
            else:
                nba_team_steals = _int_or_none(nba_box[0].get("steals"))
                espn_team_steals = _int_or_none(espn_box[0].get("steals"))
                nba_player_sum = _sum_player_stat(
                    nba_players, "game_id", "team_id", "person_id", nba_game_id, nba_team_id, "steals",
                    source_kind="nba_stats"
                )
                espn_player_sum = _sum_player_stat(
                    espn_players, "game_id", "team_id", "athlete_id", espn_game_id, espn_team_id, "steals",
                    source_kind="espn"
                )
                unknown_participation_crosschecks = []
                for unknown in espn_player_sum["unknown_participation_samples"]:
                    espn_athlete_id = _key(unknown.get("player_id"))
                    player_mapping = player_maps.get(espn_athlete_id) if espn_athlete_id else None
                    if player_crosswalk is None:
                        crosscheck = {
                            **unknown,
                            "status": "NOT_CHECKED_NO_PLAYER_CROSSWALK",
                        }
                    elif player_mapping is None:
                        crosscheck = {
                            **unknown,
                            "status": "NO_PLAYER_CROSSWALK",
                        }
                    elif "target_id" not in player_mapping:
                        crosscheck = {
                            **unknown,
                            "player_crosswalk_targets": player_mapping.get("target_ids", []),
                            "status": "AMBIGUOUS_PLAYER_CROSSWALK",
                        }
                    else:
                        nba_player_id = player_mapping["target_id"]
                        nba_candidates = [
                            row for row in nba_players
                            if _key(row.get("game_id")) == nba_game_id
                            and _key(row.get("team_id")) == nba_team_id
                            and _key(row.get("person_id")) == nba_player_id
                        ]
                        crosscheck = {
                            **unknown,
                            "nba_player_id": nba_player_id,
                            "player_crosswalk_match_methods": player_mapping.get("match_methods", []),
                            "player_crosswalk_match_confidences": player_mapping.get("match_confidences", []),
                            "nba_player_game_row_count": len(nba_candidates),
                        }
                        if not nba_candidates:
                            crosscheck["status"] = "NO_NBA_PLAYER_GAME_ROW"
                        elif len(nba_candidates) > 1:
                            crosscheck["status"] = "DUPLICATE_NBA_PLAYER_GAME_ROWS"
                        else:
                            nba_candidate = nba_candidates[0]
                            nba_minutes = nba_candidate.get("minutes")
                            nba_comment = nba_candidate.get("comment")
                            crosscheck.update({
                                "nba_minutes_raw": nba_minutes,
                                "nba_comment": nba_comment,
                                "nba_steals": nba_candidate.get("steals"),
                            })
                            parsed_nba_minutes = _minutes_seconds(nba_minutes)
                            if _is_nonparticipation_comment(nba_comment) or parsed_nba_minutes == 0:
                                crosscheck["status"] = "NBA_EXPLICIT_NONPARTICIPATION_ESPN_FLAG_FALSE"
                            elif parsed_nba_minutes is not None and parsed_nba_minutes > 0:
                                crosscheck["status"] = "NBA_SAYS_PLAYED_ESPN_MINUTES_MISSING"
                            else:
                                crosscheck["status"] = "NBA_PARTICIPATION_UNKNOWN"
                    unknown_participation_crosschecks.append(crosscheck)

                item.update({
                    "nba_team_box_steals": nba_team_steals,
                    "espn_team_box_steals": espn_team_steals,
                    "nba_player_sum_steals": nba_player_sum["sum"],
                    "espn_player_sum_steals": espn_player_sum["sum"],
                    "nba_player_row_count": nba_player_sum["row_count"],
                    "espn_player_row_count": espn_player_sum["row_count"],
                    "nba_played_player_row_count": nba_player_sum["played_row_count"],
                    "espn_played_player_row_count": espn_player_sum["played_row_count"],
                    "nba_excluded_nonparticipation_rows": nba_player_sum["excluded_nonparticipation_count"],
                    "espn_excluded_nonparticipation_rows": espn_player_sum["excluded_nonparticipation_count"],
                    "nba_unknown_participation_rows": nba_player_sum["unknown_participation_count"],
                    "espn_unknown_participation_rows": espn_player_sum["unknown_participation_count"],
                    "nba_participation_conflicts": nba_player_sum["participation_conflict_count"],
                    "espn_participation_conflicts": espn_player_sum["participation_conflict_count"],
                    "nba_unknown_participation_samples": nba_player_sum["unknown_participation_samples"],
                    "espn_unknown_participation_samples": espn_player_sum["unknown_participation_samples"],
                    "espn_unknown_participation_crosschecks": unknown_participation_crosschecks,
                    "nba_player_rows_missing_steals": nba_player_sum["missing_value_count"],
                    "espn_player_rows_missing_steals": espn_player_sum["missing_value_count"],
                    "nba_player_rows_missing_ids": nba_player_sum["missing_player_id_count"],
                    "espn_player_rows_missing_ids": espn_player_sum["missing_player_id_count"],
                    "nba_duplicate_player_game_keys": nba_player_sum["duplicate_player_key_count"],
                    "espn_duplicate_player_game_keys": espn_player_sum["duplicate_player_key_count"],
                    "team_steals_match": (
                        None if nba_team_steals is None or espn_team_steals is None
                        else nba_team_steals == espn_team_steals
                    ),
                    "nba_player_sum_matches_team_box": (
                        None if nba_player_sum["sum"] is None or nba_team_steals is None
                        else nba_player_sum["sum"] == nba_team_steals
                    ),
                    "espn_player_sum_matches_team_box": (
                        None if espn_player_sum["sum"] is None or espn_team_steals is None
                        else espn_player_sum["sum"] == espn_team_steals
                    ),
                })
                if item["team_steals_match"] is False:
                    item["status"] = "TEAM_STEALS_SOURCE_CONFLICT"
                elif item["nba_player_sum_matches_team_box"] is False or item["espn_player_sum_matches_team_box"] is False:
                    item["status"] = "PLAYER_SUM_VS_TEAM_BOX_CONFLICT"
                elif nba_player_sum["sum"] is None or espn_player_sum["sum"] is None:
                    item["status"] = "PLAYER_STEALS_SUM_INCOMPLETE"
                elif item["team_steals_match"] is True:
                    item["status"] = "TEAM_STEALS_AND_PLAYER_SUMS_RECONCILED"
                else:
                    item["status"] = "TEAM_STEALS_PARTIAL_DATA"
        statuses[item["status"]] += 1
        results.append(item)

    if games_missing_schedule_pairing:
        statuses["M60_GAME_MISSING_SCHEDULE_TEAM_PAIRING"] += len(games_missing_schedule_pairing)
    return {
        "status": "TEAM_LEVEL_STEALS_CROSSCHECK_ONLY_NO_SOURCE_WINNER",
        "affected_games": len(m60_game_ids),
        "affected_game_team_pairs": len(pairs),
        "expected_pairing_basis": pairing_basis,
        "games_missing_schedule_team_pairing": games_missing_schedule_pairing,
        "status_counts": dict(sorted(statuses.items())),
        "comparisons": results,
        "join_policy": "EXACT_GAME_AND_TEAM_ID_CROSSWALKS_ONLY",
    }
