# JUPITER — Contextual Statistical Engine Blueprint 0.4

## Mission

JUPITER is a point-in-time, player-first and context-aware NBA statistical engine.
It must explain what is happening now, not extrapolate a franchise's entire history
as though its roster, coach, pace and playing style were unchanged.

It produces auditable player, team and game distributions. It does not publish
betting probabilities until chronological out-of-sample calibration supports them.

## Non-negotiable modelling principles

1. **No timeless franchise averages.** A franchise's historical seasons are not one
   homogeneous sample. Old team-level results are context, not a direct estimate of
   today's team.
2. **Players are the atomic performance layer.** Team production is reconstructed
   from player-level minutes, roles, rates, lineups and availability. Team box scores
   remain useful for pace and team-level outcomes, but cannot explain roster changes.
3. **Time-aware identity.** Player and franchise IDs are immutable; roster membership,
   team, role, coach, availability and aliases are time-bounded facts.
4. **Point-in-time only.** A feature can be used only if both the event occurred before
   the prediction cutoff and the source information was published/available by that
   cutoff. Later corrections and injury updates cannot leak backwards.
5. **Regime-aware history.** Trades, major role changes, coach/system changes and
   rotation changes can create new team regimes. A regime boundary is evidence-based,
   not inferred from franchise name or arbitrary season labels.
6. **No naive minutes transfer.** An absent player's minutes, usage or production are
   not assigned one-for-one to teammates. Redistribution is learned from comparable
   historical lineups/roles and represented as scenarios with uncertainty.
7. **Missing is not zero.** Unknown, unreported and true zero values remain distinct.
8. **Every estimate has provenance.** Store feature lineage, source timestamps,
   model version, sample sizes, uncertainty and quality flags.

## Data model — separate entities, separate timelines

### Stable entities
- Player identity and provider crosswalks.
- Franchise identity and provider crosswalks.
- Game identity.
- Coach identity where reliable.
- Provider/source identity.

### Temporal facts
- Player-team roster stints: start/end, transaction type, source.
- Player role/rotation stints: starter/bench, position/role, expected minutes band,
  usage responsibility and effective dates.
- Availability snapshots: active, probable, questionable, doubtful, out, minutes
  restriction, return-from-injury; each with observed/published timestamps.
- Player season and career stints: age on game date, experience, team, role and stats.
- Team context events: trade, signing, release, coach change, rotation shift, injury,
  return, retirement, suspension and other verified changes.
- Coach/team system periods: coach, pace/rotation tendencies and effective dates.
- Game facts: scheduled, tipoff and final timestamps; participants; venue; box score.

A trade is a transaction fact and changes roster membership from its effective date.
An injury is a time-varying availability fact, not a permanent player-performance
reduction. A return from a long absence starts a distinct workload/conditioning
scenario until evidence supports normal minutes. Age and career stage are evaluated
on the game date, never using today's age in old seasons.

## Historical relevance: how Jupiter avoids false comparisons

For a prediction at time T, Jupiter constructs a **current team regime** from facts
known at T. It then retrieves history in layers:

1. Current roster and current role/availability.
2. Recent games played by the current player group and current rotation.
3. Recent individual player form, with season/career baselines as shrinkage priors.
4. Comparable historical lineups and role combinations, if sample size permits.
5. Current-season team-level pace/efficiency, adjusted for roster continuity.
6. Prior seasons only through player-level carryover and verified system continuity.
7. Franchise-wide historical data only as weak, explicitly labelled context or a
   league/team prior — never as an unqualified current-team average.

Team continuity should be quantified using player-minute shares, not merely the
number of familiar names. A returning star with 35 minutes matters more than a
returning end-of-bench player. Continuity metrics must report the exact denominator,
lookback window and missing-minute coverage.

A season boundary does not automatically reset a player. A trade does not erase a
player's individual skill history, but it does change team context, role, teammates
and expected minutes. Historical player rates transfer with shrinkage and context
adjustments, not as raw team totals.

## Player intelligence layer

For every player, maintain:
- Career and season profile, age on date, experience and games played.
- Recent 5/10/20 game production, minutes, starts and role.
- Per-minute and per-possession rates alongside per-game volume.
- Usage/shot profile and efficiency where source fields are complete.
- Volatility, consistency, sample size and uncertainty.
- Injury/absence history and return-from-absence workload ramp.
- Team/coach/role stints and trade dates.
- Teammate and lineup context.
- Home/away and opponent splits only with sample counts and shrinkage.
- Data-quality flags and source coverage.

Age effects are learned from historical player trajectories by role and position
when the sample is adequate. Do not hard-code a simplistic age penalty or assume
retirement from age alone. Decline, development and retirement risk are separate
signals with uncertainty.

## Team and game intelligence layer

Team estimates are assembled from:
- Player-level projected minutes and player rate distributions.
- Rotation/lineup combinations and role redistribution scenarios.
- Pace and possession estimates.
- Offensive/defensive efficiency with opponent strength.
- Current roster continuity and regime age.
- Rest, travel, back-to-back and schedule density.
- Coach/system period and tactical style where measured.
- Availability and minutes restrictions.
- Matchup interactions, rebound/shot/turnover profile and foul/FT tendencies.
- Game state and overtime treatment for full-game totals.

Team box-score aggregates are used as observed outcomes and cross-checks. They do
not replace player-level explanation. Player projections and team projections must
be reconciled through a joint simulation, not by independently summing means.

## Event impact and scenario engine

Every material event is represented with:
- event type and affected player/team IDs;
- effective time and source publication time;
- expected duration/status where known;
- evidence/source and confidence;
- affected dimensions (availability, minutes, role, pace, lineup, etc.).

Examples:
- Star traded: old and new team regimes split at effective time; player identity and
  individual career history persist.
- Starter injured: availability changes from the report timestamp; replacement minutes
  are scenario-based and learned from comparable rotations.
- Player returns after long absence: minutes cap/ramp and uncertainty are explicit.
- Coach changes: new tactical regime begins at effective date; old team results are
  downweighted unless system continuity is demonstrated.
- Veteran decline: age curve is a prior, updated by current minutes, efficiency,
  movement/availability proxies where supported; no age-only deterministic forecast.

## Projection flow

Raw source snapshots
  -> identity resolution
  -> normalized player/game/team facts
  -> temporal roster, role, availability and event timelines
  -> point-in-time feature store
  -> player minutes and rate distributions
  -> lineup/team pace and efficiency distributions
  -> joint game simulation
  -> total-points distribution and market comparison
  -> immutable prediction ledger
  -> walk-forward calibration and drift monitoring

Each layer must be independently testable and replayable.

## Statistical treatment

- Use recency weighting, but do not let a short hot/cold streak dominate.
- Shrink sparse player/lineup samples toward role, season and league priors.
- Distinguish between rate changes and workload changes.
- Estimate uncertainty and distribution shape, not just a point mean.
- Model correlated outcomes (minutes, usage, teammates, pace and scoring) jointly.
- Validate any context adjustment on time-ordered holdouts; do not hand-tune multipliers
  to historical results.
- Compare with simple baselines and market lines. A more complex model must earn its
  complexity through out-of-sample improvement.

## Validation gates before live use

1. Identity completeness and duplicate resolution.
2. Player-game coverage by season and provider.
3. Transaction/roster/availability timestamp completeness.
4. No future-information leakage in replay tests.
5. Backtests split chronologically, with rolling origin.
6. Metrics: MAE/RMSE for means; log loss/Brier and reliability for probabilities;
   interval coverage and CRPS for distributions; calibration by season, role and
   market line range.
7. Ablation tests proving whether injuries, continuity, age, coach and lineup features
   add out-of-sample value.
8. Drift checks after trades, All-Star break, playoffs and season boundaries.

## Current repository reality and restrictions

The existing `data/game_history.json` is a team-level ESPN game-summary/box-score
history. It does not by itself provide historical player box scores, transaction
timelines, injury report snapshots, rotation roles or coach changes. These datasets
must be sourced and independently validated before the player-first engine can be
fully populated. Do not pretend that team box scores are a complete player database.

The current `engine/jupiter_engine.py` and `engine/player_form.py` are exploratory
baseline modules. Their season-wide player aggregates are not the final contextual
model and must not be interpreted as regime-aware or calibrated. Keep them as
comparison baselines until their replacements pass tests and walk-forward validation.

VÉNUS remains frozen. NEPTUNE remains independent. JUPITER work stays on
`jupiter-foundation` until an explicit integration gate is passed.

## Build sequence

- 0.4: temporal data contracts for roster stints, availability, player season stints
  and context events; formalize regime-aware architecture.
- 0.5: normalized player-game ingestion and player identity crosswalk coverage.
- 0.6: roster/transaction/availability timelines and point-in-time replay.
- 0.7: player role, minutes and rate distributions; return-from-injury ramp.
- 0.8: team regime, lineup continuity, coach/system and opponent-adjusted efficiency.
- 0.9: joint player/team Monte Carlo simulation for game totals.
- 1.0: walk-forward calibration, reliability reports and guarded live output.

Do not skip data coverage gates to reach a higher version number.


## Candidate implementation map

- `engine/jupiter_temporal.py`: temporal eligibility, player intelligence, age-on-date features, recent form, availability, return-ramp descriptor, minute-share continuity, research total simulation and calibration diagnostics.
- `schemas/player_game_fact.schema.json`: provenance-rich normalized player-game observation contract.
- `tests/test_jupiter_temporal.py`: tests for age, future injury leakage, form cutoff, unknown injury state, minute-share continuity, return-ramp honesty, simulation determinism and calibration metrics.

This is a coherent 1.0 candidate implementation, not a declaration that every data source and model layer is production-ready. Historical player logs, transactions, injury snapshots, rotation/coach history, learned age curves and out-of-sample calibration remain explicit ingestion/validation gates.
