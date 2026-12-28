# JUPITER 1.0 — End-to-end player-game data flow

## Implemented pipeline
`ingest_player_game_batch` orchestrates:
1. Validate batch manifest and non-secret request fingerprint.
2. Verify SHA-256 against the exact captured raw payload bytes.
3. Verify declared record count against parsed row count.
4. Read provider rows using an explicit, reviewed field map.
5. Resolve player and team IDs only through exact provider crosswalks.
6. Parse minutes and statistical columns; preserve null values.
7. Distinguish PLAYED, DNP, INACTIVE, NOT_WITH_TEAM and UNKNOWN when the source explicitly supplies the status.
8. Quarantine invalid rows and unresolved identities.
9. Deduplicate source observations and flag conflicts.
10. Produce a scoped coverage audit.

## Reader contract
Each provider adapter must define source column names for game ID/date, player and team external IDs, source record ID, minutes and statistics. Optional mappings include opponent, season, starter, participation status, source publication time and source update time. The core reader does not guess a provider schema.

Supported canonical stat keys include points, rebounds, offensive/defensive rebounds, assists, steals, blocks, turnovers, personal fouls, 3PM/3PA, FGM/FGA, FTM/FTA and plus-minus. Unmapped fields are not fabricated.

## Important semantics
- Null is unknown, never zero.
- A missing player row is not evidence of DNP.
- DNP/inactive zero-minute rows require explicit source participation status.
- Unresolved provider IDs are quarantined; names and jersey numbers are not identity keys.
- The raw payload is verified as exact bytes before normalization.
- Conflicts are returned for review, never silently overwritten.
- The coverage report describes only ingested facts; full league coverage requires an independent schedule denominator.

## Current limitations
This is the ingestion and parsing framework, not a live provider connector. Provider-specific field maps, credentials, licensed access, captured payloads and verified identity crosswalks are still required. Do not claim populated historical coverage until a real batch passes this pipeline and its coverage audit.

## Version
This work remains inside JUPITER 1.0 candidate scope. It does not change VÉNUS or NEPTUNE.

## Statistical semantics hardening
The normalized fact schema now includes participation status and a broader boxscore stat vocabulary. Plus-minus is signed and may be negative; all count statistics remain non-negative. Missing values remain null. This distinction is tested in the historical store.
