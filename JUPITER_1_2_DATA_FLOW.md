# JUPITER 1.2 — Data Flow & Historical Activation

## Mission
Move JUPITER from a historical storage foundation to a controlled, resumable and measurable historical-data operation. JUPITER 1.2 owns ingestion planning, provider activation gates, source coverage and readiness reporting. It does not claim a complete NBA archive until an independently verified schedule denominator and required historical feeds have been loaded.

## Data flow
1. Provider contract: legal/contractual use, documented API, verified sample payload, pagination, timestamps, corrections and retention rights.
2. Adapter: explicit versioned field paths, canonical identities and status mapping. Unresolved records go to quarantine.
3. Capture: exact raw response bytes, SHA-256, request fingerprint, cursor, fetch timestamp and immutable batch manifest.
4. Normalize: player-game, team-game, period, schedule and timeline facts. Raw values remain separate from normalized and derived records.
5. Reconcile: compare independent providers by canonical entity and fact; preserve conflicts and provenance; never choose a provider automatically.
6. Audit: observed coverage by provider/resource/season, schedule denominator, missing games, quarantined rows, source conflicts and archive integrity.
7. Compute: descriptive statistics first; chronological replay/backtest next; predictions only after leakage and calibration gates pass.

## Historical scope
Initial backfill resources: NBA schedule and revisions; team-game final scores and margin; quarter scores and overtime periods; player boxscores (minutes, points, assists, rebounds, 3PM/3PA, steals, blocks); player availability and roster/transaction history where licensed and timestamped.

The planner emits deterministic tasks per provider, competition, season and resource. It records a stable task ID, request fingerprint, pagination cursor, counts and status. The planner makes ZERO network calls. A licensed provider connector must execute tasks and return auditable receipts. Failed tasks can be retried without silently replacing prior batches.

## Source activation gate
A provider is not active merely because it appears in the candidate registry. Activation requires connected access and a license reference; documented endpoints and permitted historical/derived use; versioned adapter mapping; verified sample payload hash and field semantics; tested pagination, timezone, correction and identity-crosswalk behavior.

Sportradar remains the proposed first commercial pilot; SportsDataIO is the comparison candidate; ESPN and NBA Stats remain reference candidates pending access, reliability and permitted-use review. Polymarket remains a separate market-data stream and is never a source of basketball outcome facts.

## Readiness states
- NO_HISTORICAL_DATA_LOADED: archive has no raw payloads or ingestion batches.
- DATA_INGESTED_BUT_NOT_MODEL_READY: some data exists, but required resources, schedule denominator, integrity or conflict gates remain open.
- HISTORICAL_DATA_READY_FOR_BACKTEST: observed resource coverage and a verified denominator are present, archive integrity is good and conflicts are resolved.
- Forecast release remains separately gated by point-in-time leakage checks, rolling-origin backtests, calibration and stability.

## Integrity and non-goals
- Do not synthesize missing games, quarters, players or stats; do not turn missing/null into zero.
- Keep provider-native IDs and raw payloads. Corrections are appended as new observations.
- Never use future information in historical replay.
- No automatic source winner or provider reliability weight from row volume.
- Do not import NEPTUNE/VÉNUS databases, code or state. JUPITER adopts only independently implemented methodological concepts.
- No paid API is called and no credentials are stored by this milestone.

## Current operational truth
The 1.1 branch contains the append-only archive, schedule ledger, provider-neutral adapters and scorecard/player-stat structures. Candidate source profiles remain unconfigured. JUPITER 1.2 adds the deterministic backfill planner, activation audit and readiness gates; it does not itself fetch vendor data. Historical population starts when a licensed provider and verified adapter configuration are supplied.
