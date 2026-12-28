# LUNA 0.2 — Validation & Measurement Framework

## 1. Why validation is mandatory

The system must prove that a contextual signal adds information beyond the statistical baseline. A compelling story is not evidence of predictive value. A correlation observed after a game is not automatically a usable pre-game signal.

## 2. Three evaluation layers

### Layer A — Evidence quality
Measure whether LUNA correctly captured the real-world information:
- source accuracy and authority
- publication-to-detection delay
- proportion of claims later confirmed, corrected or rejected
- duplicate/repost rate
- stale-signal rate
- unresolved-conflict rate

### Layer B — Mechanism validity
Measure whether the proposed basketball mechanism occurred:
- expected vs actual minutes
- expected vs actual role / usage
- lineup and rotation changes
- pace and efficiency changes
- opponent shot profile / rim access / turnovers / rebounds
- whether the hypothesized channel moved in the expected direction

### Layer C — Predictive contribution
Compare a statistical baseline against the same baseline plus validated LUNA features:
- mean absolute error and root mean squared error for total points
- calibration and log loss / Brier score for probabilistic events where applicable
- interval coverage and interval width
- performance by team, signal type, season phase and lead time
- stability and performance under different market/line contexts, where lawful data is available

Use the same games, cutoff timestamps, and evaluation protocol for both models.

## 3. Correlation is not causation

A signal may correlate with a result because both are caused by another factor. Example: teams may play slower in games where a star is absent, but the absence may coincide with a different opponent, travel sequence, or coaching strategy.

For every influence hypothesis:
- draw the proposed causal chain
- identify confounders
- define the observation window and outcome
- specify a comparison group or baseline
- test on held-out games
- report uncertainty and failure cases

## 4. Experimental protocol

1. Freeze the pre-game information cutoff (e.g., 60 minutes before tip, with a separate late-update snapshot).
2. Store only information that was available by that cutoff.
3. Generate a baseline prediction without LUNA.
4. Generate an experimental prediction using only eligible LUNA signals.
5. Record actual outcome and intermediate variables.
6. Evaluate over a sufficiently large, pre-defined sample.
7. Report results by signal family; do not hide a weak module inside an aggregate.
8. Promote a signal to production only after prospective validation and stability checks.

Avoid data leakage: post-game reporting, later injury updates, final lineups, or future statistics must not enter an earlier snapshot.

## 5. Suggested first pilot: player availability

Start with one narrow and high-quality signal family:
- official availability designation and timestamp
- expected minutes before and after status change
- replacement minutes
- player/team lineup context
- pace, offensive rating and defensive rating
- actual team points and game total

Why start here: the event is relatively concrete, source quality can be high, and the mechanism from availability to minutes/roles can be observed. This is a better first experiment than attempting to quantify vague locker-room sentiment.

## 6. Social trend validation

Treat public discussion as an attention measure, not a direct performance variable. Evaluate:
- unique authors and independent source clusters
- engagement velocity relative to baseline
- original content vs repeated content
- source quality mix
- whether the trend preceded a verified event or merely followed it
- whether it adds predictive information after official/news information is already known

If social volume adds no out-of-sample value, keep it as a media dashboard feature, not a game-impact feature.

## 7. Promotion gates

A feature can move from exploratory to eligible only if:
- definition and source provenance are stable
- collection cutoff is reproducible
- leakage checks pass
- it adds out-of-sample value versus baseline
- uncertainty is calibrated
- results are not driven by one team, one star, or a tiny sample
- performance remains stable over time

## 8. Reporting standard

For every evaluation, publish:
- sample size and dates
- data coverage / missingness
- model version and cutoff rule
- baseline and experimental metrics
- confidence intervals
- results by module and subgroup
- known limitations and examples of failure

Do not declare improvement from a handful of games. Prefer a modest, repeatable gain over a large, unstable effect.
