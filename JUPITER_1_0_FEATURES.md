# JUPITER 1.0 — Prediction feature contract

`build_player_prediction_features` turns descriptive profiles, advanced metrics, career history, availability and team context into a versioned feature dictionary.

Each feature has an explicit status: AVAILABLE or MISSING_NOT_IMPUTED. The feature set records the as-of timestamp and sample quality. Profiles dated after the prediction cutoff are rejected.

The output is a research feature candidate, not a probability or betting recommendation. Features must still pass chronological walk-forward validation, missingness analysis, leakage tests, calibration, drift checks and comparison with simple baselines before model use. No betting edge is asserted.
