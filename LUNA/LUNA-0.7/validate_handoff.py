#!/usr/bin/env python3
"""Strict LUNA 0.6 handoff validator for the LUNA 0.7 preparation phase.

Install:
    python -m pip install jsonschema

Run from the repository root:
    python LUNA/LUNA-0.7/validate_handoff.py

Optional paths:
    python LUNA/LUNA-0.7/validate_handoff.py --schema path/to/schema.json --package path/to/package.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


LUNA_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = LUNA_DIR / "LUNA-0.6" / "handoff-schema.json"
DEFAULT_PACKAGE = LUNA_DIR / "LUNA-0.6" / "example-game-context-package.json"


class DuplicateKeyError(ValueError):
    pass


def reject_non_json_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON numeric constant is forbidden: {value}")


def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(f"Duplicate JSON object key: {key}")
        result[key] = value
    return result


def parse_finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Numeric value is out of range: {value}")
    return number


def load_strict_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(
            handle,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_non_json_constant,
            parse_float=parse_finite_float,
        )


def parse_utc(value: Any, label: str, errors: list[str]) -> datetime | None:
    if not isinstance(value, str):
        errors.append(f"{label}: expected an ISO-8601 UTC string.")
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        errors.append(f"{label}: invalid ISO-8601 datetime: {value!r}.")
        return None
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        errors.append(f"{label}: timestamp must explicitly use UTC (Z or +00:00).")
        return None
    return parsed.astimezone(timezone.utc)


def unique_ids(records: list[dict[str, Any]], key: str, label: str, errors: list[str]) -> set[str]:
    seen: set[str] = set()
    for index, record in enumerate(records):
        value = record.get(key)
        if not isinstance(value, str) or not value:
            continue  # The JSON Schema validator reports the structural error.
        if value in seen:
            errors.append(f"{label}[{index}]: duplicate {key}={value!r}.")
        seen.add(value)
    return seen


def validate_semantics(package: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    cutoff = parse_utc(package.get("information_cutoff_utc"), "information_cutoff_utc", errors)
    created = parse_utc(package.get("created_at_utc"), "created_at_utc", errors)
    if cutoff and created and created < cutoff:
        errors.append("created_at_utc must be at or after information_cutoff_utc.")

    game = package["game"]
    if not package["package_id"].strip():
        errors.append("package_id must not be blank.")
    for field in ("game_id", "home_team_id", "away_team_id"):
        if not game[field].strip():
            errors.append(f"game.{field} must not be blank.")
    if game["home_team_id"] == game["away_team_id"]:
        errors.append("game.home_team_id and game.away_team_id must be different.")

    scheduled_start = parse_utc(
        game.get("scheduled_start_utc"),
        "game.scheduled_start_utc",
        errors,
    )
    if cutoff and scheduled_start and cutoff > scheduled_start:
        errors.append(
            "information_cutoff_utc must not be after scheduled_start_utc "
            "for a pregame context package."
        )

    coverage = package["coverage"]
    assessed = set(coverage["modules_assessed"])
    usable = set(coverage["modules_with_usable_evidence"])
    if not usable.issubset(assessed):
        errors.append("coverage.modules_with_usable_evidence must be a subset of modules_assessed.")

    signals = package["signals"]
    influences = package["influences"]
    signal_ids = unique_ids(signals, "signal_id", "signals", errors)
    unique_ids(influences, "influence_id", "influences", errors)

    withheld = {item["item_ref"] for item in package["exclusions"]}
    for records, key, label in ((signals, "signal_id", "signals"), (influences, "influence_id", "influences")):
        for index, record in enumerate(records):
            if record.get(key) in withheld:
                errors.append(f"{label}[{index}]: {record[key]!r} is listed in exclusions but still included.")

    signal_by_id = {
        signal["signal_id"]: signal
        for signal in signals
        if isinstance(signal.get("signal_id"), str)
    }

    for index, signal in enumerate(signals):
        label = f"signals[{index}]"
        module = signal["module"]
        if module not in assessed:
            errors.append(f"{label}: module {module!r} is not listed in coverage.modules_assessed.")
        if (
            module not in usable
            and signal["qualification_status"] in ("verified", "qualified")
        ):
            errors.append(
                f"{label}: verified/qualified signal module {module!r} "
                "is not listed in modules_with_usable_evidence."
            )

        observed = parse_utc(signal["observed_at_utc"], f"{label}.observed_at_utc", errors)
        if cutoff and observed and observed > cutoff:
            errors.append(f"{label}: observed_at_utc is after the package information cutoff.")

        if signal.get("published_at_utc") is not None and observed:
            published = parse_utc(signal["published_at_utc"], f"{label}.published_at_utc", [])
            if published and published > observed:
                errors.append(f"{label}: published_at_utc is after observed_at_utc.")

        for field in ("published_at_utc", "valid_from_utc", "valid_until_utc"):
            raw = signal.get(field)
            if raw is None:
                continue
            parsed = parse_utc(raw, f"{label}.{field}", errors)
            if not cutoff or not parsed:
                continue
            if field == "published_at_utc" and parsed > cutoff:
                errors.append(f"{label}: published_at_utc is after the package information cutoff.")
            elif field == "valid_from_utc" and parsed > cutoff:
                errors.append(f"{label}: signal is not yet valid at the package information cutoff.")
            elif field == "valid_until_utc" and parsed <= cutoff:
                errors.append(f"{label}: signal has expired at or before the package information cutoff.")

    for index, influence in enumerate(influences):
        label = f"influences[{index}]"
        linked = influence["linked_signal_ids"]
        missing = [signal_id for signal_id in linked if signal_id not in signal_ids]
        if missing:
            errors.append(f"{label}: linked_signal_ids contains unknown signal IDs: {missing}.")
        provisional = [
            signal_id for signal_id in linked
            if signal_id in signal_by_id
            and signal_by_id[signal_id]["qualification_status"] == "provisional"
        ]
        if provisional:
            errors.append(f"{label}: quantitative influence cannot rely on provisional signals: {provisional}.")

        status = influence["status"]
        estimate = influence.get("estimate")
        lower = influence.get("lower_bound")
        upper = influence.get("upper_bound")
        distribution_ref = influence.get("distribution_ref")
        reason = influence.get("not_estimable_reason")

        for name, value in (("estimate", estimate), ("lower_bound", lower), ("upper_bound", upper)):
            if value is not None and not math.isfinite(value):
                errors.append(f"{label}: {name} must be finite.")

        if (lower is None) != (upper is None):
            errors.append(f"{label}: lower_bound and upper_bound must either both be null/absent or both be numeric.")
        if lower is not None and upper is not None and lower > upper:
            errors.append(f"{label}: lower_bound cannot exceed upper_bound.")
        if estimate is not None and lower is not None and upper is not None:
            if not lower <= estimate <= upper:
                errors.append(f"{label}: estimate must lie within [lower_bound, upper_bound].")

        if status == "not_estimable":
            if any(value is not None for value in (estimate, lower, upper, distribution_ref)):
                errors.append(f"{label}: not_estimable requires estimate, bounds and distribution_ref to be null or absent.")
            if not isinstance(reason, str) or not reason.strip():
                errors.append(f"{label}: not_estimable requires a non-empty not_estimable_reason.")
        elif status == "estimable":
            has_point = isinstance(estimate, (int, float)) and not isinstance(estimate, bool) and math.isfinite(estimate)
            has_distribution = isinstance(distribution_ref, str) and bool(distribution_ref.strip())
            if not (has_point or has_distribution):
                errors.append(f"{label}: estimable requires a finite estimate or a non-empty distribution_ref.")
            if reason:
                errors.append(f"{label}: not_estimable_reason must be absent/null when status is estimable.")
        elif status == "descriptive_only":
            if any(value is not None for value in (estimate, lower, upper, distribution_ref)):
                errors.append(f"{label}: descriptive_only cannot carry numerical estimates or a distribution reference.")

    if package["status"] == "not_ready":
        errors.append("Package status is not_ready; it must not be forwarded to a downstream consumer.")
    if package["status"] == "ready" and package["quality"]["freshness_state"] == "stale":
        errors.append("Package cannot be status=ready while quality.freshness_state=stale.")
    if package["status"] == "ready" and package["quality"]["evidence_quality"] == "insufficient":
        errors.append("Package cannot be status=ready while quality.evidence_quality=insufficient.")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a LUNA Game Context Package.")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA, help="Path to the Draft 2020-12 JSON Schema.")
    parser.add_argument("--package", type=Path, default=DEFAULT_PACKAGE, help="Path to the package JSON.")
    args = parser.parse_args()

    try:
        schema = load_strict_json(args.schema)
        package = load_strict_json(args.package)
    except (OSError, json.JSONDecodeError, DuplicateKeyError, ValueError) as exc:
        print(f"INPUT ERROR: {exc}", file=sys.stderr)
        return 2

    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:  # jsonschema raises SchemaError; keep the CLI fail-closed.
        print(f"SCHEMA ERROR: {exc}", file=sys.stderr)
        return 2

    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    schema_errors = sorted(
        validator.iter_errors(package),
        key=lambda error: (list(map(str, error.absolute_path)), error.message),
    )
    if schema_errors:
        print(f"FAIL — {len(schema_errors)} JSON Schema violation(s):")
        for error in schema_errors:
            location = ".".join(map(str, error.absolute_path)) or "<root>"
            print(f"  - {location}: {error.message}")
        return 1

    semantic_errors = validate_semantics(package)
    if semantic_errors:
        print(f"FAIL — {len(semantic_errors)} semantic violation(s):")
        for error in semantic_errors:
            print(f"  - {error}")
        return 1

    print("PASS — JSON Schema and semantic validation succeeded.")
    print(f"Package: {package['package_id']} (revision {package['package_revision']})")
    print(f"Game: {package['game']['game_id']}")
    print(f"Status: {package['status']}")
    print(f"Signals: {len(package['signals'])}; influences: {len(package['influences'])}")
    if package["status"] == "ready_with_warnings":
        print("WARNING — structurally valid, but review known_gaps and quality before downstream use.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
