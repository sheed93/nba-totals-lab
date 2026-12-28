> **Status update — superseded by JUPITER_MODEL_BLUEPRINT.md (0.4).**
> This 0.1 foundation is retained as a transparent baseline and test comparator only.
> Its season-wide averages and simple recent-rate shrinkage are not regime-aware,
> do not model transactions/injuries/role changes, and must not be used as the final
> live projection engine or as calibrated betting probabilities.

# JUPITER — Foundation 0.1

## Project boundaries

- VÉNUS is frozen. JUPITER does not import, edit, or replace VÉNUS.
- NEPTUNE remains the active game-total pipeline and is evaluated on its next four games.
- JUPITER is an isolated player/team modelling package. This foundation adds no changes to the NEPTUNE runtime, scheduled workflow, app, or production data.
- Current implementation is a transparent baseline, not a validated betting model.

## First deliverable

```text
Normalized player game logs
        -> point-in-time player profile
        -> minutes estimate
        -> per-minute rate model
        -> baseline PTS / REB / AST / 3PM / STL / BLK / TOV projections
        -> future distribution and validation layers
```

## Canonical player-game record

Required fields:
- `player_id`: stable provider-independent identifier (string)
- `game_date`: ISO-8601 date/time
- `minutes`: numeric minutes, not MM:SS text

Optional identity/context:
- `player_name`, `team_id`, `opponent_id`, `is_home`, `started`

Observed counting stats:
- `points`, `rebounds`, `assists`, `three_pointers_made`, `steals`, `blocks`, `turnovers`

Missing values remain null. A real zero remains zero. Do not convert missing box-score fields into zero.

## Point-in-time safety

For a prediction at date D, only player games with game_date < D may enter features. The current game's date is excluded. Profiles are sorted newest first and duplicate player/date rows are removed. Injury and lineup reports must also be stored with their observation timestamp; a later update must never leak into a historical replay.

## Minutes model 0.1

The baseline combines season minutes with a recent 10-game estimate. The recent weight is capped and depends on available history. An explicit rotation override can be supplied only when supported by a verified lineup/role assessment. The engine does not automatically transfer an absent player's minutes to another player.

The initial uncertainty label is NOT_CALIBRATED. A later version must model a minutes distribution and scenario probabilities from chronological historical data.

## Statistical rate model 0.1

For each statistic:
1. Calculate per-minute production for every observed game with positive minutes.
2. Calculate a season rate and a recency-weighted last-10 rate.
3. Shrink the recent rate toward the season rate using a conservative prior.
4. Multiply by expected minutes.
5. Accept optional, explicit contextual multipliers only within [0.80, 1.20].

This is a transparent baseline for comparison, not the final model. It intentionally does not manufacture matchup, injury, pace, usage, or teammate adjustments when those features are absent.

## Initial individual markets

PTS, REB, AST, 3PM, STL, BLK, TOV.

## Planned team markets

- Team points (home and away separately)
- Point margin / spread
- Game total (integration with VÉNUS only after its freeze gate)
- Quarter and half totals in a later phase

Team models will need their own features and calibration. Player projections must not be forced to sum to team projections without a coherent joint model.

## Required future layers

1. Provider adapters and stable player identity mapping.
2. Season and career history, team changes and season boundaries.
3. Minutes and rotation scenarios.
4. Injury/status snapshots with timestamps.
5. Role, usage, pace, opponent and matchup features.
6. Stat-specific count distributions and predictive intervals.
7. Monte Carlo joint simulations for correlated player/team outcomes.
8. Market line snapshots and no-vig probabilities where permitted.
9. Chronological walk-forward validation and immutable projection ledger.

## Validation rules

Every projection must record:
- player_id, game_id, prediction timestamp, as-of cutoff
- model version and feature snapshot/version
- projected minutes and all stat means
- uncertainty/distribution status
- availability and data-quality flags
- market line snapshot separately from the model output
- eventual actual outcome and settlement timestamp

Track MAE/RMSE for means; Brier/log loss and calibration for probabilities; interval coverage for distributions. Compare against simple baselines. No probability or value signal is published until calibrated on an adequate out-of-sample sample.

## Test

Run:
```bash
python -m unittest discover -s tests -v
```

JUPITER 0.1 is a foundation only. It is not yet a live projection feed and must not be represented as validated.
