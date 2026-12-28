# LUNA 0.6 — JUPITER Handoff Preparation

**Status:** Interface and handoff preparation specification  
**Boundary:** No live connection, no JUPITER reads/writes, no model adjustment  
**Purpose:** Prepare LUNA's contextual intelligence so a future JUPITER integration can consume it safely, consistently and transparently.

## Mission

LUNA 0.6 is the packing and interface-design release. LUNA has already defined how to discover, collect, qualify and analyse contextual information, and how to map it to measurable basketball mechanisms. This release organizes those outputs into a stable, versioned handoff language.

The goal is not to send everything LUNA sees. The goal is to send the smallest complete, relevant and auditable representation of what matters for a specific game and decision time.

## Deliverables

- `handoff-contract.md`: the conceptual contract between LUNA and a future consumer.
- `handoff-schema.json`: machine-readable envelope for a game-specific LUNA package.
- `translation-catalog.csv`: controlled mapping from LUNA concepts to consumer-neutral basketball variables.
- `readiness-and-validation.md`: acceptance tests, quality gates, replay and compatibility rules.
- `example-game-context-package.json`: illustrative game-scoped package showing provenance, uncertainty and a `not_estimable` influence.

## Handoff principles

1. **Consumer-neutral first:** the contract describes basketball meaning, not JUPITER internals.
2. **Game-scoped:** every package identifies one game, both teams and a precise information cutoff.
3. **Time-safe:** facts, estimates and validity windows retain their original timestamps.
4. **Evidence-preserving:** every claim links to source events and qualified signals.
5. **Uncertainty-preserving:** ranges, confidence, coverage and missingness travel with the estimate.
6. **No silent adjustment:** LUNA reports contextual estimates; it does not add/subtract points or rewrite a projection.
7. **No double counting:** overlapping effects are grouped and declared.
8. **Fail closed:** invalid, stale, conflicting or unsupported items are excluded or explicitly marked.
9. **Versioned:** schema and mapping changes are explicit and backward compatibility is tested.
10. **Independent:** JUPITER is not accessed or modified in 0.6.

## Package flow

`source events → normalized events → qualified signals → influence estimates → game handoff package`

The handoff package contains both a concise summary for efficient consumption and the underlying structured records needed for audit and replay.

## What 0.6 does not claim

- It does not deploy collectors or establish API credentials.
- It does not create a live feed or push messages to JUPITER.
- It does not calibrate new coefficients or validate score impacts.
- It does not make picks, market comparisons or betting recommendations.
- It does not guarantee that every contextual signal is measurable.

## Completion definition

LUNA 0.6 is complete when the contract, schema, translation catalog and validation rules are coherent; sample packages validate; cutoff, provenance, uncertainty and no-estimate states are preserved; and the package can be replayed deterministically without requiring knowledge of JUPITER's internal implementation.

**The rocket is being prepared. It has not launched.**
