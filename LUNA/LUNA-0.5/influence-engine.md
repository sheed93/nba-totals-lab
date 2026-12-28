# LUNA 0.5 — Quantitative Influence Engine

## 1. Objective

Convert qualified contextual evidence into measurable, uncertainty-aware estimates of changes in basketball variables. LUNA 0.5 prepares a candidate influence output; it does not send adjustments to JUPITER or generate betting decisions.

## 2. Three distinct outputs

Do not collapse these concepts:
1. **Evidence quality:** how trustworthy and current is the underlying information?
2. **Mechanism estimate:** what basketball variables may change, and by how much?
3. **Outcome contribution:** does adding those variables improve prediction on unseen games?

A strong source can describe an event whose basketball impact is negligible. A plausible mechanism can exist without enough data to estimate its magnitude. A measurable effect can still fail to improve total-points forecasts.

## 3. Influence record

Each candidate influence must include:
- source signal IDs and evidence references
- game/team/player scope
- event and mechanism description
- affected intermediate variables
- baseline and comparison window
- estimate, uncertainty interval and sample size
- model and feature versions
- confounders and missing data
- validation status and eligibility
- creation time and expiration time

## 4. Influence dimensions

Use separate fields rather than a premature composite score:
- **Evidence confidence (0–10):** source and claim reliability.
- **Mechanism confidence (0–10):** strength of the proposed basketball pathway.
- **Estimated magnitude:** measured in the natural unit of the target variable, not a generic influence scale.
- **Uncertainty:** standard error or interval when estimable; otherwise explicit unknown.
- **Persistence:** event validity window / expected duration.
- **Coverage:** proportion of relevant minutes/roles/players exposed.
- **Validation maturity:** exploratory, retrospective-tested, prospective-shadow-tested, production-eligible.

Ordinal confidence ratings are review aids, not calibrated probabilities. Do not multiply them together to manufacture a probability.

## 5. Basketball variable map

Primary targets:
- expected player minutes and minutes distribution
- usage / touches / creation share
- team possessions and pace
- offensive rating
- defensive rating
- shot profile and rim frequency
- turnover rate
- offensive and defensive rebound rates
- free-throw rate
- lineup continuity / expected lineup mix

Outcome bridge:
`Expected Team Points = Expected Possessions × Expected Points Per Possession`

For a game total, model both teams and their interaction. A player absence may affect team offense, opponent offense, pace and variance simultaneously. Avoid a simplistic one-player-to-total-point coefficient.

## 6. First use case: availability shock

Workflow:
1. Resolve the official player status as of a fixed cutoff.
2. Estimate pre-event and post-event expected minutes.
3. Allocate minutes to likely replacements / lineups.
4. Estimate role and usage redistribution.
5. Estimate lineup-level offensive and defensive changes with shrinkage.
6. Estimate possession and pace effects separately.
7. Propagate uncertainty from status, minutes, replacement and efficiency.
8. Produce team-level point distribution only if all required components are supported.

If player status is uncertain, represent multiple availability scenarios rather than silently choosing one.

## 7. Estimation methods

Start with interpretable baselines:
- weighted rolling averages with opponent adjustment
- role- and lineup-conditioned historical rates
- regularized linear / generalized linear models
- hierarchical partial pooling for player/team estimates
- bootstrap or posterior intervals
- scenario mixtures for uncertain availability

Use complex machine learning only if it improves chronological out-of-sample results, calibration, robustness and interpretability enough to justify the added complexity.

## 8. No-estimate conditions

Return `not_estimable` if:
- no defensible mechanism is identified
- key lineup/minute inputs are missing
- evidence is stale or contradictory
- relevant sample is too small or non-comparable
- uncertainty is too wide to be decision-useful
- data leakage or source provenance cannot be ruled out

A null estimate is preferable to false precision.

## 9. Social/media influence firewall

Social attention features can describe:
- topic velocity
- unique author breadth
- source diversity
- narrative persistence
- sentiment distribution of public posts

They cannot be used as direct player motivation, locker-room chemistry, fatigue, injury, or performance variables without an independently verified event and a validated mechanism. Public fan sentiment is not a proxy for the private mental state of athletes.

## 10. Readiness gates

A candidate influence is:
- **Exploratory:** plausible mechanism; no validated magnitude.
- **Retrospective-tested:** tested on chronologically held-out historical data.
- **Prospective shadow-tested:** generated before games without affecting a production forecast; monitored on future games.
- **Eligible for integration design:** repeatable improvement, acceptable calibration, no material leakage, stable source coverage and documented failure modes.

Even at the final gate, JUPITER integration requires a separate contract and user-approved version milestone.
