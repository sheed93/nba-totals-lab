"""Independent, append-only CLV measurement primitives for NEPTUNE.

This module deliberately does not import or alter the prediction model. It owns
market identity, forecast/entry/closing selection, immutable event recording,
and derived market metrics only.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import fcntl
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

MARKET_ID_FIELDS = (
    "provider", "market_type", "period", "scope",
    "overtime_included", "settlement_rules",
)
ENTRY_WINDOW_BEFORE = timedelta(hours=24)
ENTRY_WINDOW_END = timedelta(hours=1)


class CLVValidationError(ValueError):
    """Raised when a measurement record violates a CLV business rule."""


def parse_utc(value: str | datetime) -> datetime:
    """Parse an offset-aware timestamp and normalize it to UTC."""
    dt = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise CLVValidationError("timestamp must include a timezone offset")
    return dt.astimezone(timezone.utc)


def iso_utc(value: str | datetime) -> str:
    return parse_utc(value).isoformat().replace("+00:00", "Z")


def market_id_from_identity(identity: dict[str, Any], *, provider_market_id: str | None = None) -> str:
    """Stable provider-scoped market identity; line and odds are intentionally excluded."""
    missing = [key for key in MARKET_ID_FIELDS if key not in identity or identity[key] is None or identity[key] == ""]
    if missing:
        raise CLVValidationError("market identity missing: " + ", ".join(missing))
    if not isinstance(identity["overtime_included"], bool):
        raise CLVValidationError("overtime_included must be boolean")
    canonical = {key: identity[key] for key in MARKET_ID_FIELDS}
    if provider_market_id is not None:
        provider_market_id = str(provider_market_id).strip()
        if not provider_market_id:
            raise CLVValidationError("provider_market_id must be non-empty when supplied")
        canonical["provider_market_id"] = provider_market_id
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "mkt_" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _valid_market_observation(snapshot: dict[str, Any]) -> bool:
    line = snapshot.get("market_line")
    odds = (snapshot.get("over_odds"), snapshot.get("under_odds"))
    probabilities = (snapshot.get("over_probability"), snapshot.get("under_probability"))
    valid_line = isinstance(line, (int, float)) and not isinstance(line, bool) and math.isfinite(float(line))
    valid_odds = any(isinstance(x, (int, float)) and not isinstance(x, bool)
                     and math.isfinite(float(x)) and float(x) > 0 for x in odds)
    valid_probabilities = any(isinstance(x, (int, float)) and not isinstance(x, bool)
                              and math.isfinite(float(x)) and 0 <= float(x) <= 1
                              for x in probabilities)
    return valid_line or valid_odds or valid_probabilities


def _same_market(row: dict[str, Any], *, game_id: str, market_id: str, source: str) -> bool:
    return (
        str(row.get("game_id", row.get("match_id", ""))) == str(game_id)
        and row.get("market_id") == market_id
        and row.get("source") == source
    )


def validate_forecast(record: dict[str, Any]) -> dict[str, Any]:
    required = ("record_id", "game_id", "market_id", "source", "forecast_captured_at", "tipoff_at")
    if any(not record.get(k) for k in required):
        raise CLVValidationError("forecast missing required identity or timestamp")
    if parse_utc(record["forecast_captured_at"]) >= parse_utc(record["tipoff_at"]):
        raise CLVValidationError("forecast must be strictly before tipoff")
    return dict(record)


def select_forecast(records: Iterable[dict[str, Any]], *, game_id: str, market_id: str, source: str, tipoff_at: str) -> dict[str, Any] | None:
    tipoff = parse_utc(tipoff_at)
    valid = []
    for row in records:
        if not _same_market(row, game_id=game_id, market_id=market_id, source=source):
            continue
        try:
            captured = parse_utc(row["forecast_captured_at"])
        except (KeyError, TypeError, ValueError, CLVValidationError):
            continue
        if captured < tipoff and row.get("projected_total") is not None:
            valid.append((captured, row))
    return dict(max(valid, key=lambda item: item[0])[1]) if valid else None


def entry_window(tipoff_at: str | datetime) -> tuple[datetime, datetime]:
    tipoff = parse_utc(tipoff_at)
    return tipoff - ENTRY_WINDOW_BEFORE, tipoff - ENTRY_WINDOW_END


def select_entry_snapshot(snapshots: Iterable[dict[str, Any]], *, game_id: str, market_id: str, source: str, tipoff_at: str) -> dict[str, Any] | None:
    start, end = entry_window(tipoff_at)
    valid = []
    for row in snapshots:
        if not _same_market(row, game_id=game_id, market_id=market_id, source=source) or not _valid_market_observation(row):
            continue
        try:
            captured = parse_utc(row["captured_at"])
        except (KeyError, TypeError, ValueError, CLVValidationError):
            continue
        if start <= captured <= end:
            valid.append((captured, row))
    return dict(min(valid, key=lambda item: item[0])[1]) if valid else None


def create_entry_record(snapshot: dict[str, Any] | None, *, record_id: str, game_id: str, market_id: str, source: str, tipoff_at: str, created_at: str, entry_source: str | None = None, side: str | None = None, is_partial: bool = False) -> dict[str, Any] | None:
    """Create one immutable entry from the first valid observation; no snapshot means no entry."""
    if snapshot is None:
        return None
    if not _valid_market_observation(snapshot):
        raise CLVValidationError("entry requires a valid market observation (line or odds)")
    if not _same_market(snapshot, game_id=game_id, market_id=market_id, source=source):
        raise CLVValidationError("entry snapshot market identity mismatch")
    captured = parse_utc(snapshot["captured_at"])
    start, end = entry_window(tipoff_at)
    if not start <= captured <= end:
        raise CLVValidationError("entry snapshot outside inclusive entry window")
    created = parse_utc(created_at)
    if created < captured:
        raise CLVValidationError("entry creation cannot precede its snapshot")
    if side not in (None, "over", "under"):
        raise CLVValidationError("side must be over, under, or null")
    return {
        "record_type": "entry_record", "record_id": record_id,
        "game_id": str(game_id), "market_id": market_id, "source": source,
        "entry_line": snapshot.get("market_line"),
        "entry_over_odds": snapshot.get("over_odds"),
        "entry_under_odds": snapshot.get("under_odds"),
        "entry_over_probability": snapshot.get("over_probability"),
        "entry_under_probability": snapshot.get("under_probability"),
        "entry_captured_at": iso_utc(captured), "entry_created_at": iso_utc(created),
        "entry_source": entry_source, "entry_is_partial": bool(is_partial or snapshot.get("market_line") is None),
        "side": side, "tipoff_at": iso_utc(tipoff_at),
    }


def late_snapshot_summary(entry: dict[str, Any], snapshots: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Derive late-arrival metadata without mutating the immutable entry record."""
    start, end = entry_window(entry["tipoff_at"])
    created = parse_utc(entry["entry_created_at"])
    late = []
    for row in snapshots:
        if not _same_market(row, game_id=entry["game_id"], market_id=entry["market_id"], source=entry["source"]):
            continue
        if not _valid_market_observation(row):
            continue
        try:
            captured = parse_utc(row["captured_at"])
            received = parse_utc(row.get("received_at") or row["captured_at"])
        except (KeyError, TypeError, ValueError, CLVValidationError):
            continue
        if start <= captured <= end and received > created and captured != parse_utc(entry["entry_captured_at"]):
            late.append(row)
    unique = {str(x.get("snapshot_id") or x.get("record_id") or x.get("captured_at")): x for x in late}
    detected = min((parse_utc(x.get("received_at") or x["captured_at"]) for x in unique.values()), default=None)
    return {
        "entry_is_partial": bool(entry.get("entry_is_partial")),
        "late_snapshot_count": len(unique),
        "late_snapshot_detected_at": iso_utc(detected) if detected else None,
    }


def select_closing_snapshot(snapshots: Iterable[dict[str, Any]], *, game_id: str, market_id: str, source: str, tipoff_at: str) -> dict[str, Any] | None:
    tipoff = parse_utc(tipoff_at)
    valid = []
    for row in snapshots:
        if not _same_market(row, game_id=game_id, market_id=market_id, source=source) or not _valid_market_observation(row):
            continue
        try:
            captured = parse_utc(row["captured_at"])
        except (KeyError, TypeError, ValueError, CLVValidationError):
            continue
        if captured < tipoff:
            valid.append((captured, row))
    return dict(max(valid, key=lambda item: item[0])[1]) if valid else None


def calculate_metrics(*, entry_line: float | None, closing_line: float | None, side: str | None, projected_total: float | None = None, actual_total: float | None = None) -> dict[str, float | None]:
    """Keep raw market movement, side-oriented CLV, model edge and accuracy separate."""
    line_movement = None
    favorable = None
    edge = None
    accuracy = None
    if entry_line is not None and closing_line is not None:
        line_movement = float(closing_line) - float(entry_line)
        if side == "over":
            favorable = float(entry_line) - float(closing_line)
        elif side == "under":
            favorable = float(closing_line) - float(entry_line)
    if projected_total is not None and entry_line is not None:
        edge = float(projected_total) - float(entry_line)
    if projected_total is not None and actual_total is not None:
        accuracy = float(projected_total) - float(actual_total)
    return {"line_movement_raw": line_movement, "clv_favorable": favorable, "edge_initial": edge, "accuracy": accuracy}



def _finite_number(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def summarize_metric_coverage(rows: Iterable[dict[str, Any]]) -> dict[str, int]:
    """Count independently calculable metrics; null, blank and non-finite values never count."""
    counts = {
        "line_movement_raw_count": 0,
        "clv_favorable_count": 0,
        "edge_initial_count": 0,
        "accuracy_count": 0,
    }
    for row in rows:
        entry_line = row.get("entry_line")
        closing_line = row.get("closing_line")
        side = row.get("side")
        projected = row.get("projected_total")
        actual = row.get("actual_total")
        has_entry = _finite_number(entry_line)
        has_close = _finite_number(closing_line)
        has_projection = _finite_number(projected)
        has_actual = _finite_number(actual)
        if has_entry and has_close:
            counts["line_movement_raw_count"] += 1
            if side in ("over", "under"):
                counts["clv_favorable_count"] += 1
        if has_entry and has_projection:
            counts["edge_initial_count"] += 1
        if has_projection and has_actual:
            counts["accuracy_count"] += 1
    return counts


def tipoff_correction_event(*, game_id: str, old_tipoff_at: str, new_tipoff_at: str, corrected_at: str, entry_exists: bool) -> dict[str, Any]:
    return {
        "event_type": "tipoff_correction", "game_id": str(game_id),
        "old_tipoff_at": iso_utc(old_tipoff_at), "new_tipoff_at": iso_utc(new_tipoff_at),
        "corrected_at": iso_utc(corrected_at),
        "policy": "preserve_entry_and_context" if entry_exists else "use_latest_official_value_for_future_entry",
    }


def append_once(path: str | Path, record: dict[str, Any], *, key_fields: tuple[str, ...] = ("record_id",)) -> bool:
    """Atomically append an immutable event under a POSIX sidecar lock.

    Entry records additionally enforce the logical one-entry-per-game/market
    rule, independent of record_id. The read/check/write sequence is protected
    by the same lock. Unsupported platforms fail closed rather than silently
    weakening uniqueness.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(path.name + ".lock")
    try:
        lock_handle = lock_path.open("a", encoding="utf-8")
    except OSError as exc:
        raise RuntimeError("cannot open CLV ledger lock") from exc
    try:
        try:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        except (AttributeError, OSError) as exc:
            raise RuntimeError("atomic CLV ledger locking unavailable") from exc
        rows = []
        if path.exists():
            with path.open(encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, 1):
                    if line.strip():
                        try:
                            rows.append(json.loads(line))
                        except json.JSONDecodeError as exc:
                            raise CLVValidationError(
                                f"invalid JSONL at {path}:{line_number}; refusing append"
                            ) from exc
        key = tuple(record.get(k) for k in key_fields)
        if any(tuple(row.get(k) for k in key_fields) == key for row in rows):
            return False
        if record.get("record_type") == "entry_record":
            logical_key = (str(record.get("game_id")), str(record.get("market_id")),
                           "first_valid_snapshot_in_window")
            for row in rows:
                if row.get("record_type") != "entry_record":
                    continue
                existing = (str(row.get("game_id")), str(row.get("market_id")),
                            "first_valid_snapshot_in_window")
                if existing == logical_key:
                    return False
        payload = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        return True
    finally:
        try:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
        finally:
            lock_handle.close()
