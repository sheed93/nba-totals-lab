"""Schema and consistency audits for a first SportsDataverse NBA CSV pilot.

This module is deliberately descriptive: it does not normalize identities,
invent dates, resolve source conflicts, or write to the archive.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Iterable, Mapping


PLAYER_REQUIRED = (
    "team_id", "person_id", "comment", "minutes", "points", "rebounds_total",
    "assists", "steals", "blocks", "three_pointers_made",
    "three_pointers_attempted", "game_id", "season", "season_type_id",
)
TEAM_REQUIRED = (
    "team_id", "team_tricode", "game_id", "season", "season_type_id",
    "points", "field_goals_made", "field_goals_attempted",
    "three_pointers_made", "three_pointers_attempted", "rebounds_total",
    "assists", "steals", "blocks", "turnovers",
)
SCHEDULE_REQUIRED = ("game_id", "season", "game_date_time_utc", "home_team_id",
                     "away_team_id", "game_status")


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _minutes_seconds(value: Any) -> int | None:
    if _blank(value):
        return None
    raw = str(value).strip()
    if ":" in raw:
        parts = raw.split(":")
        if len(parts) != 2:
            return None
        try:
            mins, secs = int(parts[0]), int(parts[1])
        except ValueError:
            return None
        if mins < 0 or not 0 <= secs < 60:
            return None
        return mins * 60 + secs
    try:
        number = float(raw)
    except (TypeError, ValueError):
        return None
    if number < 0:
        return None
    return int(round(number * 60))


def _duplicates(rows: list[Mapping[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    counts = Counter(tuple(str(row.get(key, "")) for key in keys) for row in rows)
    return [{"key": list(key), "count": count} for key, count in counts.items() if count > 1]


def _common_audit(rows: list[Mapping[str, Any]], required: tuple[str, ...],
                  key_fields: tuple[str, ...]) -> dict[str, Any]:
    missing_columns = sorted(set(required) - set().union(*(set(row) for row in rows))) if rows else list(required)
    null_counts = {field: sum(_blank(row.get(field)) for row in rows) for field in required}
    missing_key_rows = sum(any(_blank(row.get(field)) for field in key_fields) for row in rows)
    return {
        "row_count": len(rows),
        "missing_required_columns": missing_columns,
        "null_counts_required_fields": null_counts,
        "rows_missing_key_fields": missing_key_rows,
        "duplicate_keys": _duplicates(rows, key_fields),
        "status": "SCHEMA_REVIEW_REQUIRED" if missing_columns else "SCHEMA_PRESENT",
    }


def audit_sportsdataverse_player_boxscores(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    records = list(rows)
    audit = _common_audit(records, PLAYER_REQUIRED,
                          ("game_id", "person_id", "season", "season_type_id"))
    dnp = []
    zero_minute_without_status = []
    invalid_minutes = []
    for index, row in enumerate(records):
        comment = str(row.get("comment") or "").strip().upper()
        minutes = _minutes_seconds(row.get("minutes"))
        if comment.startswith("DNP") or comment in {"INACTIVE", "NOT WITH TEAM"}:
            dnp.append(index)
        elif _blank(row.get("minutes")) or minutes == 0:
            zero_minute_without_status.append(index)
        elif minutes is None:
            invalid_minutes.append(index)
    audit.update({
        "explicit_dnp_row_count": len(dnp),
        "explicit_dnp_row_indices": dnp,
        "blank_minutes_without_explicit_status_count": len(zero_minute_without_status),
        "invalid_minutes_count": len(invalid_minutes),
        "normalization_performed": False,
        "archive_write_performed": False,
    })
    if audit["missing_required_columns"] or audit["rows_missing_key_fields"] or invalid_minutes or audit["duplicate_keys"]:
        audit["status"] = "QUARANTINE_OR_REVIEW_REQUIRED"
    elif zero_minute_without_status:
        audit["status"] = "PARTIAL_SEMANTIC_REVIEW_REQUIRED"
    else:
        audit["status"] = "RAW_SCHEMA_AUDIT_PASSED"
    return audit


def audit_sportsdataverse_team_boxscores(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    records = list(rows)
    audit = _common_audit(records, TEAM_REQUIRED,
                          ("game_id", "team_id", "season", "season_type_id"))
    teams_per_game: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for row in records:
        game_key = (str(row.get("game_id", "")), str(row.get("season", "")),
                    str(row.get("season_type_id", "")))
        if not _blank(row.get("team_id")):
            teams_per_game[game_key].add(str(row["team_id"]))
    cardinality = Counter(len(teams) for teams in teams_per_game.values())
    audit["games_by_distinct_team_count"] = {str(k): v for k, v in sorted(cardinality.items())}
    audit["games_not_containing_exactly_two_team_ids"] = [
        {"game_key": list(key), "distinct_team_count": len(teams)}
        for key, teams in teams_per_game.items() if len(teams) != 2
    ]
    audit["normalization_performed"] = False
    audit["archive_write_performed"] = False
    if audit["missing_required_columns"] or audit["rows_missing_key_fields"] or audit["duplicate_keys"]:
        audit["status"] = "QUARANTINE_OR_REVIEW_REQUIRED"
    elif audit["games_not_containing_exactly_two_team_ids"]:
        audit["status"] = "TEAM_PAIRING_REVIEW_REQUIRED"
    else:
        audit["status"] = "RAW_SCHEMA_AUDIT_PASSED"
    return audit


def audit_sportsdataverse_schedule(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    records = list(rows)
    audit = _common_audit(records, SCHEDULE_REQUIRED,
                          ("game_id", "season", "game_date_time_utc", "home_team_id", "away_team_id", "game_status"))
    status_labels = {"1": "SCHEDULED", "2": "IN_PROGRESS", "3": "FINAL"}
    statuses = Counter(status_labels.get(str(row.get("game_status") or ""), "UNKNOWN")
                       for row in records)
    audit["status_counts"] = dict(sorted(statuses.items()))
    for flag in ("in_player_boxscores", "in_team_boxscores", "in_pbp"):
        if records and any(flag in row for row in records):
            present = sum(row.get(flag) is True for row in records)
            audit[flag + "_games_present"] = present
            audit[flag + "_coverage_fraction"] = present / len(records)
    audit["normalization_performed"] = False
    audit["archive_write_performed"] = False
    if audit["missing_required_columns"] or audit["rows_missing_key_fields"] or audit["duplicate_keys"]:
        audit["status"] = "QUARANTINE_OR_REVIEW_REQUIRED"
    else:
        audit["status"] = "RAW_SCHEMA_AUDIT_PASSED"
    return audit
