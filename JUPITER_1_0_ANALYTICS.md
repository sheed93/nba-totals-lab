# JUPITER 1.0 — Unified analytics snapshot

`build_analytics_snapshot` connects point-in-time facts to:
1. Descriptive player profiles and 5/10/20/30-game windows.
2. Longitudinal player career and season/team statistical histories.
3. Team-game boxscore aggregation and season-level rotation history.
4. Reconstructed match records with two team participants and combined score where complete.
5. Context-dependent advanced metrics when same-scope player/team/opponent inputs are supplied.
6. Prediction feature candidates with per-feature availability and sample quality.

The snapshot rejects future/late facts through the historical store. It does not fetch data, perform identity matching, persist a production database or produce calibrated probabilities. Output scope is only the validated facts supplied.
