# JUPITER 1.0 — Descriptive player statistics

## Role in the architecture
This layer consumes normalized, identity-resolved player-game facts. It does not read provider payloads directly and does not modify raw records. It sits after ingestion/validation and before predictive feature engineering.

## Current calculations
- Per-game counts, total counts, per-36 rates, total minutes and minutes per game.
- Field-goal, three-point and free-throw percentages.
- Effective field-goal percentage: (FGM + 0.5 × 3PM) / FGA.
- True-shooting percentage: PTS / (2 × (FGA + 0.44 × FTA)).
- Three-point attempt rate: 3PA / FGA; free-throw attempt rate: FTA / FGA.
- Assist-to-turnover ratio.
- Population volatility across observed game values, with sample count.
- 5/10/20/30 most-recent game windows and recent-10 versus prior-20 per-36 descriptive deltas.

All aggregate percentages are calculated from summed numerators and denominators, not by averaging game percentages. Per-36 rates use total observed stat divided by total minutes. If any stat observation is missing in a window, per-36 is withheld rather than treating unknown as zero.

## Point-in-time rules
A fact is eligible only if game time, source publication/update time and ingestion time are known and no later than the requested cutoff. Future games, late-ingested rows and duplicate game IDs are excluded. Season filtering is explicit.

## Quality and limits
The reader validates required identity/date/minutes fields and flags impossible shooting arithmetic. Warnings are retained in the profile; values are not silently corrected. Null denominators yield null percentages.

Usage percentage, offensive/defensive rating, rebound/assist percentage, pace-adjusted and opponent-adjusted metrics are intentionally not calculated until the required team/opponent possessions, minutes, rebound opportunities and lineup context are sourced. This is safer than approximate labels.

## Version
Part of JUPITER 1.0 candidate. Descriptive statistics only; no market probability or betting recommendation is generated here.
