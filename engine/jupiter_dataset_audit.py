"""Schema and consistency audits for a first SportsDataverse NBA CSV pilot.

This module is deliberately descriptive: it does not normalize identities,
invent dates, resolve source conflicts, or write to the archive.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import re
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
        if mins < 0 or not 0 <= secs <= 60:
            return None
        return mins * 60 + secs
    iso_duration = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", raw.upper())
    if iso_duration and any(iso_duration.groups()):
        hours = int(iso_duration.group(1) or 0)
        mins = int(iso_duration.group(2) or 0)
        secs = float(iso_duration.group(3) or 0)
        if secs >= 60:
            return None
        return int(round(hours * 3600 + mins * 60 + secs))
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
    dnd = []
    nwt = []
    inactive = []
    zero_minute_without_status = []
    invalid_minutes = []
    rounding_overflow = []
    minute_formats = Counter()
    comment_counts = Counter()
    for index, row in enumerate(records):
        comment_raw = str(row.get("comment") or "").strip()
        comment = comment_raw.upper()
        if comment_raw:
            comment_counts[comment_raw] += 1
        raw_minutes = row.get("minutes")
        minutes = _minutes_seconds(raw_minutes)
        if _blank(raw_minutes):
            minute_formats["BLANK"] += 1
        elif ":" in str(raw_minutes):
            parts = str(raw_minutes).split(":")
            if len(parts) == 2 and parts[1].strip() == "60":
                minute_formats["MM_SS_ROUNDING_OVERFLOW"] += 1
                rounding_overflow.append(index)
            else:
                minute_formats["MM_SS"] += 1
        elif str(raw_minutes).strip().upper().startswith("PT"):
            minute_formats["ISO_8601_DURATION"] += 1
        else:
            try:
                float(str(raw_minutes).strip())
                minute_formats["NUMERIC"] += 1
            except (TypeError, ValueError):
                minute_formats["UNRECOGNIZED"] += 1

        if comment.startswith("DNP"):
            dnp.append(index)
        elif comment.startswith("DND"):
            dnd.append(index)
        elif comment.startswith("NWT") or comment == "NOT WITH TEAM":
            nwt.append(index)
        elif comment == "INACTIVE":
            inactive.append(index)
        elif _blank(raw_minutes) or minutes == 0:
            zero_minute_without_status.append(index)
        elif minutes is None:
            invalid_minutes.append(index)

    def sample_rows(indices: list[int], limit: int = 100) -> list[dict[str, Any]]:
        fields = ("game_id", "person_id", "team_id", "minutes", "comment", "points")
        return [{"row_index": index, **{field: records[index].get(field) for field in fields}}
                for index in indices[:limit]]

    audit.update({
        "explicit_dnp_row_count": len(dnp),
        "explicit_dnp_samples": sample_rows(dnp),
        "explicit_dnd_row_count": len(dnd),
        "explicit_dnd_samples": sample_rows(dnd),
        "explicit_nwt_row_count": len(nwt),
        "explicit_nwt_samples": sample_rows(nwt),
        "explicit_inactive_row_count": len(inactive),
        "explicit_nonparticipation_row_count": len(dnp) + len(dnd) + len(nwt) + len(inactive),
        "blank_minutes_without_explicit_status_count": len(zero_minute_without_status),
        "blank_minutes_without_explicit_status_samples": sample_rows(zero_minute_without_status),
        "invalid_minutes_count": len(invalid_minutes),
        "invalid_minutes_samples": sample_rows(invalid_minutes),
        "minutes_rounding_overflow_count": len(rounding_overflow),
        "minutes_rounding_overflow_samples": sample_rows(rounding_overflow, limit=1000),
        "minutes_format_counts": dict(sorted(minute_formats.items())),
        "most_common_comment_values": comment_counts.most_common(20),
        "normalization_performed": False,
        "archive_write_performed": False,
    })
    if audit["missing_required_columns"] or audit["rows_missing_key_fields"] or invalid_minutes or audit["duplicate_keys"]:
        audit["status"] = "QUARANTINE_OR_REVIEW_REQUIRED"
    elif zero_minute_without_status or rounding_overflow:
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
