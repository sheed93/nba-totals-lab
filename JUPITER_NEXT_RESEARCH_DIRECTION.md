# JUPITER — Next research direction (pre-version planning)

**Document status:** exploratory planning only  
**Release status:** no JUPITER 1.4 branch, implementation, activation, or release is created by this document.

## Purpose

After JUPITER 1.3 is fully stabilized, the next meaningful work should improve the evidence quality and predictive validity of the existing model before adding more model complexity. The next release name remains undecided until the stabilization review is complete.

## What the current evidence says

The repository's current runtime record says the historical archive population is ephemeral-pilot-only; no persistent normalized archive is established. Internal player and team identity registries are empty. One player-steals source disagreement remains unresolved. The latest committed walk-forward summary covers one 2026-27 season calendar: 544 rows in the source file, 476 eligible regular-season games, and a common evaluation cohort of 242 games. It reports MAE about 14.07 points, RMSE about 17.69, and mean bias about +1.74 points for the best tested variant. This is a research diagnostic, not a calibrated probability, profitability, ROI, or CLV claim.

The same summary states that there is no historical market-line/price archive, no sufficient settled prediction ledger for calibration, and no complete multi-season backfill. These are foundational limitations; they should be addressed before adding more advanced algorithms.

## Proposed priority order

### A. Establish trustworthy persistent data first

- Locate and verify the local canonical SQLite archive specified by the 1.3 storage design (`data/archive/jupiter.sqlite3`); do not infer that it exists.
- Create and retain verified encrypted backups with a tested remote restore.
- Build a reproducible archive population process with raw payload hashes, ingestion receipts, source/provider versions, exact fetch timestamps, and append-only storage.
- Backfill by season and resource only after provider terms, pagination completeness, schedule denominators, and source hashes are independently checked.
- Populate reviewed internal player/team/game identity registries; ambiguous cross-provider mappings remain quarantined.
- Preserve unresolved conflicts rather than silently selecting a provider winner.

**Exit evidence:** archive audit, provider/season coverage matrix, schedule denominator reconciliation, identity review receipts, and a successful restore test.

### B. Make all historical features point-in-time safe

- Store when a fact happened, when the provider published/updated it, and when JUPITER actually ingested it.
- For each forecast timestamp, include only information demonstrably available at that timestamp.
- Keep same-day game isolation and add tests for late injury reports, revised box scores, rescheduled games, postponed games, and retroactive corrections.
- Separate descriptive facts, model features, market observations, and post-game outcomes.

**Exit evidence:** explicit as-of feature snapshots and automated future-data-leakage tests.

### C. Build a proper totals-model evaluation harness

- Define a single forecast target and timestamp policy for game totals.
- Compare simple baselines (league/team pace and efficiency, rolling windows, home/away, rest) with the current candidate using identical chronological folds.
- Evaluate MAE/RMSE and bias for point forecasts; evaluate probabilistic forecasts with proper scoring rules (for example CRPS or log score where the distribution supports it).
- Evaluate calibration by probability bins only after enough settled, timestamped predictions exist.
- Track performance by season, team, market-line range, rest situation, and data-coverage level without overfitting small slices.
- Use a frozen holdout and walk-forward replay; candidate changes cannot train on or select against the final holdout.

**Exit evidence:** reproducible benchmark report, uncertainty intervals, sample counts, baseline comparison, and no-leakage audit.

### D. Add market intelligence only after reliable timestamps exist

- Persist opening, intermediate, and closing total lines and prices with provider, market, event ID, observation timestamp, and retrieval timestamp.
- Keep market data distinct from game outcomes and from the model's own forecasts.
- Measure line movement, closing-line value, and market-relative error only on matched, timestamped observations.
- Do not infer a price, line, or market movement when it was not captured.

**Exit evidence:** point-in-time market archive with reconciliation and coverage report.

### E. Treat uncertainty and operational readiness as first-class outputs

- Report forecast mean/median, predictive interval, data coverage, source conflicts, and uncertainty drivers.
- Add abstention/no-release conditions for sparse, stale, contradictory, or out-of-distribution inputs.
- Keep candidate models in shadow mode; require independent out-of-sample validation and human approval before promotion.
- Preserve model version, feature snapshot hash, input cutoff, source receipts, and output for every forecast.

**Exit evidence:** immutable forecast ledger and documented promotion gate.

## Explicit non-goals for the next planning cycle

- No arbitrary complexity increase or black-box model just because it is newer.
- No use of LUNA signals inside the JUPITER calculation engine. LUNA remains an independent contextual satellite and any future interface must be separately specified and approved.
- No betting ROI, edge, or profitability claim without timestamped market prices and settled prediction records.
- No automated production promotion, merge, or deployment.
- No claim of full historical completeness without a verified schedule denominator and source coverage.

## Suggested sequence after JUPITER 1.3 closure

1. Data persistence and coverage audit.
2. Identity registry and unresolved-source-conflict review.
3. Point-in-time feature snapshot contract.
4. Multi-season backfill pilot and reproducible receipts.
5. Walk-forward benchmark and uncertainty reporting.
6. Timestamped market archive.
7. Shadow forecasts and calibration evidence.
8. Only then decide whether the resulting scope merits a new release version and name.

## Decision rule

The next version should be approved only when its scope is tied to measurable deficiencies in the stabilized 1.3 system, each proposed change has a testable hypothesis, and the acceptance criteria are fixed before evaluation. Until then this is a research roadmap, not a release commitment.
