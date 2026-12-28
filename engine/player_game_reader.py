"""Explicit field-mapped reader for player-game boxscore rows.

This is a provider-neutral parsing layer, not a provider API client. A provider
adapter must supply a reviewed field map. Unknown identities are quarantined.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping
import math

STAT_KEYS = ("points", "rebounds", "offensive_rebounds", "defensive_rebounds",
             "assists", "steals", "blocks", "turnovers", "personal_fouls",
             "three_pointers_made", "three_pointers_attempted",
             "field_goals_made", "field_goals_attempted",
             "free_throws_made", "free_throws_attempted", "plus_minus")
PARTICIPATION = {"PLAYED", "DNP", "INACTIVE", "NOT_WITH_TEAM", "UNKNOWN"}

def _get(row: Mapping[str, Any], field: str | None) -> Any:
    return row.get(field) if field else None

def _number(value: Any, field: str) -> float | None:
    if value in (None, "", "—", "-", "N/A", "null"):
        return None
    if isinstance(value, bool):
        raise ValueError("invalid_numeric_value:" + field)
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid_numeric_value:" + field) from exc
    if not math.isfinite(number):
        raise ValueError("non_finite_numeric_value:" + field)
    if field != "plus_minus" and number < 0:
        raise ValueError("negative_stat:" + field)
    return number

def parse_minutes(value: Any) -> int | None:
    """Convert numeric minutes or MM:SS to seconds; null stays unknown."""
    if value in (None, "", "—", "-", "N/A"):
        return None
    if isinstance(value, bool):
        raise ValueError("invalid_minutes")
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)) or value < 0 or value > 65:
            raise ValueError("invalid_minutes")
        return int(round(float(value) * 60))
    raw = str(value).strip()
    if ":" in raw:
        parts = raw.split(":")
        if len(parts) != 2:
            raise ValueError("invalid_minutes")
        try:
            minutes, seconds = int(parts[0]), int(parts[1])
        except ValueError as exc:
            raise ValueError("invalid_minutes") from exc
        if minutes < 0 or not 0 <= seconds < 60 or minutes > 65:
            raise ValueError("invalid_minutes")
        return minutes * 60 + seconds
    try:
        return parse_minutes(float(raw))
    except ValueError as exc:
        raise ValueError("invalid_minutes") from exc

def normalize_player_game_rows(
    rows: Iterable[Mapping[str, Any]], *, provider: str,
    field_map: Mapping[str, Any], player_registry: Mapping[str, Any],
    team_registry: Mapping[str, Any], ingested_at_utc: str,
    raw_payload_hash: str,
) -> dict[str, Any]:
    """Normalize rows using explicit provider field mappings and exact ID crosswalks.

    field_map requires keys game_id, game_date_utc, player_external_id,
    team_external_id, source_record_id, minutes and stats. Optional keys include
    opponent_team_external_id, season_id, started, participation_status.
    stats maps canonical stat names to provider column names.
    """
    from engine.player_identity import resolve_player_id
    from engine.team_identity import resolve_team_id
    from engine.historical_store import canonical_hash, validate_player_game_fact

    required_map = ("game_id", "game_date_utc", "player_external_id",
                    "team_external_id", "source_record_id", "minutes", "stats")
    missing_map = [key for key in required_map if key not in field_map]
    if missing_map:
        raise ValueError("field_map_missing:" + ",".join(missing_map))
    output, rejected = [], []
    for index, row in enumerate(rows):
        try:
            if not isinstance(row, Mapping):
                raise ValueError("row_must_be_object")
            game_id = _get(row, field_map["game_id"])
            game_date = _get(row, field_map["game_date_utc"])
            player_external = _get(row, field_map["player_external_id"])
            team_external = _get(row, field_map["team_external_id"])
            source_record = _get(row, field_map["source_record_id"])
            if any(v in (None, "") for v in (game_id, game_date, player_external, team_external, source_record)):
                raise ValueError("missing_game_player_team_or_source_id")
            player_id = resolve_player_id(player_registry, provider=provider, external_id=str(player_external))
            team_id = resolve_team_id(team_registry, provider=provider, external_id=str(team_external))
            if player_id is None:
                raise ValueError("unresolved_player_provider_id")
            if team_id is None:
                raise ValueError("unresolved_team_provider_id")
            minutes = parse_minutes(_get(row, field_map["minutes"]))
            status_field = field_map.get("participation_status")
            status = str(_get(row, status_field) or ("PLAYED" if minutes and minutes > 0 else "UNKNOWN")).upper()
            if status not in PARTICIPATION:
                raise ValueError("invalid_participation_status")
            if minutes is None:
                if status in {"DNP", "INACTIVE", "NOT_WITH_TEAM"}:
                    minutes = 0
                else:
                    raise ValueError("minutes_missing_for_unknown_or_played_status")
            stats = {}
            for stat, source_field in field_map["stats"].items():
                if stat not in STAT_KEYS:
                    raise ValueError("unsupported_stat_key:" + str(stat))
                stats[stat] = _number(_get(row, source_field), stat)
            date_text = str(game_date)
            parsed_date = datetime.fromisoformat(date_text.replace("Z", "+00:00"))
            if parsed_date.tzinfo is None:
                parsed_date = parsed_date.replace(tzinfo=timezone.utc)
            fact = {
                "player_id": player_id, "game_id": str(game_id),
                "game_date_utc": parsed_date.astimezone(timezone.utc).isoformat(),
                "season_id": _get(row, field_map.get("season_id")),
                "team_id": team_id, "minutes_seconds": minutes,
                "participation_status": status,
                "started": _get(row, field_map.get("started")),\n                "is_home": _get(row, field_map.get("is_home")),
                "stats": stats, "source_provider": provider,
                "source_record_id": str(source_record),
                "source_published_at": _get(row, field_map.get("source_published_at")),
                "source_updated_at": _get(row, field_map.get("source_updated_at")),
                "ingested_at_utc": ingested_at_utc,
                "raw_payload_hash": raw_payload_hash,
                "row_payload_hash": canonical_hash(row),
            }
            opponent_external = _get(row, field_map.get("opponent_team_external_id"))
            if opponent_external not in (None, ""):
                opponent_id = resolve_team_id(team_registry, provider=provider, external_id=str(opponent_external))
                if opponent_id is None:
                    raise ValueError("unresolved_opponent_provider_id")
                fact["opponent_team_id"] = opponent_id
            output.append(validate_player_game_fact(fact))
        except Exception as exc:
            rejected.append({"row_index": index, "reason": str(exc)})
    return {
        "facts": output, "accepted_rows": len(output), "rejected_rows": rejected,
        "status": "CLEAN" if not rejected else "PARTIAL_WITH_QUARANTINE",
        "identity_policy": "EXACT_PROVIDER_CROSSWALK_ONLY",
    }
