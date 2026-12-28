# JUPITER 1.1 — Multi-source evidence and predictive architecture

## Operating philosophy

JUPITER's objective is a point-in-time estimate of a future NBA game, using the full evidence available at the exact prediction cutoff. It must reconstruct the past, describe the present regime and estimate the future distribution. Every prediction is reproducible from an immutable memory snapshot.

## Multi-source policy

No single provider is treated as ground truth for every field. Sources are compared by field, competition, season and time coverage. Independent corroboration is preferred; disagreement is retained as evidence and sent to quality review. No provider wins automatically and source volume alone never establishes reliability.

### Candidate source roles

| Source | Intended role | Status |
|---|---|---|
| Sportradar NBA | First paid-source pilot candidate for schedules, boxscores, quarters and historical/event feeds | PILOT_CANDIDATE; no credentials or license yet |
| SportsDataIO | Independent commercial comparison for player logs, boxscores and historical coverage | SECONDARY_CANDIDATE |
| ESPN | Independent game schedule/score/boxscore cross-check and existing observed source | REFERENCE_CANDIDATE; field and history coverage must be audited |
| NBA Stats / nba_api | NBA-native statistical cross-check where accessible and permitted | REFERENCE_ONLY; availability and usage rights unverified |
| Polymarket | Market line/price observation only; not a basketball performance-data source | MARKET_REFERENCE |
| Other licensed archive | Pre-2013 extension or specialist event/rotation data if required | TO_BE_EVALUATED |

Sportradar is the first candidate to test, not a selected or connected provider. SportsDataIO and ESPN provide source diversity; NBA Stats is a supplementary check, not a guaranteed production feed. Provider access, terms, retention and derived/commercial-use rights must be reviewed before importing data.

## Field-specific source validation

For every source and data field, measure:
- expected versus returned games and player-game rows;
- season, competition, team and player coverage;
- null rates, DNP/zero-minute semantics and stat definitions;
- game, player and franchise identity match rates;
- quarter, overtime and final-score reconciliation;
- source publication, update, effective and ingestion timestamps;
- correction/version history, latency, failure rate and pagination;
- license rights for raw storage, derived features, model training, display and commercial use.

The comparison layer emits AGREEMENT, CONFLICT or SINGLE_SOURCE. It preserves all observations, timestamps, payload lineage and value hashes. It does not elect a winner. A future field-specific reliability model may be learned only from independently adjudicated outcomes on chronological holdouts.

## Lessons transferred from NEPTUNE — methodology, not code coupling

JUPITER should reuse the research lessons and validated statistical ideas developed in NEPTUNE while keeping code, data stores and release branches isolated.

1. **Possession-based team context:** estimate pace from boxscore possessions using FGA + 0.44*FTA - OREB + TOV where inputs are complete. Label it estimated; cross-check provider pace/play-by-play where available.
2. **Offence and defence:** track offensive and defensive efficiency, opponent-adjusted matchup rates, and sample coverage. Never call derived estimates official NBA stats.
3. **Recent form:** preserve recent game windows and recency-weighted form, but shrink small samples toward season, role and league priors. Separate workload changes from per-minute/per-possession rate changes.
4. **Home/away context:** maintain venue splits with sample counts and shrinkage toward overall performance. Do not let tiny venue samples dominate.
5. **Schedule context:** record rest days, back-to-backs, travel and schedule density. Apply point adjustments only after walk-forward evidence demonstrates stable incremental value.
6. **Overtime:** treat regulation scoring and overtime separately; full-game total distributions must include an overtime mixture, while first-half and second-half regulation features remain distinct.
7. **Market benchmark:** capture opening/current/closing lines and prices with timestamps. Compare model distribution with market consensus; do not treat market price as observed game truth.
8. **Calibration and CLV:** maintain an immutable prediction/settlement ledger, rolling-origin backtests, Brier/log loss/reliability for probabilities, MAE/RMSE for means, interval coverage/CRPS for distributions, and closing-line value.
9. **Ablation discipline:** add injury, rest, venue, continuity, age, coach or matchup adjustments only if they improve out-of-sample results over simpler baselines.

The Neptune code pipeline must not be imported or modified by Jupiter. Implement Jupiter-native equivalents against Jupiter's normalized facts and point-in-time memory.

## Past / present / future prediction flow

1. **Past — historical memory:** player-game facts, team scorecards, quarters, player career trajectories, roster stints, role/coach regimes, availability/transactions and source versions.
2. **Present — exact cutoff state:** current roster and rotation, known injuries/status reports, recent player minutes and rates, team pace/efficiency, opponent matchup, rest/travel and current market observations available by cutoff.
3. **Future — scenario distributions:** projected player minutes and rates, rotation redistribution scenarios, team possessions and efficiency, correlated team/player outcomes, regulation and overtime mixture, then total and margin distributions.
4. **Evaluation — after the game:** immutable result reconciliation, error analysis, calibration, CLV and drift. Only completed chronological evidence can update model parameters.

## Forecast contract

Every future forecast must include:
- game identity and scheduled tipoff;
- exact as-of timestamp and source snapshot fingerprint;
- projected home/away points, total and margin distributions;
- regulation first-half and second-half distributions where supported;
- player-level points, rebounds, assists, 3PM, steals and blocks distributions where coverage supports them;
- uncertainty intervals, source coverage and conflict flags;
- model/feature versions, sample sizes and missing-input flags;
- calibration status and explicit eligibility state.

Do not issue a probability or betting edge from descriptive statistics alone. A forecast is RESEARCH_ONLY until identity, coverage, point-in-time leakage, chronological backtest and calibration gates pass.

## Next build sequence

1. Connect provider adapters only after access and rights checks.
2. Run a representative multi-source proof-of-coverage pilot and compare field-by-field.
3. Backfill verified schedule, game/team scorecards and player boxscores.
4. Expand temporal roster, availability, transaction, role and coach timelines.
5. Build player minutes/rate distributions and team pace/efficiency features.
6. Implement joint game simulation with regulation/overtime structure.
7. Run rolling-origin backtests and ablations; publish calibration only when earned.

## Archive-level source coverage report

The append-only SQLite archive exposes `source_coverage_report(as_of_utc=...)`.
It groups observed batches by provider and resource and reports manifest row counts,
accepted player-game facts, team score observations, quarantined rows, fetch-time
range and observed game-date range. It applies the supplied point-in-time cutoff
and deliberately leaves the expected game denominator null until a verified
schedule archive exists. This is an observed coverage inventory, not a completeness
certificate or provider reliability score.

## Provider-neutral schedule adapter contract

`engine/jupiter_schedule_adapters.py` converts provider records only through
explicit dotted-path mappings and explicit provider-status maps. It does not
guess field names, infer status semantics, invent canonical team IDs or assume
a provider response format. Provider team IDs must resolve through the effective-dated
JUPITER team crosswalk on the game date; unresolved or out-of-window IDs are quarantined. Unmapped/missing fields are quarantined with a
row index and reason. Naive timestamps are accepted only when the profile
explicitly declares UTC; numeric epoch timestamps require a future explicit
unit-aware parser and are currently rejected.

`data/schedule_adapter_profiles.json` records candidate providers as awaiting
verified mappings. No live profile is enabled. Before enabling one, capture a
licensed sample payload, verify its documented fields and pagination, establish
timezone and schedule-revision semantics, map provider team IDs through the
JUPITER team crosswalk, and review retention/derived-use rights. The normalized
observations can then enter the existing append-only archive through the
schedule-aware ingestion pipeline.

The adapter's output is not proof of source completeness. The expected-game
denominator remains provider- and season-scoped; source disagreement and missing
coverage must remain visible rather than being filled by another provider.
