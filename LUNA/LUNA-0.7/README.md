# LUNA 0.7 — Validation, Filtering & Uncertainty

**Status:** First technical implementation package for the handoff boundary.  
**Boundary:** Validates and classifies packages; does not connect to JUPITER or modify its predictions.

## Deliverables
- `partner-sync-brief.md`: full partner synchronization brief, including exact current 0.6 schema, example package, all 17 catalog mappings, and repository tree.
- `validate_handoff.py`: Draft 2020-12 JSON Schema validation plus semantic checks for cutoff, UTC, cross-references, duplicate IDs, expiry, provisional evidence and not-estimable consistency.
- `impact-matrix.csv`: initial filtering classification for the 17 mappings and a missing usage-rate candidate.
- `conflict-resolution.md`: evidence ordering, conflict states and exact not-estimable representation.

## Install and run
```bash
python -m pip install -r LUNA/LUNA-0.7/requirements.txt
python LUNA/LUNA-0.7/validate_handoff.py
```

The validator defaults to the 0.6 schema and illustrative package. It returns non-zero on schema or semantic errors. `ready_with_warnings` can pass validation but prints a warning; `not_ready` is blocked.

## Impact policy
Prioritize expected minutes, replacement allocation, pace, ORtg and DRtg as core intermediate/feature families. Keep shot profile, turnovers, rebounding and free-throw rate as explanatory components. Treat rest, schedule density, workload and lineup continuity as context/proxy variables requiring incremental out-of-sample validation. Social attention and report counts are excluded from numeric game features. Coaching/tactical text remains qualitative until encoded and tested.

**Important omission:** Usage Rate is not one of the 17 existing mappings. Add it as a candidate mapping only after defining a consistent source, denominator, sample window and role-specific estimation procedure.

## Non-negotiable
No arbitrary coefficients, no point adjustments, no confidence-as-probability, no conflict averaging, and no JUPITER integration in this phase.
