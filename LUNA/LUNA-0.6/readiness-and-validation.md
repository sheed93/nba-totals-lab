# LUNA 0.6 — Readiness, Validation & Acceptance

## Objective

Prove that LUNA can package contextual intelligence in a consistent, time-safe and auditable format. This is contract validation, not proof that contextual features improve NBA forecasts.

## 1. Structural validation

For every package:
- validate against the exact JSON Schema version;
- reject missing required identifiers and unknown enum values;
- validate UTC timestamps and ensure the cutoff is not later than package creation;
- ensure home and away teams differ;
- ensure every influence references existing signal IDs;
- ensure every signal has at least one provenance reference;
- ensure estimate bounds are coherent and use the declared natural unit;
- ensure `not_estimable` records explain why no estimate is provided.

## 2. Temporal validation

- Replay only evidence available at or before `information_cutoff_utc`.
- Verify that later updates do not mutate earlier package revisions.
- Verify expiry and supersession behavior.
- Test a late injury-status change: earlier snapshot stays unchanged; later revision includes the new evidence.
- Test missing source publication time without fabricating one.

## 3. Evidence and uncertainty validation

- Verify that facts, observations, inferences and hypotheses remain distinct.
- Verify that social attention metrics remain discovery-only.
- Verify that conflicting credible reports lower readiness or create a visible warning.
- Verify that low-quality or unverified claims cannot silently enter a ready package.
- Verify that uncertainty, sample limitations and coverage gaps survive serialization.
- Verify that no signal is treated as absent merely because no source was found.

## 4. Mapping validation

For every catalog mapping:
- source concept and target variable are explicit;
- units and scope are declared;
- time window and minimum evidence requirements are defined;
- descriptive-only and discovery-only variables cannot be consumed as quantitative effects;
- unsupported or unvalidated effects remain descriptive or `not_estimable`;
- correlated/overlapping influences carry an overlap group or dependency note.

## 5. Determinism and replay

Given the same raw event set, qualification decisions, mapping version and cutoff, the package builder should produce semantically identical output. Generated IDs may be deterministic or stable across replay; if random IDs are used, content equivalence must still be testable.

Store the package ID, revision, schema version, mapping version and source-event references used by every downstream experiment.

## 6. Compatibility policy

- Patch version: clarification or non-breaking correction.
- Minor version: additive optional fields or catalog additions; consumers must ignore unknown optional fields.
- Major version: breaking field, semantic or enum changes; explicit migration required.
- Never repurpose an existing field or unit without a version change.
- Keep old schemas and mapping catalogs available for historical replay.

## 7. Acceptance test matrix

| Test | Expected result |
|---|---|
| Valid complete package | Schema-valid; status ready |
| Valid package with missing noncritical module | ready_with_warnings and explicit gap |
| Critical identity missing | not_ready |
| Source timestamp after cutoff | excluded with POST_CUTOFF |
| Stale availability status | warning or exclusion, never current fact |
| Conflicting official/credible reports | conflict surfaced; no silent resolution |
| Duplicate reports of same event | one deduplicated signal with provenance cluster |
| Social trend spike only | discovery-only signal; no basketball influence estimate |
| Unvalidated mechanism | descriptive_only or not_estimable |
| Influence references unknown signal | package rejected |
| Overlapping effects | shared overlap group; consumer warning |
| Replay of historical cutoff | same information state, no future leakage |
| Unknown major schema version | consumer rejects package |
| Unknown optional field in compatible minor version | consumer safely ignores it |

## 8. Readiness gates

LUNA 0.6 is accepted as a design release when:
1. Contract and schema agree field-for-field.
2. Translation catalog units and eligibility rules are explicit.
3. Example packages pass structural and semantic validation.
4. Temporal replay and immutability rules are testable.
5. No JUPITER dependency exists in the package builder.
6. The status clearly states that this is a specification, not a live integration.

Before any future live handoff, require a separate integration authorization, a consumer-side interface specification, operational security review, monitoring, rollback plan, and shadow-mode validation.

## 9. What passing 0.6 proves — and does not prove

Passing 0.6 proves that LUNA's information can be represented and transported conceptually in a disciplined contract. It does not prove that any contextual variable improves prediction, that estimated effects are calibrated, or that JUPITER should apply them. Those require independent retrospective and prospective validation before integration.
