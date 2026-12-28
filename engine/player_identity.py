"""JUPITER identity registry: immutable internal player IDs and explicit provider crosswalks.

Names are descriptive aliases, never primary keys. No fuzzy matching is performed.
The registry is JSON-serializable and intentionally independent of data vendors.
"""
from __future__ import annotations

from datetime import date
import re
import uuid
from typing import Any, Mapping

SCHEMA_VERSION = 1
PROVIDERS = {"sportradar", "nba_stats", "espn", "basketball_reference", "manual"}
PLAYER_ID_NAMESPACE = uuid.UUID("1d9b4b88-6c4d-4a3d-8e5d-5d5a8a17c0a1")


class IdentityError(ValueError):
    """Raised when an identity operation is ambiguous or violates registry rules."""


def empty_registry() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "players": []}


def _clean(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _valid_date(value: Any, field: str) -> str | None:
    if value in (None, ""):
        return None
    raw = _clean(value)
    try:
        date.fromisoformat(raw)
    except ValueError as exc:
        raise IdentityError(f"{field} must be an ISO date (YYYY-MM-DD)") from exc
    return raw


def validate_registry(registry: Mapping[str, Any]) -> None:
    if registry.get("schema_version") != SCHEMA_VERSION:
        raise IdentityError("unsupported_registry_schema_version")
    players = registry.get("players")
    if not isinstance(players, list):
        raise IdentityError("players must be a list")
    seen_internal: set[str] = set()
    seen_external: set[tuple[str, str]] = set()
    for player in players:
        pid = _clean(player.get("player_id"))
        try:
            uuid.UUID(pid)
        except (ValueError, AttributeError) as exc:
            raise IdentityError(f"invalid_internal_player_id: {pid}") from exc
        if pid in seen_internal:
            raise IdentityError(f"duplicate_internal_player_id: {pid}")
        seen_internal.add(pid)
        if player.get("status", "active") not in {"active", "inactive", "merged"}:
            raise IdentityError("invalid_player_status")
        if player.get("status") == "merged" and not player.get("merged_into"):
            raise IdentityError("merged_player_requires_merged_into")
        for mapping in player.get("provider_ids", []):
            provider = _clean(mapping.get("provider")).lower()
            external = _clean(mapping.get("external_id"))
            if not provider or not external:
                raise IdentityError("provider_and_external_id_required")
            key = (provider, external)
            if key in seen_external:
                raise IdentityError(f"provider_id_collision: {provider}:{external}")
            seen_external.add(key)
            _valid_date(mapping.get("valid_from"), "valid_from")
            _valid_date(mapping.get("valid_to"), "valid_to")
        for alias in player.get("name_aliases", []):
            if not _clean(alias.get("name")):
                raise IdentityError("name_alias_cannot_be_empty")
            _valid_date(alias.get("valid_from"), "valid_from")
            _valid_date(alias.get("valid_to"), "valid_to")


def register_player(
    registry: dict[str, Any],
    *,
    display_name: str,
    provider: str | None = None,
    external_id: str | None = None,
    player_id: str | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> str:
    """Create an identity once. UUID4 is generated once and persisted by caller."""
    validate_registry(registry)
    name = _clean(display_name)
    if not name:
        raise IdentityError("display_name_required")
    pid = str(uuid.UUID(player_id)) if player_id else str(uuid.uuid4())
    if any(p["player_id"] == pid for p in registry["players"]):
        raise IdentityError("internal_player_id_already_exists")
    record = {
        "player_id": pid,
        "display_name": name,
        "status": "active",
        "provider_ids": [],
        "name_aliases": [{"name": name, "valid_from": None, "valid_to": None}],
        "metadata": dict(metadata or {}),
        "merged_into": None,
    }
    registry["players"].append(record)
    if provider is not None or external_id is not None:
        if provider is None or external_id is None:
            registry["players"].pop()
            raise IdentityError("provider_and_external_id_must_be_supplied_together")
        add_provider_id(registry, pid, provider=provider, external_id=external_id, source="registration")
    validate_registry(registry)
    return pid


def add_provider_id(
    registry: dict[str, Any],
    player_id: str,
    *,
    provider: str,
    external_id: str,
    valid_from: str | None = None,
    valid_to: str | None = None,
    source: str = "manual",
) -> None:
    validate_registry(registry)
    provider, external_id = _clean(provider).lower(), _clean(external_id)
    if not provider or not external_id:
        raise IdentityError("provider_and_external_id_required")
    _valid_date(valid_from, "valid_from")
    _valid_date(valid_to, "valid_to")
    target = next((p for p in registry["players"] if p["player_id"] == player_id), None)
    if target is None or target.get("status") == "merged":
        raise IdentityError("unknown_or_merged_player")
    for player in registry["players"]:
        for item in player.get("provider_ids", []):
            if item["provider"] == provider and item["external_id"] == external_id:
                if player["player_id"] == player_id:
                    raise IdentityError("provider_id_already_linked")
                raise IdentityError("provider_id_already_belongs_to_another_player")
    target.setdefault("provider_ids", []).append({
        "provider": provider, "external_id": external_id,
        "valid_from": valid_from, "valid_to": valid_to, "source": _clean(source) or "manual",
    })
    validate_registry(registry)


def resolve_player_id(registry: Mapping[str, Any], *, provider: str, external_id: str) -> str | None:
    """Resolve only exact provider crosswalks; never infer identity from a name."""
    validate_registry(registry)
    provider, external_id = _clean(provider).lower(), _clean(external_id)
    matches = [
        p["player_id"] for p in registry["players"]
        if p.get("status") != "merged"
        for item in p.get("provider_ids", [])
        if item["provider"] == provider and item["external_id"] == external_id
    ]
    if len(matches) > 1:
        raise IdentityError("ambiguous_provider_crosswalk")
    return matches[0] if matches else None


def add_name_alias(
    registry: dict[str, Any], player_id: str, *, name: str,
    valid_from: str | None = None, valid_to: str | None = None,
) -> None:
    validate_registry(registry)
    clean_name = _clean(name)
    if not clean_name:
        raise IdentityError("name_alias_cannot_be_empty")
    _valid_date(valid_from, "valid_from")
    _valid_date(valid_to, "valid_to")
    player = next((p for p in registry["players"] if p["player_id"] == player_id), None)
    if player is None:
        raise IdentityError("unknown_player")
    alias = {"name": clean_name, "valid_from": valid_from, "valid_to": valid_to}
    if alias not in player.setdefault("name_aliases", []):
        player["name_aliases"].append(alias)


def merge_duplicate(
    registry: dict[str, Any], *, source_player_id: str, target_player_id: str,
) -> None:
    """Explicitly merge a confirmed duplicate; preserve source record as an audit tombstone."""
    validate_registry(registry)
    if source_player_id == target_player_id:
        raise IdentityError("cannot_merge_player_into_itself")
    source = next((p for p in registry["players"] if p["player_id"] == source_player_id), None)
    target = next((p for p in registry["players"] if p["player_id"] == target_player_id), None)
    if source is None or target is None or source.get("status") == "merged" or target.get("status") == "merged":
        raise IdentityError("merge_requires_two_existing_unmerged_players")
    for mapping in source.get("provider_ids", []):
        # A mapping already owned by the source is allowed to move to the target;
        # a mapping owned by any third player remains a hard conflict.
        for player in registry["players"]:
            if player["player_id"] in {source_player_id, target_player_id}:
                continue
            if any(item["provider"] == mapping["provider"] and
                   item["external_id"] == mapping["external_id"]
                   for item in player.get("provider_ids", [])):
                raise IdentityError("provider_id_conflict_during_merge")
        existing = any(
            item["provider"] == mapping["provider"] and item["external_id"] == mapping["external_id"]
            for item in target.get("provider_ids", [])
        )
        if not existing:
            target.setdefault("provider_ids", []).append({
                **mapping,
                "source": "duplicate_merge:" + mapping.get("source", "unknown"),
            })
    for alias in source.get("name_aliases", []):
        if alias not in target.setdefault("name_aliases", []):
            target["name_aliases"].append(dict(alias))
    source["status"] = "merged"
    source["merged_into"] = target_player_id
    source["provider_ids"] = []
    validate_registry(registry)
