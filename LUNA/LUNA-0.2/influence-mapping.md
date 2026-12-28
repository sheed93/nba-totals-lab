# LUNA 0.2 — Influence Mapping (LIM)

## 1. Purpose

Influence Mapping is the bridge between contextual evidence and measurable basketball variables. It does not convert a headline or sentiment score directly into points. It identifies a plausible mechanism, measures the intermediate variables, and estimates effects only after historical validation.

## 2. The causal chain

```text
REAL-WORLD EVENT
   ↓
EVIDENCE / OBSERVATION
   ↓
CONTEXTUAL STATE
   ↓
BASKETBALL MECHANISM
   ↓
MEASURABLE INTERMEDIATE VARIABLES
   ↓
ESTIMATED OUTCOME EFFECT + UNCERTAINTY
```

Example: confirmed player absence → expected minutes unavailable → replacement and role redistribution → lineup-level offensive/defensive efficiency and pace → estimated change in team points and game total.

Every arrow is a hypothesis to test, not an automatic truth.

## 3. Signal-to-mechanism catalogue

| Context signal | Candidate mechanism | Intermediate measures | Possible total effect |
|---|---|---|---|
| Player ruled out | Minutes and role redistribution | Expected minutes, usage, lineup net rating, replacement quality | Either direction |
| Player questionable / minutes limit | Availability uncertainty | Probability of playing, expected minutes distribution, late lineup variance | Mean and variance |
| Primary creator absent | Creation shifts to teammates | Assist rate, turnover rate, half-court efficiency, usage redistribution | Either direction |
| Rim protector absent | Opponent rim access changes | Rim frequency, rim FG%, free-throw rate, defensive rebounding | Often opponent scoring channel; validate |
| High workload / compressed schedule | Possible reduced execution or pace | Recent minutes, possessions, transition frequency, efficiency | Uncertain; not assumed |
| Rotation change | Different lineup combinations | Lineup minutes, on/off with controls, substitution patterns | Either direction |
| Coach tactical statement / change | Strategy or matchup changes | Shot profile, coverage proxies, pace, lineup choices | Depends on implementation |
| Documented team trend | Stable or changing performance | Rolling pace, ORtg, DRtg, shot profile, turnover/rebound rates | Depends on persistence |
| Public narrative / social buzz | Attention and narrative only | Unique authors, independent reports, velocity, source mix | No direct score effect by default |
| Confirmed emotional/context event | Potential preparation or role disruption | Observable minutes/rotation/performance changes, if any | No effect unless measurable |

## 4. Example: estimating the impact of an absence

Do not use a fixed rule such as "star absent = minus 4 points."

For the affected team, estimate:
1. Baseline expected player minutes and probability of availability.
2. Replacement minutes by player and lineup.
3. Replacement performance in comparable roles, with sample-size shrinkage.
4. Team offensive and defensive efficiency with relevant lineups.
5. Teammate interaction effects and opponent matchup.
6. Pace / possessions changes.
7. Uncertainty from lineup confirmation and limited samples.

At a high level, a team points estimate can be decomposed as:

`Expected Team Points = Expected Possessions × Expected Points per Possession`

An absence can change both terms. The game total also depends on the opponent's response and defensive matchups. LUNA should output a distribution or interval when enough data exists, not just a point estimate.

## 5. Candidate quantitative approaches

Use a staged hierarchy:
- Descriptive before predictive: compare minutes, roles, pace and efficiency before estimating impact.
- Matched-context analysis: compare games with similar availability, rest, opponent strength and lineup conditions.
- Player/team on-off analysis: useful descriptive evidence, but confounded by teammate and opponent quality.
- Regularized regression / hierarchical models: estimate player, lineup and context effects while shrinking noisy small samples.
- Difference-in-differences or event studies: only when a defensible comparison group and assumptions exist.
- Out-of-sample testing: all impact estimates must be evaluated on future/unseen games.

Never label simple correlation as causal impact. Control for opponent strength, teammate availability, home/away, rest, pace, role, sample size and season/coach changes where data permits.

## 6. Social signal firewall

Social-media signals may help LUNA discover a topic or measure public attention. They do not directly alter expected points.

A social signal can become basketball-relevant only if it leads to a verified event or a repeatable, validated mechanism. Examples:
- A reporter's post links to an official lineup change → verify the lineup change, then assess minutes/roles.
- Fan discussion says a player is unhappy → record as public narrative only; no player-state inference.
- Many accounts repeat an injury rumor → cluster the copies; do not count them as independent confirmation.
- A coach publicly confirms a minutes restriction → verify attribution and measure the resulting expected minutes.

## 7. Output contract for a future influence estimate

Each estimate should contain:
- signal_id(s) and evidence references
- affected entity and game
- mechanism hypothesis
- intermediate variables and their data sources
- comparison window / baseline
- method and model version
- estimated direction and magnitude, if estimable
- uncertainty interval / confidence calibration
- confounders and limitations
- validation status: exploratory, backtested, or prospective-tested

No estimated point adjustment should be emitted when evidence or sample size is inadequate. Return "not estimable" instead.

## 8. LUNA 0.2 boundary

LUNA 0.2 defines the bridge and the research plan. It does not yet apply live adjustments to JUPITER, produce betting picks, or claim causal effects that have not been validated.
