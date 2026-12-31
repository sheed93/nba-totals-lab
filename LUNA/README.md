# LUNA — Living Intelligence Satellite

**Status:** Progressive specification and engineering releases 0.1–0.8  
**Current stage:** LUNA 1.0 (`LUNA-1.0/`) — measured effect of announced absences, part of VENUS 2.0 since 2026-12-31. Releases 0.1 to 0.8 below are the original specifications.  
**Production integration:** LUNA 1.0 only, inside VENUS 2.0.

## Mission

LUNA observes the real-world conditions surrounding NBA games and turns verified context into structured, auditable signals. Its purpose is to describe influences that may matter to a game, not to replace statistical modelling or manufacture certainty.

The Moon/Earth metaphor is intentional: contextual forces can influence a system without becoming the system itself. In the NBA Totals Lab, LUNA is the contextual satellite. JUPITER remains a separate mathematical system until a later, explicitly versioned integration.

## Principles

1. **Evidence before interpretation.** Preserve what was observed and where it came from before assigning meaning.
2. **No invented precision.** Do not assign a numerical impact on a projected total in LUNA 0.1.
3. **Separate fact, observation, and hypothesis.** Confirmed information must never be blended with inference or rumor.
4. **Time matters.** Every signal has an observation time, a source publication time when available, and a validity window.
5. **Uncertainty is data.** Missing, conflicting, stale, or weak evidence lowers confidence; it is not silently filled in.
6. **Avoid double counting.** Related reports about the same underlying event should be grouped and identified.
7. **Traceability.** Every qualified signal must be auditable back to its source.
8. **Independent first.** LUNA 0.1 does not read, modify, or depend on JUPITER outputs.

## LUNA 0.1 — Foundation Architecture

### LUNA 1.0 — Architecture
Defines the domain model, six observation modules, lifecycle, evidence rules, quality controls, and boundaries.

### LUNA 1.1 — Collection
Defines what to collect, from which source classes, at what freshness, and how to record missing or conflicting information. Collection is a specification in this release; automated live ingestion is not yet enabled.

### LUNA 1.2 — Qualification
Defines how raw observations become qualified signals with direction, confidence, impact relevance, uncertainty, and an evidence trail. Qualification is descriptive and ordinal only; it does not calculate point adjustments or betting probabilities.

## Six observation modules

| Module | What it observes |
|---|---|
| Player Condition | Availability, injury status, minutes load, workload, return restrictions, observable form |
| Team Dynamics | Rotation continuity, lineup changes, team-level recent trends, role changes |
| Physical Rhythm | Rest days, back-to-backs, travel sequence, schedule density |
| Human Intelligence | Attributed coach/player statements, documented disputes, verified contextual comments |
| Game Environment | Home/away, venue context, competition situation, coaching and tactical changes |
| Trend Detection | Recent changes in pace, efficiency, shot profile, minutes and other measurable team/player trends |

Each signal belongs to one primary module and may carry secondary tags. Avoid duplicate signals for the same underlying fact.

## Signal lifecycle

`DISCOVERED → RECORDED → VERIFIED → QUALIFIED → EXPIRED / SUPERSEDED`

A signal may be rejected at any stage. Rejected items remain auditable with a reason; they must not enter qualified outputs.

## What LUNA 0.1 does not do

- It does not connect to JUPITER.
- It does not alter a projected score, total, pace, rating, probability, or market line.
- It does not issue picks or recommend bets.
- It does not infer private medical or psychological states.
- It does not treat social-media chatter or anonymous claims as established facts.
- It does not claim that a player is fatigued, injured, motivated, or in conflict without suitable evidence.

## Completion criteria

LUNA 0.1 is considered founded when:
- The architecture and module boundaries are documented.
- The signal data contract is defined and machine-readable.
- The collection and source-quality protocol is documented.
- The qualification rubric and lifecycle are documented.
- The independence boundary from JUPITER is explicit.

## Next version boundary

LUNA 0.2 expands source intelligence and influence mapping. Collection tooling, historical testing, handoff contracts and downstream transmission are developed in separately versioned releases.


## LUNA 0.2 — Source Intelligence & Influence Mapping

**Status:** Research and design specification. No automated source ingestion and no JUPITER integration are enabled by this release.

LUNA 0.2 defines the bridge between public real-world context and measurable basketball variables.

### Deliverables
- `LUNA-0.2/source-registry.md`: source tiers, media/social source map, platform access constraints, social-trend measurement and provenance requirements.
- `LUNA-0.2/influence-mapping.md`: LUNA Influence Mapping (LIM), event-to-mechanism-to-variable chain, candidate quantitative methods and social-signal firewall.
- `LUNA-0.2/validation-and-measurement.md`: evidence quality, mechanism validation, out-of-sample testing, leakage controls and promotion gates.

### Core rule
A public narrative is not automatically a basketball effect. Social signals can identify attention or lead to a verifiable event; only evidence-backed mechanisms that demonstrate out-of-sample value may eventually influence a mathematical projection.

### Initial pilot
Start with player availability and its measurable consequences for minutes, roles, lineups, pace, offensive efficiency and defensive efficiency. Expand to softer contextual signals only after the measurement process is reliable.

### Version boundary
LUNA 0.2 defines the source ecosystem and quantitative bridge. Automated live collection, numerical score/total adjustments, and communication with JUPITER remain future work and require separate validation.


## LUNA 0.3 — Collection Pipeline
Defines source adapters, ingestion gates, immutable raw event storage, normalization, deduplication, relevance filtering, human review, operational metrics, resilience and governance. Includes `LUNA-0.3/normalized-event-schema.json`.

## LUNA 0.4 — Historical Testing
Defines immutable pre-game snapshots, chronological replay, availability pilot, baseline comparisons, leakage controls, evaluation metrics and promotion gates. Includes an initial feature registry in `LUNA-0.4/feature-registry.csv`.

## LUNA 0.5 — Quantitative Influence Engine
Defines how qualified evidence can be mapped to basketball mechanisms and measured variables, with uncertainty and explicit no-estimate conditions. Includes `LUNA-0.5/influence-output-schema.json` and a deliberately non-numeric example record.

## LUNA 0.1–0.5 completion boundary
These releases establish architecture, source strategy, implementation specifications, schemas, testing protocol and influence-output contracts. They do **not** mean that production API credentials are connected, live ingestion is running, historical backtests have been executed, or numerical effects have been validated. Those are separate engineering and research tasks.

## External platform references reviewed
- X API overview: https://docs.x.com/x-api/introduction
- X API search: https://docs.x.com/x-api/posts/search/introduction
- X API current pricing: https://docs.x.com/x-api/getting-started/pricing
- Bluesky Jetstream: https://bsky.network/docs/jetstream/
- Bluesky protocol services: https://bsky.network/docs/protocol-services/
- Reddit Data API terms: https://redditinc.com/policies/data-api-terms

Platform access, pricing, retention and commercial-use conditions can change. Re-check them immediately before implementation. In particular, X uses pay-per-use pricing; Bluesky Jetstream offers public filtered streams; Reddit automated commercial ingestion requires a separate permission/terms review. No platform scraping or access-control circumvention is permitted.


## LUNA 0.6 — JUPITER Handoff Preparation

**Status:** Interface preparation specification. No live connection or JUPITER dependency is enabled.

LUNA 0.6 is the packing phase before any journey toward JUPITER. It defines how game-specific contextual intelligence is assembled into a consumer-neutral, versioned Game Context Package (GCP), preserving provenance, cutoff time, uncertainty, coverage, validation maturity and explicit exclusions.

### Deliverables
- `LUNA-0.6/handoff-contract.md`: exchange unit, required envelope, signal/influence records, time rules, readiness states and future consumer obligations.
- `LUNA-0.6/handoff-schema.json`: machine-readable package schema.
- `LUNA-0.6/translation-catalog.csv`: controlled mapping from contextual concepts to measurable basketball variables and their units/eligibility.
- `LUNA-0.6/readiness-and-validation.md`: structural, temporal, evidence, mapping, replay and compatibility acceptance tests.

### Core principle
LUNA does not send a raw pile of news or a black-box adjustment. It prepares a traceable package explaining what is known, what it may influence, how that influence is measured, how uncertain it is, and what remains unknown. No direct point adjustment or JUPITER-specific feature mapping is authorized.

### 0.6 boundary
The rocket is being prepared; it has not launched. No live transport, API, shared database, JUPITER read/write, coefficient transfer, score/total adjustment or betting decision is part of this release. Any actual connection must be separately designed, authorized, tested in shadow mode and versioned.


## LUNA 0.7 — Validation, Filtering & Uncertainty

**Status:** Implemented validator and automated CI tests. No live JUPITER connection.

- `LUNA-0.7/partner-sync-brief.md`: complete partner synchronization brief with the exact 0.6 handoff schema, example package, all 17 translation mappings, repository architecture and tree.
- `LUNA-0.7/validate_handoff.py`: Draft 2020-12 JSON Schema validation plus semantic validation for UTC/cutoff, game identity, coverage, references, duplicate IDs, expiry, maturity and not-estimable consistency.
- `LUNA-0.7/impact-matrix.csv`: quantitative relevance and filtering classification for the 17 mappings; Usage Rate is explicitly identified as an unversioned candidate, not an approved mapping.
- `LUNA-0.7/conflict-resolution.md`: source precedence, unresolved conflict rules and null-based not-estimable representation.
- `LUNA-0.7/tests/`: positive and negative contract tests.
- `.github/workflows/luna-validation.yml`: dedicated CI for LUNA 0.7 and 0.8.

## LUNA 0.8 — JUPITER Shadow Handoff

**Status:** Local-only adapter and contract simulation. No network delivery and no production prediction changes.

The 0.8 adapter validates the 0.6 Game Context Package through the 0.7 validator, applies a versioned target allowlist and validation-maturity gate, then creates a deterministic, SHA-256 identified shadow envelope.

- `LUNA-0.8/consumer-contract.md`: proposed downstream consumer contract and prerequisites for any real JUPITER connection.
- `LUNA-0.8/jupiter-shadow-policy.json`: allowed numeric targets, excluded concepts, target units and validation maturity thresholds.
- `LUNA-0.8/jupiter-shadow-envelope.schema.json`: strict output contract for the shadow envelope.
- `LUNA-0.8/build_shadow_handoff.py`: local CLI adapter; no network calls.
- `LUNA-0.8/tests/`: tests for not-estimable handling, source/maturity filters, unit/scope requirements, overlap groups, determinism and production lockout.
- `LUNA-0.8/README.md`: setup and execution instructions for macOS.

### Transmission safeguards

- `not_estimable` remains null and is never converted to zero.
- Only allowlisted scalar variables with exact units, explicit scope, estimation method, baseline window and quantified uncertainty can become shadow candidates.
- Exploratory and unvalidated estimates are quarantined.
- Social attention, source consensus, Usage Rate before versioned approval, and vector-valued shot profiles cannot become numeric features.
- Overlap groups are preserved; no automatic summation is performed.
- A numeric candidate requires an evidence confidence and must not rest on a hypothesis signal.
- The validator rejects non-finite numbers, blank identifiers, publication times later than observation, and items that are both listed in `exclusions` and included.
- Even `eligible_for_integration_design` remains non-production. Human authorization and a separately verified JUPITER consumer contract are still required.

### Current CI status

The unified macOS/CI verification script passed on GitHub Actions: 21 LUNA 0.7 tests + 21 LUNA 0.8 tests, plus reference-package validation and shadow-envelope generation. The generated envelope was uploaded as a 7-day artifact. [Successful run](https://github.com/sheed93/nba-totals-lab/actions/runs/52495062883) · [Download shadow-envelope artifact](https://github.com/sheed93/nba-totals-lab/actions/runs/52495062883/artifacts/18132713108).

## LUNA 0.1–0.8 completion boundary

The current releases establish source strategy, qualification rules, historical-testing protocols, influence contracts, game-context packaging, strict validation and a local downstream shadow adapter. They do **not** establish that live collection is running, that contextual effects are calibrated, that the real JUPITER engine has accepted the envelope, or that production predictions are modified. The next integration step requires the actual JUPITER consumer schema and a chronological baseline-versus-shadow evaluation.

## LUNA 0.9 — Live context and measurement

See `LUNA-0.9/README.md`. Real announced absences are packaged and measured; nothing is connected to the model.
