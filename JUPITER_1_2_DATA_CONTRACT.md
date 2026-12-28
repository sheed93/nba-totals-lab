# JUPITER 1.2 — Data contract and model boundaries

Status: active quantitative baseline. LUNA is explicitly out of scope and must not be imported, joined, or used as a model feature.

## Canonical grain and identifiers

- Game: one record per ESPN event ID. `game_id` is a string and is the immutable game key.
- Team: one record per NBA franchise using the canonical 30-team abbreviation.
- Team-game: one row per (game_id, team_id), with opponent, home/away, scheduled tipoff, final points, and box-score-derived possessions and efficiencies.
- Prediction: one immutable record per (game_id, prediction_timestamp_utc, model_version).
- Market observation: one record per (game_id, capture_timestamp_utc, market_id, market_line); absent market values remain null.

ESPN aliases are normalized before joins. Do not join on display names. Do not infer missing box-score fields from derived rates.

## Data provenance and quality

Every feature should carry source, observed_at / generated_at, sample_count, and quality status. Raw source observations are retained separately from derived features. Null means unavailable; it must never be silently replaced with zero. A feature is model-eligible only when its inputs and sample threshold are satisfied.

Possessions use the team box-score formula:
`FGA - OREB + TOV + 0.44 * FTA`.
Use total team turnovers when present (including team turnovers), falling back to the regular turnover field only when total turnovers is absent. Never add team turnovers twice.

ORtg = points / possessions * 100. DRtg = opponent points / opponent possessions * 100. Pace, ORtg and DRtg are related outputs, not independent evidence; do not add them as three unconstrained copies of the same scoring signal.

## Season and time rules

- JUPITER 1.2 historical evaluation is regular-season only.
- ESPN season type 2 is accepted as regular season; known preseason and postseason types are excluded.
- When ESPN omits season type, use the configured regular-season start date as a documented fallback.
- Historical forecasts are strictly chronological. All games sharing a UTC game date are forecast before any result from that date is added to team histories.
- Every feature for a target game must be computed from games strictly earlier than its target date.
- Never use final box-score values, closing lines, or post-tipoff information in a pregame feature row.

## Initial core feature registry

| Feature | Grain | Meaning | Redundancy control |
|---|---|---|---|
| recent_pace | team-game history | rolling possessions | One shared pace input, not duplicated as points/game |
| recent_ortg | team-game history | points per 100 possessions | Distinct from raw points but correlated |
| recent_drtg | team-game history | opponent points per 100 possessions | Distinct defensive input |
| home_away_split | team-game history | venue-specific rates | Shrink toward overall rate; record split sample |
| rest_days | team-game | calendar days since previous game | Context only until validated |
| projected_total | game | pace × two opponent-adjusted efficiencies | Model output, not input |
| predictive_std | game | uncertainty of total | Keep prior clearly labelled until fitted |
| overtime_probability | game | regulation-to-OT mixture weight | Prior until fitted on historical outcomes |

Player-level features are not yet in the production JUPITER baseline. Add them only after reliable historical player minutes, availability, and box-score data are available at the pregame timestamp. Do not use current/final player stats to backfill historical pregame availability.

## Validation protocol

1. Use expanding / rolling walk-forward evaluation with a strict time boundary.
2. Compare all candidate variants on the same target cohort.
3. Report sample size, MAE, RMSE, signed bias and uncertainty calibration separately.
4. Do not infer betting ROI, CLV or win rate without timestamped historical market prices.
5. Keep descriptive segment diagnostics separate from coefficient fitting.
6. Promote a feature or coefficient only when it improves out-of-sample performance on a held-out chronological period and remains stable across samples.

## LUNA integration boundary (technical only)

JUPITER exposes a future optional, versioned external-context interface, but no LUNA data is read by this model. A future integration must be opt-in, timestamped, provenance-labelled, independently validated, and disabled by default. LUNA must never overwrite raw JUPITER inputs or silently alter baseline projections.
