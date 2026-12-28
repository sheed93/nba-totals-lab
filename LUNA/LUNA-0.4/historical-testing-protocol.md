# LUNA 0.4 — Historical Testing & Replay Protocol

## 1. Objective

Determine which LUNA signals genuinely add reliable information beyond a statistical baseline. LUNA 0.4 is an evaluation environment, not a mechanism for tuning results until they look good.

## 2. Research units

Use three linked units:
1. **Game snapshot:** what was knowable at a fixed pre-game cutoff.
2. **Signal event:** contextual observation, source, timestamps, confidence, and validity.
3. **Outcome/mechanism record:** actual minutes, lineup, pace, efficiency, points, and final game total.

Never mix information published after the snapshot cutoff into that snapshot.

## 3. Snapshot policy

Create fixed snapshots at:
- T-24 hours (early context)
- T-6 hours (updated context)
- T-60 minutes (primary pre-game snapshot)
- T-15 minutes (late availability snapshot)

These are proposed research cutoffs. Store exact UTC timestamps and the local scheduled tip time. A snapshot is immutable once scored.

## 4. First test cohort: player availability

For every relevant game:
- official status and publication timestamp
- expected minutes / availability probability using only pre-cutoff data
- actual status and actual minutes
- replacement player minutes and role
- team and opponent lineups
- possessions / pace
- offensive and defensive efficiency
- team points and game total

Evaluate status changes separately from stable absences. Avoid mixing questionable, probable, out, minutes restriction, and return-from-injury into one category.

## 5. Baselines and comparisons

Compare:
A. Simple historical/team baseline.
B. Strong statistical baseline using only data available before cutoff.
C. Baseline plus eligible LUNA availability features.
D. Baseline plus additional contextual features only after separate pre-registration.

All versions use identical games, cutoff times, data availability rules and outcome definitions.

## 6. Statistical methods

- Descriptive matched comparisons for initial diagnosis.
- Regularized regression for continuous outcomes and shrinkage of small samples.
- Hierarchical effects for players/teams where justified.
- Event-study / difference-in-differences only when pre-trends and comparison assumptions are defensible.
- Bootstrap or robust intervals for uncertainty.
- Rolling-origin / chronological validation to preserve time order.

On/off statistics are descriptive and confounded; never interpret them alone as causal player impact.

## 7. Leakage and bias controls

- Use only data published/available by snapshot cutoff.
- Freeze injury reports, news and lineup state at that timestamp.
- No postgame articles, retrospective labels or final injury corrections in pregame features.
- Keep a record of missing sources and missingness patterns.
- Separate training, validation and final test periods chronologically.
- Do not randomly split repeated games in a way that leaks future team/player states.
- Avoid selecting features based on final test outcomes.
- Include market lines only in a separate benchmark track, with timestamped line history and no leakage.

## 8. Metrics

For total points:
- MAE and RMSE
- signed error / bias
- error by predicted-total band and game context

For probabilistic outputs:
- Brier score and log loss
- calibration curve / reliability
- interval coverage and interval width

For mechanism:
- expected vs actual minutes
- role redistribution error
- pace and efficiency residuals

For feature value:
- incremental out-of-sample change vs baseline
- confidence intervals on metric differences
- stability by season, team, signal family and cutoff horizon

## 9. Minimum evidence for promotion

No universal sample-size threshold is assumed. Determine sample needs from power and uncertainty analysis before testing. A feature cannot be promoted merely because it improves one season or a small set of teams.

Promotion requires:
- reproducible source capture and cutoff
- stable definition
- acceptable missingness and entity resolution
- no material leakage
- out-of-sample improvement with uncertainty reported
- prospective shadow test
- monitoring for drift

## 10. Failure analysis

For every test, inspect:
- false positive contextual alerts
- true events with no observed effect
- effect direction reversals
- small-sample overestimation
- team/player-specific dependence
- late-breaking changes missed by the system
- whether the mechanism occurred but did not move the final total

## 11. Output

Publish a test card with cohort dates, sample size, cutoff, features, baseline, model version, metrics, confidence intervals, exclusions, missingness, failure cases and promotion decision.

A null or negative result is a useful result. Keep features as descriptive context if they fail to improve prediction.
