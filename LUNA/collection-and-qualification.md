# LUNA 1.1 and 1.2 — Collection & Qualification Protocol

## Part I — LUNA 1.1: Collection

### 1. Collection objective
Capture potentially relevant, attributable, time-stamped observations without prematurely interpreting them. The collection register is a record of evidence, not a prediction.

### 2. Minimum collection record
For each observation, record:
- What was observed, in neutral language.
- Who or what the observation concerns (game, team, player).
- Source name and source class.
- Source URL or stable reference.
- Publication time, if available.
- Time collected (UTC).
- Relevant game date and timezone.
- Whether the source is primary or secondary.
- Verification state and any conflicting reports.
- Original wording or a faithful short excerpt where permitted.

### 3. Collection checklist by module

| Module | Collection targets | Important caveat |
|---|---|---|
| Player Condition | Official injury report, availability, confirmed restrictions, recent minutes and role | Do not diagnose or infer private health details |
| Team Dynamics | Starting lineup, rotation, role changes, team trends | Do not equate results with morale |
| Physical Rhythm | Rest days, back-to-back, travel and schedule density | Workload exposure is not proof of fatigue |
| Human Intelligence | Attributed coach/player statements, documented events | No anonymous rumor as fact |
| Game Environment | Venue, home/away, schedule, coaching/tactical changes | No assumed motivation |
| Trend Detection | Recent pace, ratings, minutes, shot profile | Always specify window and baseline |

### 4. Freshness policy
Freshness depends on the information type:
- Availability, injury designation, starting lineup: re-check close to tip-off and whenever an official update appears.
- Coach/player statements: preserve publication time; do not present old comments as current.
- Schedule and venue: verify against official schedule data; update only if changed.
- Statistical trends: state the exact sample window and data-through date.
- Travel and rest: derive only from a verified schedule and known prior game location.

Every observation must carry a collected-at timestamp. If freshness cannot be established, mark it stale or unknown.

### 5. Conflicts and duplicates
- Keep competing claims as separate evidence records.
- Prefer the most authoritative and most recent source, but preserve the conflict.
- Never count multiple articles repeating one original report as independent corroboration.
- Link observations that refer to the same underlying event.
- If a conflict affects player availability or another high-impact item, mark the signal unresolved until reliable confirmation.

### 6. Missing information
Use explicit values such as `unknown`, `not_reported`, or `not_applicable`. Never infer a negative from silence. “No report found” is not equivalent to “player is healthy” or “no issue exists.”

## Part II — LUNA 1.2: Qualification

### 7. Qualification sequence
1. Confirm that the observation concerns the specified game, team, or player.
2. Check source authority, attribution, publication time, and collection time.
3. Confirm that the claim is supported by the cited evidence.
4. Check for newer updates, conflicts, and duplicate reporting.
5. Assign one primary module and relevant tags.
6. Describe the signal neutrally.
7. Assign direction only when evidence supports it.
8. Rate confidence, relevance, and uncertainty using the rubric below.
9. Set a validity window and lifecycle status.
10. Record the rationale and reviewer.

### 8. Direction convention
Direction is relative to the named scope and the specific contextual variable, never an implied prediction of the game winner:
- `increase`: evidence indicates an increase in the named variable.
- `decrease`: evidence indicates a decrease in the named variable.
- `mixed`: credible evidence points in more than one direction.
- `neutral`: no defensible directional implication.
- `unknown`: insufficient evidence.

For example, a confirmed absence may indicate a decrease in a player's expected availability, but its effect on a team's total scoring is not automatically known. Do not convert this into points.

### 9. Ordinal rating rubric

**Evidence confidence (0–10):**
- 0–2: unsupported, anonymous, unclear, or contradicted.
- 3–4: weak secondary evidence or incomplete attribution.
- 5–6: credible source, but limited corroboration or some ambiguity.
- 7–8: strong attributable reporting or authoritative source.
- 9–10: direct official confirmation or multiple genuinely independent high-quality sources.

**Potential relevance (0–10):**
- 0–2: peripheral; unlikely to matter to the game context.
- 3–4: minor contextual relevance.
- 5–6: plausible relevance to a player, rotation, team, or schedule condition.
- 7–8: material and specific contextual change.
- 9–10: major confirmed change with direct relevance to the game.

**Uncertainty (0–10):**
- 0–2: scope and facts are clear.
- 3–4: minor unknowns remain.
- 5–6: meaningful ambiguity, timing issue, or incomplete context.
- 7–8: substantial conflict or uncertain applicability.
- 9–10: mostly speculative or too unclear to qualify.

These are ordinal review scales, not calibrated probabilities. Do not calculate a composite score in LUNA 0.1.

### 10. Qualification outcomes
- `qualified`: evidence is adequate and the signal can be described responsibly.
- `provisional`: potentially relevant but needs confirmation; keep out of any future decision interface until resolved.
- `rejected`: unsupported, stale, irrelevant, duplicate without added evidence, or not safely interpretable.
- `superseded`: replaced by a newer or corrected signal.
- `expired`: validity period has ended.

### 11. Reviewer notes
A qualification note must answer:
- What exactly is known?
- What is not known?
- Why is the source credible (or not)?
- What scope does the signal apply to?
- When does this information stop being reliable?
- What would change this assessment?

## Part III — Output contract

The qualified signal register must be machine-readable and conform to `signal-schema.json`. Preserve source provenance and timestamps. A future consumer must be able to distinguish fact from observation and hypothesis without reading between the lines.

## Explicit exclusions in 0.1
No live automated scraping, no injury prediction, no sentiment inference, no score or total adjustment, no betting recommendation, and no JUPITER data exchange.
