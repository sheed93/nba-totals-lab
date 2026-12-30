#!/usr/bin/env python3
"""Build a deterministic, local-only JUPITER shadow envelope from a LUNA GCP.

This is a contract test harness, not a network client and not a production
JUPITER integration. It never changes model inputs or prediction ledgers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
LUNA_06 = ROOT / "LUNA" / "LUNA-0.6"
LUNA_07 = ROOT / "LUNA" / "LUNA-0.7"
LUNA_08 = ROOT / "LUNA" / "LUNA-0.8"

DEFAULT_PACKAGE = LUNA_06 / "example-game-context-package.json"
INPUT_SCHEMA = LUNA_06 / "handoff-schema.json"
OUTPUT_SCHEMA = LUNA_08 / "jupiter-shadow-envelope.schema.json"
POLICY_PATH = LUNA_08 / "jupiter-shadow-policy.json"

sys.path.insert(0, str(LUNA_07))
import validate_handoff as handoff_validator  # noqa: E402


def read_json(path: Path) -> Any:
    return handoff_validator.load_strict_json(path)


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_input(package: dict[str, Any]) -> None:
    schema = read_json(INPUT_SCHEMA)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(
        schema, format_checker=FormatChecker()
    )
    schema_errors = sorted(
        validator.iter_errors(package),
        key=lambda error: (
            list(map(str, error.absolute_path)),
            error.message,
        ),
    )
    if schema_errors:
        details = [
            (".".join(map(str, error.absolute_path)) or "<root>")
            + ": " + error.message
            for error in schema_errors
        ]
        raise ValueError("Input JSON Schema validation failed: " + " | ".join(details))

    semantic_errors = handoff_validator.validate_semantics(package)
    if semantic_errors:
        raise ValueError(
            "Input semantic validation failed: "
            + " | ".join(semantic_errors)
        )


def classify_influences(
    package: dict[str, Any], policy: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    candidates = []
    descriptive = []
    unresolved = []
    excluded = []

    allowed_targets = set(policy["allowed_numeric_targets"])
    minimum_maturity = set(
        policy["minimum_validation_maturity_for_shadow_candidates"]
    )
    maturity_tiers = policy["maturity_tiers"]
    non_numeric = policy["non_numeric_or_excluded_targets"]
    target_units = policy["target_units"]
    unit_constraints = policy["unit_value_constraints"]

    hypotheses = {
        signal["signal_id"]
        for signal in package["signals"]
        if signal["information_class"] == "hypothesis"
    }

    for influence in package["influences"]:
        status = influence["status"]
        target = influence["target_variable"]
        influence_id = influence["influence_id"]

        if status == "not_estimable":
            unresolved.append({
                "influence_id": influence_id,
                "target_variable": target,
                "direction": influence["direction"],
                "unit": influence.get("unit"),
                "uncertainty": influence["uncertainty"],
                "reason": influence["not_estimable_reason"],
                "linked_signal_ids": influence["linked_signal_ids"],
                "overlap_group_id": influence.get("overlap_group_id"),
                "numeric_value": None,
                "consumer_rule": "DO_NOT_IMPUTE_ZERO",
            })
            continue

        if status == "descriptive_only":
            descriptive.append({
                "influence_id": influence_id,
                "target_variable": target,
                "mechanism": influence["mechanism"],
                "direction": influence["direction"],
                "uncertainty": influence["uncertainty"],
                "linked_signal_ids": influence["linked_signal_ids"],
                "overlap_group_id": influence.get("overlap_group_id"),
                "numeric_value": None,
            })
            continue

        # The only remaining valid status is estimable (schema checked).
        if target in non_numeric:
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "NON_NUMERIC_OR_EXCLUDED_TARGET",
                "reason": non_numeric[target],
            })
            continue

        if target not in allowed_targets:
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "TARGET_NOT_ALLOWLISTED",
                "reason": "Target variable is not approved by the versioned shadow policy.",
            })
            continue

        expected_unit = target_units.get(target)
        actual_unit = influence.get("unit")
        if not expected_unit or actual_unit != expected_unit:
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "UNIT_MISMATCH_OR_UNDECLARED",
                "reason": f"Expected unit {expected_unit!r}; received {actual_unit!r}.",
            })
            continue

        scope_id = influence.get("scope_id")
        if not isinstance(scope_id, str) or not scope_id.strip():
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "MISSING_SCOPE",
                "reason": "A numeric influence requires an explicit team/player/lineup scope.",
            })
            continue

        if not isinstance(influence.get("method"), str) or not influence["method"].strip():
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "MISSING_ESTIMATION_METHOD",
                "reason": "A numeric influence requires a named estimation method.",
            })
            continue

        if not isinstance(influence.get("baseline_window"), str) or not influence["baseline_window"].strip():
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "MISSING_BASELINE_WINDOW",
                "reason": "A numeric influence requires an explicit baseline/sample window.",
            })
            continue

        if influence["uncertainty"] == "unquantified":
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "UNCERTAINTY_UNQUANTIFIED",
                "reason": "A numeric feature candidate requires a quantified uncertainty category.",
            })
            continue

        constraint = unit_constraints.get(actual_unit)
        if constraint:
            for bound_name in ("estimate", "lower_bound", "upper_bound"):
                value = influence.get(bound_name)
                if value is not None and not (
                    constraint["minimum"] <= value <= constraint["maximum"]
                ):
                    excluded.append({
                        "influence_id": influence_id,
                        "target_variable": target,
                        "reason_code": "UNIT_VALUE_OUT_OF_RANGE",
                        "reason": (
                            f"{bound_name}={value} violates unit {actual_unit} "
                            f"range [{constraint['minimum']}, {constraint['maximum']}]."
                        ),
                    })
                    break
            else:
                pass
            if excluded and excluded[-1]["influence_id"] == influence_id:
                continue

        if influence.get("evidence_confidence") is None:
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "MISSING_EVIDENCE_CONFIDENCE",
                "reason": "A numeric feature candidate requires an evidence confidence.",
            })
            continue

        if hypotheses.intersection(influence["linked_signal_ids"]):
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "HYPOTHESIS_SIGNAL",
                "reason": "An estimate that rests on a hypothesis cannot become a feature candidate.",
            })
            continue

        maturity = influence["validation_maturity"]
        if maturity not in minimum_maturity:
            excluded.append({
                "influence_id": influence_id,
                "target_variable": target,
                "reason_code": "VALIDATION_MATURITY_TOO_LOW",
                "reason": "Exploratory or unvalidated estimates cannot become shadow feature candidates.",
            })
            continue

        candidates.append({
            "influence_id": influence_id,
            "target_variable": target,
            "scope_id": influence.get("scope_id"),
            "unit": influence.get("unit"),
            "direction": influence["direction"],
            "estimate": influence.get("estimate"),
            "lower_bound": influence.get("lower_bound"),
            "upper_bound": influence.get("upper_bound"),
            "distribution_ref": influence.get("distribution_ref"),
            "uncertainty": influence["uncertainty"],
            "evidence_confidence": influence["evidence_confidence"],
            "validation_maturity": maturity,
            "consumption_tier": maturity_tiers[maturity],
            "method": influence.get("method"),
            "baseline_window": influence.get("baseline_window"),
            "linked_signal_ids": influence["linked_signal_ids"],
            "overlap_group_id": influence.get("overlap_group_id"),
            "numeric_value_is_prediction_adjustment": False,
        })

    return candidates, descriptive, unresolved, excluded


def build_shadow_envelope(
    package: dict[str, Any],
    policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    policy = policy or read_json(POLICY_PATH)
    validate_input(package)

    if package["schema_version"] != policy["schema_version_accepted"]:
        raise ValueError("Unsupported LUNA schema version.")
    if package["mapping_version"] not in policy["mapping_versions_accepted"]:
        raise ValueError("Unsupported translation mapping version.")
    if package["status"] == "not_ready":
        raise ValueError("A not_ready package cannot be handed off.")

    candidates, descriptive, unresolved, excluded = classify_influences(
        package, policy
    )

    overlap_groups: dict[str, list[str]] = {}
    for feature in candidates:
        group_id = feature.get("overlap_group_id")
        if group_id:
            overlap_groups.setdefault(group_id, []).append(
                feature["influence_id"]
            )

    overlap_warnings = [
        {
            "overlap_group_id": group_id,
            "influence_ids": influence_ids,
            "rule": "DO_NOT_SUM_WITHOUT_VALIDATED_CONSUMER_MODEL",
        }
        for group_id, influence_ids in sorted(overlap_groups.items())
        if len(influence_ids) > 1
    ]

    package_hash = canonical_sha256(package)
    envelope = {
        "envelope_version": "0.8.0",
        "envelope_id": (
            f"{package['package_id']}:r{package['package_revision']}:"
            f"{package_hash[:12]}"
        ),
        "payload_sha256": package_hash,
        "transport": {
            "mode": "local_file_dry_run",
            "network_delivery": False,
            "production_authorized": False,
            "model_mutation": False,
            "delivery_state": (
                "shadow_review_required"
                if package["status"] == "ready_with_warnings"
                else "shadow_only"
            ),
        },
        "package_reference": {
            "package_id": package["package_id"],
            "package_revision": package["package_revision"],
            "schema_version": package["schema_version"],
            "mapping_version": package["mapping_version"],
            "information_cutoff_utc": package["information_cutoff_utc"],
            "package_status": package["status"],
        },
        "game": package["game"],
        "quality": package["quality"],
        "coverage": package["coverage"],
        "summary": package["summary"],
        "signals": package["signals"],
        "influence_register": package["influences"],
        "feature_candidates": candidates,
        "descriptive_influences": descriptive,
        "unresolved_influences": unresolved,
        "excluded_influences": excluded,
        "overlap_warnings": overlap_warnings,
        "consumer_instructions": {
            "apply_to_prediction": False,
            "treat_estimates_as_point_adjustments": False,
            "null_means_zero": False,
            "preserve_package_cutoff": True,
            "preserve_source_signal_ids": True,
            "respect_validation_maturity": True,
            "respect_overlap_groups": True,
            "reject_not_ready": True,
            "require_human_approval_before_production": True,
        },
    }

    output_schema = read_json(OUTPUT_SCHEMA)
    Draft202012Validator.check_schema(output_schema)
    output_validator = Draft202012Validator(
        output_schema, format_checker=FormatChecker()
    )
    errors = sorted(
        output_validator.iter_errors(envelope),
        key=lambda error: (
            list(map(str, error.absolute_path)),
            error.message,
        ),
    )
    if errors:
        details = [
            (".".join(map(str, error.absolute_path)) or "<root>")
            + ": " + error.message
            for error in errors
        ]
        raise ValueError(
            "Generated shadow envelope failed its output schema: "
            + " | ".join(details)
        )

    return envelope


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a local-only LUNA-to-JUPITER shadow envelope."
    )
    parser.add_argument(
        "--package", type=Path, default=DEFAULT_PACKAGE
    )
    parser.add_argument(
        "--output", type=Path,
        help="Optional output JSON path. Without it, write to stdout."
    )
    args = parser.parse_args()

    try:
        package = read_json(args.package)
        envelope = build_shadow_envelope(package)
        rendered = json.dumps(
            envelope, indent=2, ensure_ascii=False, allow_nan=False
        ) + "\n"

        if args.output:
            if args.output.resolve() in {
                args.package.resolve(),
                INPUT_SCHEMA.resolve(),
                OUTPUT_SCHEMA.resolve(),
                POLICY_PATH.resolve(),
            }:
                raise ValueError("Output path cannot overwrite an input contract.")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
            print(f"SHADOW ENVELOPE WRITTEN: {args.output}")
        else:
            sys.stdout.write(rendered)

        print(
            "DRY RUN ONLY — no network delivery, no JUPITER call, "
            "no prediction/model mutation.",
            file=sys.stderr,
        )
        return 0

    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"HANDOFF BLOCKED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
