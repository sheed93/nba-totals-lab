"""JUPITER team identity registry.

A team_id identifies one franchise identity across time. Names, markets and
abbreviations are dated labels, never keys. Provider IDs are namespaced.
"""
from __future__ import annotations

from datetime import date
import uuid
from typing import Any, Mapping

SCHEMA_VERSION = 1


class TeamIdentityError(ValueError):
    """Raised for ambiguous or invalid team identity operations."""


def empty_registry() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "teams": []}


def _clean(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _date(value: Any, field: str) -> str | None:
    if value in (None, ""):
        return None
    raw = _clean(value)
    try:
        date.fromisoformat(raw)
    except ValueError as exc:
        raise TeamIdentityError(f"{field}_must_be_iso_date") from exc
    return raw


def _team(registry: Mapping[str, Any], team_id: str) -> dict[str, Any] | None:
    return next((t for t in registry["teams"] if t["team_id"] == team_id), None)


def validate_registry(registry: Mapping[str, Any]) -> None:
    if registry.get("schema_version") != SCHEMA_VERSION:
        raise TeamIdentityError("unsupported_registry_schema_version")
    teams = registry.get("teams")
    if not isinstance(teams, list):
        raise TeamIdentityError("teams_must_be_a_list")
    internal: set[str] = set()
    external: set[tuple[str, str]] = set()
    for team in teams:
        tid = _clean(team.get("team_id"))
        try:
            uuid.UUID(tid)
        except (ValueError, AttributeError) as exc:
            raise TeamIdentityError("invalid_internal_team_id") from exc
        if tid in internal:
            raise TeamIdentityError("duplicate_internal_team_id")
        internal.add(tid)
        if team.get("status", "active") not in {"active", "inactive"}:
            raise TeamIdentityError("invalid_team_status")
        if not _clean(team.get("franchise_name")):
            raise TeamIdentityError("franchise_name_required")
        for mapping in team.get("provider_ids", []):
            provider, external_id = _clean(mapping.get("provider")).lower(), _clean(mapping.get("external_id"))
            if not provider or not external_id:
                raise TeamIdentityError("provider_and_external_id_required")
            key = (provider, external_id)
            if key in external:
                raise TeamIdentityError(f"provider_id_collision:{provider}:{external_id}")
            external.add(key)
            start = _date(mapping.get("valid_from"), "valid_from")
            end = _date(mapping.get("valid_to"), "valid_to")
            if start and end and start > end:
                raise TeamIdentityError("provider_validity_range_reversed")
        for alias in team.get("aliases", []):
            if not _clean(alias.get("name")):
                raise TeamIdentityError("alias_name_required")
            start = _date(alias.get("valid_from"), "valid_from")
            end = _date(alias.get("valid_to"), "valid_to")
            if start and end and start > end:
                raise TeamIdentityError("alias_validity_range_reversed")


def resolve_team_id_as_of(
    registry: Mapping[str, Any], *, provider: str, external_id: str,
    effective_date: str,
) -> str | None:
    """Resolve a provider ID only when its crosswalk is valid on the event date."""
    validate_registry(registry)
    provider, external_id = _clean(provider).lower(), _clean(external_id)
    try:
        when = date.fromisoformat(_clean(effective_date))
    except ValueError as exc:
        raise TeamIdentityError("effective_date_must_be_iso_date") from exc
    matches = []
    for team in registry["teams"]:
        for mapping in team.get("provider_ids", []):
            if _clean(mapping.get("provider")).lower() != provider or _clean(mapping.get("external_id")) != external_id:
                continue
            start = date.fromisoformat(mapping["valid_from"]) if mapping.get("valid_from") else None
            end = date.fromisoformat(mapping["valid_to"]) if mapping.get("valid_to") else None
            if (start is None or start <= when) and (end is None or when <= end):
                matches.append(team["team_id"])
    if len(matches) > 1:
        raise TeamIdentityError("ambiguous_provider_crosswalk_as_of")
    return matches[0] if matches else None


def register_team(
    registry: dict[str, Any], *, franchise_name: str,
    provider: str | None = None, external_id: str | None = None,
    team_id: str | None = None, status: str = "active",
) -> str:
    validate_registry(registry)
    name = _clean(franchise_name)
    if not name:
        raise TeamIdentityError("franchise_name_required")
    if (provider is None) != (external_id is None):
        raise TeamIdentityError("provider_and_external_id_must_be_supplied_together")
    tid = str(uuid.UUID(team_id)) if team_id else str(uuid.uuid4())
    if _team(registry, tid):
        raise TeamIdentityError("internal_team_id_already_exists")
    if status not in {"active", "inactive"}:
        raise TeamIdentityError("invalid_team_status")
    record = {
        "team_id": tid, "franchise_name": name, "status": status,
        "provider_ids": [], "aliases": [
            {"name": name, "kind": "franchise_name", "valid_from": None, "valid_to": None}
        ],
    }
    registry["teams"].append(record)
    if provider is not None:
        add_provider_id(registry, tid, provider=provider, external_id=external_id)
    validate_registry(registry)
    return tid


def add_provider_id(
    registry: dict[str, Any], team_id: str, *, provider: str, external_id: str,
    valid_from: str | None = None, valid_to: str | None = None, source: str = "manual",
) -> None:
    validate_registry(registry)
    provider, external_id = _clean(provider).lower(), _clean(external_id)
    if not provider or not external_id:
        raise TeamIdentityError("provider_and_external_id_required")
    start, end = _date(valid_from, "valid_from"), _date(valid_to, "valid_to")
    if start and end and start > end:
        raise TeamIdentityError("provider_validity_range_reversed")
    target = _team(registry, team_id)
    if target is None:
        raise TeamIdentityError("unknown_team")
    for team in registry["teams"]:
        if any(x["provider"] == provider and x["external_id"] == external_id
               for x in team.get("provider_ids", [])):
            raise TeamIdentityError("provider_id_already_linked" if team_id == team["team_id"]
                                    else "provider_id_already_belongs_to_another_team")
    target["provider_ids"].append({
        "provider": provider, "external_id": external_id,
        "valid_from": start, "valid_to": end, "source": _clean(source) or "manual",
    })
    validate_registry(registry)


def add_team_alias(
    registry: dict[str, Any], team_id: str, *, name: str, kind: str = "display_name",
    valid_from: str | None = None, valid_to: str | None = None,
) -> None:
    validate_registry(registry)
    target = _team(registry, team_id)
    if target is None:
        raise TeamIdentityError("unknown_team")
    clean_name, clean_kind = _clean(name), _clean(kind)
    if not clean_name or not clean_kind:
        raise TeamIdentityError("alias_name_and_kind_required")
    start, end = _date(valid_from, "valid_from"), _date(valid_to, "valid_to")
    if start and end and start > end:
        raise TeamIdentityError("alias_validity_range_reversed")
    alias = {"name": clean_name, "kind": clean_kind, "valid_from": start, "valid_to": end}
    if alias not in target["aliases"]:
        target["aliases"].append(alias)


def resolve_team_id(registry: Mapping[str, Any], *, provider: str, external_id: str) -> str | None:
    validate_registry(registry)
    provider, external_id = _clean(provider).lower(), _clean(external_id)
    matches = [
        team["team_id"] for team in registry["teams"]
        if any(x["provider"] == provider and x["external_id"] == external_id
               for x in team.get("provider_ids", []))
    ]
    if len(matches) > 1:
        raise TeamIdentityError("ambiguous_provider_crosswalk")
    return matches[0] if matches else None
