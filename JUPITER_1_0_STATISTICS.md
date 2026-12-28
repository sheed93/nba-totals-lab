# JUPITER 1.0 — Player and advanced statistics

## Descriptive player statistics
The base reader computes per-game totals, per-36 rates, aggregate FG%, 3P%, FT%, eFG%, TS%, attempt rates, assist-to-turnover ratio, volatility and 5/10/20/30-game windows. Aggregate percentages use summed makes/attempts. Null inputs remain missing; per-36 rates and shooting efficiencies require complete observations in the requested window.

## Context-dependent advanced metrics
`engine/jupiter_advanced.py` adds usage percentage, assist percentage, total/offensive/defensive rebound percentages, team pace per 48 minutes, and estimated team offensive/defensive ratings. These require same-scope player, team and (for rebound rates/defensive rating) opponent totals. Team minutes and game duration must reflect the same sample and overtime exposure. If the player or team stat coverage is incomplete, the corresponding metric is withheld.

## Definitions and caveats
- Usage% is a boxscore-based estimate using FGA + 0.44×FTA + TOV and team-minute scaling.
- AST% uses team field goals made, player field goals made, player assists and minute share.
- Rebound percentages require both team and opponent rebound opportunities.
- Pace is estimated possessions normalized to 48 minutes.
- Team ORtg/DRtg are estimates using the supplied estimated possession denominator.

These are transparent boxscore-derived estimates, not certified official NBA advanced metrics. No lineup-based on/off, defensive impact, opponent-adjusted value or player offensive rating is claimed. Such metrics require richer possession/lineup data.

## Prediction use
Advanced metrics are feature candidates only. Every unavailable feature is represented as null with a status. No default zero, synthetic replacement or calibrated prediction is created.
