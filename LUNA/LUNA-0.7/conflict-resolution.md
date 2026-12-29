# LUNA 0.7 — Conflict Resolution & Uncertainty Policy

## 1. Non-negotiable rule

Do not average contradictory categorical facts into a fictitious middle state. For example, "available" and "out" do not average to "questionable". Resolve by authority and time where justified; otherwise preserve the conflict and block the affected influence.

## 2. Resolution sequence

1. **Normalize the proposition:** same player/team, same game, same status/variable, same effective time window.
2. **Cluster the underlying event:** reposts and articles repeating one original report count as one reporting origin.
3. **Apply validity:** discard expired items from the current state, but retain them in audit history. Do not use information published or observed after the package cutoff.
4. **Rank authority:** official NBA/team/league report; direct attributable team/player/coach statement; established named reporting; reputable data provider for its measured domain; secondary source; unverified lead. A source must be authoritative for the specific claim (a stats provider is not automatically authoritative for injury status).
5. **Rank directness:** primary document/statement beats paraphrase; a named reporter with direct sourcing beats an unattributed aggregator.
6. **Rank freshness:** among sources of comparable authority and directness, the most recent valid statement can supersede an older one.
7. **Check independence:** count genuinely independent reporting origins, not the number of URLs, reposts or syndications.
8. **Decide:** authoritative, current and uncontradicted evidence may qualify; comparable credible contradictions remain unresolved.

## 3. Outcome states

- `resolved`: one claim is supported by clearly stronger, current evidence. Preserve losing claims as superseded/conflicting evidence.
- `mixed`: credible evidence supports materially different states or directions.
- `unknown`: evidence is insufficient, stale, non-independent or not comparable.
- `not_ready`: the unresolved conflict concerns a critical field required for a safe package (e.g. game identity or a key player's current availability when the proposed influence depends on it).
- `ready_with_warnings`: conflict is non-critical or the package remains useful with the disputed influence explicitly excluded.

## 4. How to weight evidence

Use a **lexicographic evidence rank**, not a fabricated numerical average:

`(authority, directness, freshness, independent corroboration)`

The tuple is an ordering aid. It is not a probability and does not authorize multiplying arbitrary source weights. A newer official injury report can supersede an older official report; five reposts of an old report cannot outweigh a new official status.

If two sources have comparable rank and disagree, do not choose the one with the more convenient prediction. Mark the claim `mixed` or `unknown`, preserve both source references, lower evidence quality, and do not emit a directional numerical influence.

A future Bayesian/log-odds fusion may be considered only after source-class reliability and dependence are calibrated on historical adjudicated claims. The current `confidence` fields are evidence-quality assessments, not calibrated probabilities; they must not be inserted as Bayesian priors or likelihoods.

## 5. Influence blocking rule

An influence may be `estimable` only if:
- its linked signals are verified/qualified, not provisional;
- the underlying proposition is resolved enough for the mechanism;
- no material conflict remains unresolved;
- the mechanism and variable definition are explicit;
- the estimate has a defensible sample/method and uncertainty representation.

Otherwise:
- use `descriptive_only` if the context can be safely described but no quantitative mechanism is established; or
- use `not_estimable` if a specific mechanism is hypothesized but cannot be quantified.

## 6. Exact not-estimable representation in the current 0.6 influence object

Required semantic form (the enclosing object must also contain `influence_id`, `mechanism`, `target_variable`, `linked_signal_ids`, `status`, `direction`, `uncertainty`, and `validation_maturity`):

```json
{
  "status": "not_estimable",
  "direction": "unknown",
  "estimate": null,
  "lower_bound": null,
  "upper_bound": null,
  "distribution_ref": null,
  "uncertainty": "unquantified",
  "not_estimable_reason": "Two credible sources disagree on current player availability; expected minutes and replacement allocation cannot be estimated safely.",
  "method": "Not estimated: unresolved source conflict; awaiting authoritative confirmation."
}
```

Schema details:
- `estimate`, `lower_bound`, `upper_bound`, `distribution_ref` are nullable/optional in 0.6 JSON Schema; LUNA 0.7 semantic validation makes them null/absent for `not_estimable`.
- `not_estimable_reason` is nullable/optional structurally; LUNA 0.7 requires a non-empty explanation.
- `uncertainty="unquantified"` is appropriate when no defensible interval can be calculated.
- `direction="unknown"` is used when even the sign is unclear; `mixed` is allowed if the mechanism direction genuinely differs by scenario.
- Never encode zero as a substitute for unknown. Zero means measured no effect; null plus a reason means not estimable.
