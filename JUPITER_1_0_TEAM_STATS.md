# JUPITER 1.0 — Team-game statistics reader

This layer aggregates normalized player-game facts into team-game boxscores. It is downstream of identity resolution and does not read provider payloads.

## Rules
- Aggregate by canonical game ID and team ID.
- Count only rows explicitly marked PLAYED (default only for legacy facts where participation status is absent).
- Require every played-player row to have a value before emitting a team total for that stat.
- DNP/inactive rows do not contribute to played-player stat coverage.
- Duplicate player rows are flagged.
- Estimated possessions use FGA + 0.44 × FTA − offensive rebounds + turnovers.
- Estimated offensive rating is points divided by estimated possessions × 100.
- Possessions and offensive rating remain null if any required team input is incomplete.

These are descriptive estimates, not official NBA advanced stats. Pace requires opponent/team matchup context and game duration; usage, rebound percentage, assist percentage and defensive rating require additional inputs and are not inferred here.
