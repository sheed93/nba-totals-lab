# JUPITER 1.0 — Analytics snapshot orchestration

`build_analytics_snapshot` connects the historical fact store, player descriptive statistics and team-game aggregation.

1. Apply point-in-time eligibility using game, source publication/update and ingestion timestamps.
2. Optionally scope to one explicit season.
3. Build a descriptive profile for each canonical player ID.
4. Aggregate team-game totals with player-row completeness checks.
5. Return a read-only snapshot with explicit coverage and calibration status.

No source fetching, identity matching, persistence or predictive probability is performed by this layer. The output is only as complete as the validated facts supplied.
