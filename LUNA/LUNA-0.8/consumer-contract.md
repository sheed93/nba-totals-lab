# LUNA 0.8 — Downstream Consumer Contract (Shadow Proposal)

## 1. Status and scope

This is a **proposal for the future JUPITER consumer boundary**, backed by a working local serializer and output JSON Schema. It is not a claim that the real JUPITER runtime has this interface.

Repository inspection found the VÉNUS/Neptune browser application and Python quantitative pipeline, but no documented JUPITER package, runtime entry point, feature schema, or ingestion API in this repository. The real JUPITER contract must be obtained before mapping this envelope to its internal model.

The 0.8 adapter is therefore intentionally:
- local-file only;
- deterministic;
- schema-validated on both sides;
- network-disabled;
- prediction-write-disabled;
- safe to replay;
- explicit about rejected and unresolved information.

## 2. Proposed message flow

```text
LUNA 0.6 Game Context Package
          |
          v
LUNA 0.7 strict input validator
          |
          v
LUNA 0.8 mapping + maturity policy
          |
          +----> descriptive_influences
          |
          +----> unresolved_influences (null, never zero)
          |
          +----> excluded_influences (reason-coded)
          |
          +----> feature_candidates (shadow tiers only)
          |
          v
JUPITER shadow envelope
          |
          v
Local JSON file / review / replay
          |
          X  No production model write
```

## 3. Envelope identity and idempotency

- `envelope_version`: version of the downstream envelope contract.
- `envelope_id`: package ID + revision + first 12 hex characters of canonical payload SHA-256.
- `payload_sha256`: SHA-256 of canonicalized original Game Context Package.
- `package_reference`: immutable package ID/revision, schema/mapping versions and information cutoff.

A future transport should use `envelope_id` as an idempotency key. Re-delivery of the same ID must not create a second downstream application. A changed package revision or payload hash creates a distinct envelope. Historical envelopes must never be overwritten.

## 4. Feature admission policy

An influence is eligible for `feature_candidates` only when all of these conditions hold:

1. Input package passes LUNA 0.7 schema and semantic validation.
2. Package status is `ready` or `ready_with_warnings`; `not_ready` is blocked.
3. Schema version and mapping version are explicitly allowlisted.
4. Influence status is `estimable`.
5. Target variable is explicitly allowlisted and not descriptive/discovery-only.
6. Target unit exactly matches the versioned target-unit dictionary.
7. Scope is explicit (team, player or lineup).
8. Estimation method and baseline window are non-empty.
9. Uncertainty is not `unquantified`.
10. Validation maturity is at least `retrospective_tested`.
11. Numeric values respect any declared unit constraints.

Maturity tiers are not interchangeable:
- `retrospective_tested` → `research_only`
- `prospective_shadow_tested` → `shadow_only`
- `eligible_for_integration_design` → `integration_design_only`

None of these tiers authorizes production changes.

## 5. Non-numeric and unresolved records

- `descriptive_only` remains in `descriptive_influences`; it is never converted to a scalar.
- `not_estimable` remains in `unresolved_influences`, with null numeric value, reason and `DO_NOT_IMPUTE_ZERO`.
- Unapproved target, unit mismatch, missing scope, missing method, missing baseline, unquantified uncertainty or insufficient maturity goes to `excluded_influences` with a reason code.
- Social attention and independent source count are evidence/discovery metadata, not basketball feature values.
- A vector-valued target such as shot profile cannot be forced into a scalar field. It requires a future typed vector contract.

## 6. Overlap and dependencies

The adapter preserves `overlap_group_id`. If two or more candidate influences share an overlap group, the envelope emits an `overlap_warnings` record. The consumer must not sum or independently apply those effects without a separately validated dependency/aggregation model.

The adapter does not attempt to infer causal independence from feature names.

## 7. Future transport protocol (not implemented)

A later release may evaluate a local watched folder, authenticated HTTP endpoint or message queue. The protocol should include:
- authenticated producer identity and least-privilege credentials;
- schema and mapping version negotiation;
- idempotency by envelope ID;
- immutable receipt log;
- acknowledgements such as `accepted_shadow`, `rejected_schema`, `quarantined_policy`, `duplicate`;
- bounded retries with backoff and dead-letter handling;
- replay by package ID/revision;
- monitoring of lag, rejection rate, missingness and schema drift;
- explicit kill switch and rollback;
- no automatic fallback from missing/null to zero.

No credentials, URL, queue or network client are included in 0.8.

## 8. Required real JUPITER information before integration

The partner team must provide:
1. JUPITER model/version identifier and runtime entry point.
2. Exact input schema or typed function signature.
3. Existing feature names, units, scope and missing-value semantics.
4. Whether JUPITER expects raw context, normalized features, distributions, or already estimated effects.
5. Baseline model output and immutable prediction-run identifier.
6. Supported shadow-run mechanism that cannot write to production.
7. Historical cutoff/replay rules and model evaluation protocol.

Until these are known, do not invent a mapping from LUNA target variables to JUPITER internals.

## 9. Acceptance gate for live integration design

A future integration proposal may proceed only after:
- the actual JUPITER contract is available and reviewed;
- every mapped feature has exact unit and missingness semantics;
- no feature leaks post-cutoff information;
- no overlap is double-counted;
- LUNA-off vs LUNA-shadow comparisons are run chronologically;
- incremental performance is measured with appropriate uncertainty and calibration;
- rollback and monitoring are documented;
- human approval is recorded against the exact candidate version/hash.

**Decision:** LUNA 0.8 can generate and validate a shadow envelope. It cannot yet claim JUPITER ingestion or predictive improvement.
