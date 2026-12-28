# LUNA 0.6 — Handoff Contract

## 1. Purpose and boundary

This document defines the package LUNA may eventually provide to a downstream mathematical engine. It is consumer-neutral: no assumptions are made about JUPITER's internal model, feature names, equations, storage or runtime.

LUNA 0.6 prepares the contract only. No endpoint, queue, shared database, API credential, scheduled job or live connection is created here.

## 2. Unit of exchange

The atomic exchange unit is a **Game Context Package (GCP)**:
- one NBA game;
- one home team and one away team;
- one explicit information cutoff;
- one package version and schema version;
- a set of qualified contextual signals and influence estimates relevant to that game.

A package is a time-stamped snapshot, not a timeless truth. A later update creates a new package revision; it must not silently overwrite the historical snapshot.

## 3. Required envelope

Every package must identify:
- `package_id`: globally unique immutable identifier;
- `package_revision`: monotonically increasing revision for the same game/cutoff lineage;
- `schema_version` and `mapping_version`;
- `created_at_utc`, `information_cutoff_utc`;
- `game_id`, scheduled start time, home and away team identifiers;
- `status`: `ready`, `ready_with_warnings`, or `not_ready`;
- `coverage`: modules assessed, modules with usable evidence, known gaps;
- `summary`: short human-readable description with no unsupported conclusions;
- `signals`: qualified evidence-derived context;
- `influences`: estimated mechanisms and downstream basketball variables;
- `quality`: freshness, evidence quality, uncertainty and validation maturity;
- `exclusions`: relevant items withheld and reason codes.

## 4. Information classes

Keep these classes separate:
1. **Fact:** attributable, verifiable event or official designation.
2. **Observation:** measured or reported state, with method and time window.
3. **Inference:** interpretation derived from facts/observations, with rationale.
4. **Hypothesis:** plausible mechanism not yet sufficiently established; never silently promoted to fact.

Social attention, sentiment or topic velocity is a discovery/context indicator only. It must not directly become player motivation, locker-room chemistry, injury status or a scoring adjustment.

## 5. Signal record

Each included signal carries:
- stable signal ID and primary LUNA module;
- subject/team/player identifiers where applicable;
- signal type and information class;
- direction where meaningful (`increase`, `decrease`, `neutral`, `mixed`, `unknown`);
- concise claim and factual basis;
- observed/published/recorded timestamps;
- valid-from and valid-until where known;
- source-event references and source quality;
- qualification status, confidence and uncertainty;
- deduplication cluster and supersession links.

A signal without traceable provenance is not eligible for a ready package.

## 6. Influence record

An influence is not a direct point adjustment. It describes a defensible chain:

`contextual event → basketball mechanism → measurable variable → estimate`

Each influence must specify:
- mechanism ID and affected team/player/lineup scope;
- linked signal IDs;
- target variable from the translation catalog;
- direction and estimate in the variable's natural unit, if estimable;
- interval or distribution where available;
- baseline/comparison window and method;
- uncertainty, evidence confidence and validation maturity;
- overlap group / dependency notes;
- explicit `not_estimable` status and reason when a numerical estimate is not justified.

Do not convert minutes, pace, efficiency or role changes into points inside LUNA unless a separately validated model explicitly owns that conversion. In 0.6, no such conversion is authorized.

## 7. Time and freshness rules

- Store timestamps in UTC using ISO 8601.
- Preserve source publication time separately from LUNA observation and processing time.
- The package cutoff is a hard information boundary: no source item published or observed after the cutoff may influence that snapshot.
- Validity is signal-specific. Injury/availability status can change quickly; schedule facts are comparatively stable.
- Expired or superseded signals remain in the audit history but are not presented as current.
- If source time is unknown, mark it unknown; do not infer precision.

## 8. Readiness states

- `ready`: required identifiers, cutoff, provenance and schema checks pass; no material unresolved conflict.
- `ready_with_warnings`: usable package, but one or more coverage/freshness/conflict warnings must be visible to the consumer.
- `not_ready`: identity, cutoff, provenance or integrity checks fail, or a critical uncertainty makes the package unsafe to consume.

A consumer must never interpret `not_ready` as a neutral context package.

## 9. Missingness and exclusions

Use explicit reason codes such as:
- `SOURCE_UNAVAILABLE`
- `NO_RELIABLE_EVIDENCE`
- `STALE_SIGNAL`
- `CONFLICT_UNRESOLVED`
- `OUTSIDE_GAME_SCOPE`
- `POST_CUTOFF`
- `DUPLICATE_CLUSTER_MEMBER`
- `MECHANISM_UNVALIDATED`
- `INSUFFICIENT_SAMPLE`
- `NOT_ESTIMABLE`

Absence of a signal is not proof that the corresponding condition is absent.

## 10. Consumer obligations (future integration)

Any future consumer should:
- validate schema and versions before parsing;
- respect package status and cutoff;
- preserve uncertainty and evidence references;
- avoid counting overlapping influence records twice;
- ignore unknown optional fields safely;
- reject unknown major schema versions;
- log package ID/revision used for each downstream run.

## 11. Explicit non-goals

No JUPITER-specific feature mapping, coefficient, formula, score/total adjustment, market interpretation, bet selection, or live transport is part of this contract. Those require separate authorization and a later integration design.
