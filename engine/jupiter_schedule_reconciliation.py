"""Cross-provider schedule reconciliation using strict canonical fixture keys.
No fuzzy team-name joins or time-window guessing. Ambiguous and unmatched rows
remain explicit review items.
"""
from __future__ import annotations
from datetime import datetime
from typing import Any, Iterable, Mapping

def _utc(value: Any):
    if not isinstance(value, str) or not value: return None
    try: dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError: return None
    if dt.tzinfo is None: return None
    return dt.astimezone(__import__("datetime").timezone.utc)

def _key(row: Mapping[str, Any]):
    required = ("season_id", "competition", "home_team_id", "away_team_id", "game_date_utc")
    if any(row.get(k) in (None, "") for k in required): return None
    dt = _utc(row["game_date_utc"])
    if dt is None: return None
    return (str(row["season_id"]), str(row["competition"]).upper(),
        str(row["home_team_id"]), str(row["away_team_id"]), dt.isoformat())

def reconcile_schedules(observations: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Group exact same fixture identity; preserve provider game IDs and conflicts."""
    groups, invalid = {}, []
    for index, raw in enumerate(observations):
        key = _key(raw)
        if key is None:
            invalid.append({"index": index, "reason": "MISSING_OR_INVALID_CANONICAL_FIXTURE_FIELDS",
                "provider": raw.get("source_provider"), "source_game_id": raw.get("game_id")})
            continue
        groups.setdefault(key, []).append(dict(raw))
    reconciled, conflicts, single_source = [], [], []
    for key, rows in sorted(groups.items()):
        providers = sorted({str(r.get("source_provider") or "UNKNOWN") for r in rows})
        statuses = sorted({str(r.get("status") or "UNKNOWN") for r in rows})
        provider_ids = {p: sorted({str(r.get("game_id")) for r in rows
            if str(r.get("source_provider") or "UNKNOWN") == p}) for p in providers}
        # A provider returning multiple IDs for one exact fixture is itself a conflict.
        id_collision = any(len(ids) > 1 for ids in provider_ids.values())
        status_conflict = len(statuses) > 1
        item = {"fixture_key": {"season_id": key[0], "competition": key[1],
            "home_team_id": key[2], "away_team_id": key[3], "game_date_utc": key[4]},
            "provider_game_ids": provider_ids, "providers": providers,
            "source_observation_count": len(rows), "statuses": statuses,
            "status": "CONFLICT" if status_conflict or id_collision else (
                "CROSS_SOURCE_MATCH" if len(providers) > 1 else "SINGLE_SOURCE"),
            "conflict_reasons": (["STATUS_DISAGREEMENT"] if status_conflict else []) +
                (["MULTIPLE_GAME_IDS_FOR_PROVIDER_FIXTURE"] if id_collision else []),
            "observations": rows, "canonical_game_id": None,
            "resolution": "AWAIT_CANONICAL_GAME_REGISTRY"}
        reconciled.append(item)
        if item["status"] == "CONFLICT": conflicts.append(item)
        elif item["status"] == "SINGLE_SOURCE": single_source.append(item)
    return {"fixture_count": len(reconciled), "cross_source_match_count": sum(x["status"] == "CROSS_SOURCE_MATCH" for x in reconciled),
        "single_source_count": len(single_source), "conflict_count": len(conflicts),
        "invalid_observation_count": len(invalid), "fixtures": reconciled,
        "invalid_observations": invalid, "policy": "EXACT_FIXTURE_MATCH_ONLY_NO_FUZZY_JOIN_NO_AUTO_WINNER"}
