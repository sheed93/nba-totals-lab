# JUPITER source ingestion and reconciliation

## Contract boundaries
1. **Raw archive:** immutable provider response bytes plus SHA-256. Never rewrite a captured payload.
2. **Batch manifest:** one record per request/page/capture. The request fingerprint excludes secrets; never store API keys.
3. **Provider adapter:** provider-specific parsing only. It emits canonical facts with provider IDs and provenance; it does not decide identity.
4. **Identity reconciliation:** provider IDs map to internal UUIDs only through reviewed crosswalks. Names are search hints, never join keys.
5. **Cross-provider comparison:** compare observations for the same canonical entity and fact. Conflicts remain visible; this layer does not pick a winner.
6. **Model features:** consume only validated, point-in-time facts after reconciliation.

## Batch states
- FETCHED: payload captured and hashed; record_count may be zero only if the source returned an empty result.
- EMPTY: successful request explicitly returned zero records.
- FAILED: request failed; record_count must be zero.
- QUARANTINED: payload captured but rejected for schema, identity, provenance, or quality review.

A missing manifest entry is **unknown**, not an empty result. A failed request is not a zero-stat observation.

## Required provenance
Store provider, resource/endpoint, non-secret request fingerprint, fetch timestamp, optional source publication/update timestamps, payload hash, pagination cursor, record count, schema version, adapter version, and license reference. Retain the exact raw payload separately from normalized rows.

## Reconciliation rules
- Never join on player display name, jersey number, team abbreviation, or date alone.
- Same canonical entity + same fact key + same value hash is agreement, not proof that the source is complete.
- Different value hashes are conflicts. Preserve all observations and defer resolution to a documented, field-specific policy.
- Corrections create a new observation/version; do not overwrite historical raw records.
- Distinguish source event time, publication time, retrieval time, and internal ingestion time.

## Coverage denominator
A future coverage audit must accept an independently sourced schedule denominator by season, phase, and game ID. Report expected games, fetched games, missing games, duplicate games, and unverified schedule rows separately. Player-row completeness must be audited against boxscore participation/DNP semantics, not inferred from team-game totals.

## Provider notes (28 December 2026)
Sportradar documents historical NBA statistics back to 2013 and a schedule → game-summary workflow, while warning that historical datasets can be enhanced and some past stats may be unavailable. Its history tier and licensed access must be verified before a pilot. SportsDataIO documents player-game-stat endpoints and a separate Vault access model for prior seasons; NBA historical access is sales-enabled. These are provider claims, not proof of our actual entitlement or dataset completeness.

## Current state
No credentials, contract, raw provider payload, or historical player-game archive has been supplied to JUPITER. The ingestion manifest therefore remains empty. No fabricated rows or inferred provider IDs are permitted.
