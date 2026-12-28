# JUPITER 1.0 — Persistent Historical Memory

## What is now implemented

- `engine/jupiter_memory.py`: sourced event validation, effective/published/ingested-time filtering, event version conflict detection, deterministic memory fingerprints.
- `engine/jupiter_archive.py`: persistent SQLite archive for immutable raw payload bytes, ingestion manifests, normalized player-game facts, timeline events, team-game period score facts and row-level quarantines.
- Append-only database triggers reject UPDATE and DELETE operations on all archive tables.
- SHA-256 is checked against the exact raw response bytes before a batch is stored. Repeated batch IDs are rejected; payload hashes are deduplicated by content.
- `read_snapshot(as_of_utc=...)` rebuilds the memory from archived records using point-in-time eligibility and returns a reproducible fingerprint.
- `read_scorecards(as_of_utc=...)` filters team score observations by game date, source publication and ingestion timestamps before rebuilding scorecards.
- `coverage_audit(as_of_utc=...)` reports observed player-game coverage, scorecard counts and partial/complete scorecards without claiming league completeness when no verified schedule denominator exists.

## Logical archive layout

| Table | Grain | Purpose |
|---|---|---|
| raw_payloads | one exact payload hash | Immutable response bytes and byte count |
| ingestion_batches | one provider batch ID | Manifest, request fingerprint, provider, resource, fetch time |
| player_game_facts | one normalized source observation version | Player/game facts with source lineage |
| timeline_events | one sourced event version | Roster, transaction, availability, role, coach/system events |
| team_game_scores | one team/game score observation | Final score, regulation quarter scores and overtime periods |
| quarantined_rows | one rejected source row | Original row and rejection reason for later review |

Raw provider payloads are not rewritten into normalized form. The archive keeps the original bytes and normalized facts separately. Corrections arrive as new batches/observations; the old observation remains available for historical replay.

## Point-in-time semantics

A player-game fact is eligible only if its game time, source publication/update time and ingestion time are before the requested cutoff. A timeline event is eligible only if its effective time, publication time and ingestion time are all no later than the cutoff.

The archive does not infer that a player was healthy because no injury report exists, infer a trade from a gap, or resolve conflicting event versions automatically.

## Important deployment boundary

SQLite is the local reference implementation and a persistent foundation for a single archive file. It is not yet a configured cloud database, object-storage service, provider API integration or multi-writer production deployment. Production onboarding must choose storage infrastructure, backup/retention policy, access controls and provider licensing. The raw payload bytes must be stored only where the applicable provider terms permit.

## Verification

Run the standard quantitative test suite. Archive tests cover raw-byte hash integrity, batch idempotency protection, append-only mutation rejection, reproducible snapshots, late-ingested fact exclusion, team scorecard persistence, quarantine retention, timestamp-safe scorecard replay and scoped coverage auditing.
