"""JUPITER historical memory: validate, version and audit sourced observations.

No provider fetch or synthetic identity is performed here. Provider adapters must
supply captured source records and verified internal IDs.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib, json
from typing import Any, Iterable, Mapping

SCHEMA_VERSION = "jupiter-player-game-fact-1.0"
REQUIRED = ("player_id", "game_id", "game_date_utc", "team_id", "minutes_seconds",
            "source_provider", "source_record_id", "ingested_at_utc", "raw_payload_hash")

def _timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value: return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError: return None

def canonical_hash(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

def validate_player_game_fact(record: Mapping[str, Any]) -> dict[str, Any]:
    missing = [key for key in REQUIRED if record.get(key) in (None, "")]
    if missing: raise ValueError("missing_required_fields:" + ",".join(missing))
    for key in ("game_date_utc", "ingested_at_utc"):
        if _timestamp(record.get(key)) is None: raise ValueError("invalid_timestamp:" + key)
    minutes = record.get("minutes_seconds")
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 0 <= minutes <= 3900:
        raise ValueError("invalid_minutes_seconds")
    stats = record.get("stats") or {}
    if not isinstance(stats, Mapping): raise ValueError("stats_must_be_object")
    normalized_stats = {}
    for key, value in stats.items():
        if value is None: normalized_stats[str(key)] = None
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or (value < 0 and str(key) != "plus_minus"):
            raise ValueError("invalid_stat:" + str(key))
        else: normalized_stats[str(key)] = float(value)
    out = dict(record); out["stats"] = normalized_stats
    out["schema_version"] = str(record.get("schema_version") or SCHEMA_VERSION)
    out["raw_payload_hash"] = str(record["raw_payload_hash"]).lower()
    return out

def point_in_time_facts(records: Iterable[Mapping[str, Any]], *, as_of_utc: str) -> list[dict[str, Any]]:
    cutoff = _timestamp(as_of_utc)
    if cutoff is None: raise ValueError("as_of_utc must be ISO timestamp")
    selected = []
    for raw in records:
        fact = validate_player_game_fact(raw)
        game_time = _timestamp(fact["game_date_utc"])
        published = _timestamp(fact.get("source_published_at") or fact.get("source_updated_at") or fact["ingested_at_utc"])
        ingested = _timestamp(fact["ingested_at_utc"])
        if game_time and published and ingested and game_time < cutoff and published <= cutoff and ingested <= cutoff:
            selected.append(fact)
    return selected

def deduplicate_facts(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    unique, rejected = {}, []
    for index, raw in enumerate(records):
        try: fact = validate_player_game_fact(raw)
        except (ValueError, TypeError) as exc:
            rejected.append({"index": index, "reason": str(exc)}); continue
        key = (fact["source_provider"], fact["source_record_id"], fact["raw_payload_hash"])
        unique.setdefault(key, fact)
    by_player_game = defaultdict(list)
    for fact in unique.values(): by_player_game[(fact["player_id"], fact["game_id"])].append(fact)
    conflicts = []
    for key, observations in by_player_game.items():
        hashes = {r["raw_payload_hash"] for r in observations}
        if len(hashes) > 1:
            conflicts.append({"player_id": key[0], "game_id": key[1], "observation_count": len(observations),
                              "hashes": sorted(hashes), "resolution": "REQUIRES_SOURCE_VERSION_RECONCILIATION"})
    return {"facts": list(unique.values()), "unique_count": len(unique), "conflicts": conflicts,
            "rejected": rejected, "status": "CONFLICTS_PRESENT" if conflicts else "CLEAN_WITHIN_SUPPLIED_BATCH"}

def coverage_report(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    valid, rejected = [], 0
    for row in records:
        try: valid.append(validate_player_game_fact(row))
        except (ValueError, TypeError): rejected += 1
    by_season, providers = defaultdict(list), Counter()
    for row in valid:
        by_season[str(row.get("season_id") or "UNKNOWN")].append(row)
        providers[str(row["source_provider"])] += 1
    season_report = {}
    for season, rows in sorted(by_season.items()):
        stat_counts = Counter()
        for row in rows:
            for stat, value in (row.get("stats") or {}).items():
                if value is not None: stat_counts[stat] += 1
        season_report[season] = {"player_game_rows": len(rows),
            "unique_players": len({r["player_id"] for r in rows}),
            "unique_games": len({r["game_id"] for r in rows}),
            "unique_teams": len({r["team_id"] for r in rows}),
            "stat_observation_counts": dict(stat_counts),
            "coverage_scope": "ONLY_ROWS_SUPPLIED_TO_AUDIT"}
    return {"total_valid_rows": len(valid), "rejected_rows": rejected, "providers": dict(providers),
            "seasons": season_report, "league_completeness": "NOT_ESTABLISHED",
            "status": "EMPTY" if not valid else "PARTIAL_COVERAGE_AUDIT"}

def build_player_timeline(player_id: str, *, roster_events: Iterable[Mapping[str, Any]] = (),
                          role_events: Iterable[Mapping[str, Any]] = (),
                          availability_events: Iterable[Mapping[str, Any]] = (),
                          context_events: Iterable[Mapping[str, Any]] = (),
                          as_of_utc: str) -> dict[str, Any]:
    cutoff = _timestamp(as_of_utc)
    if cutoff is None: raise ValueError("invalid_as_of_utc")
    groups = {"roster": roster_events, "role": role_events,
              "availability": availability_events, "context": context_events}
    timeline = {}
    for kind, events in groups.items():
        selected = []
        for event in events:
            if event.get("player_id") not in (None, player_id): continue
            effective = _timestamp(event.get("effective_at") or event.get("valid_from"))
            published = _timestamp(event.get("published_at") or event.get("observed_at") or event.get("ingested_at"))
            if effective and published and effective <= cutoff and published <= cutoff: selected.append(dict(event))
        selected.sort(key=lambda e: _timestamp(e.get("effective_at") or e.get("valid_from")))
        timeline[kind] = selected
    return {"player_id": player_id, "as_of_utc": cutoff.isoformat(),
            "timelines": timeline, "status": "TIMELINE_AS_OF_BUILT"}
