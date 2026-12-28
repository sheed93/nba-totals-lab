# LUNA 1.0 — Architecture

## 1. System boundary

LUNA is a standalone contextual-intelligence subsystem inside NBA Totals Lab. It receives public or otherwise authorized observations about NBA games, teams, players, schedules, and game environments. It produces a structured register of qualified contextual signals.

**Input:** source observations and their provenance.  
**Output:** qualified, time-bounded signals and an evidence trail.  
**Out of scope:** mathematical game projection, market comparison, betting decisions, and JUPITER integration.

## 2. Logical architecture

```text
PUBLIC / AUTHORIZED SOURCES
          |
          v
  1. COLLECTION REGISTER
  Raw observation + source + timestamps
          |
          v
  2. EVIDENCE & VALIDATION
  Attribution, corroboration, freshness,
  conflict and duplicate checks
          |
          v
  3. CONTEXT CLASSIFICATION
  Six LUNA observation modules
          |
          v
  4. SIGNAL QUALIFICATION
  Direction + confidence + relevance
  + uncertainty + validity window
          |
          v
  5. QUALIFIED SIGNAL REGISTER
  Versioned, auditable, expiring records

          [No JUPITER connection in 0.1]
```

## 3. Six modules and boundaries

### A. Player Condition
Captures official availability designations, confirmed injury/return information, minutes and workload, role changes, and observable performance form. Medical speculation and unsupported claims about mental or physical state are prohibited.

### B. Team Dynamics
Captures lineup and rotation continuity, role redistribution, team-level form, and documented coaching decisions. A win/loss streak alone is not proof of cohesion or confidence.

### C. Physical Rhythm
Captures rest interval, back-to-back status, schedule density, travel sequence, and time-zone transitions when reliably known. It records exposure to workload; it does not diagnose fatigue.

### D. Human Intelligence
Captures attributable statements from players, coaches, teams, and reputable reporters; documented disputes; and verified contextual comments. Preserve exact attribution and distinguish quotation from paraphrase. Anonymous rumors are excluded from qualified signals.

### E. Game Environment
Captures home/away status, venue, schedule and competition context, coaching changes, and documented tactical changes. Do not assume motivation from a game's label or narrative.

### F. Trend Detection
Captures measurable recent changes such as pace, offensive/defensive efficiency, minutes, shot distribution, and other stable statistical indicators. Define the sample window and comparison baseline for every trend.

## 4. Shared signal model

All modules use the same signal envelope (see `signal-schema.json`). Module-specific detail belongs in tags and evidence notes, not in incompatible module-specific formats.

Required concepts:
- Unique signal identifier
- Game/team/player scope
- One primary module
- Observation and source timestamps
- Source identity, URL/reference, and source class
- Evidence status
- Neutral description of the observation
- Direction, if defensible
- Confidence and uncertainty
- Potential relevance category
- Validity window
- Lifecycle status
- Duplicate/corroboration references

## 5. Evidence hierarchy

Prefer, in order:
1. Official NBA, team, league, or venue information.
2. Direct, attributable statements from a player, coach, or organization.
3. Established reporting with named attribution and clear publication time.
4. Reputable statistical/data providers with documented definitions.
5. Other secondary sources only as leads for verification.

Social posts, forums, anonymous accounts, and aggregator summaries may identify a lead but do not independently establish a fact. Record source limitations explicitly.

## 6. Quality controls

- **Freshness:** availability and lineup information can change rapidly; always timestamp it and set a short validity window.
- **Corroboration:** high-impact claims require an authoritative source or independent corroboration.
- **Conflict:** preserve conflicting reports; do not choose one silently.
- **Duplication:** cluster reports describing the same underlying event.
- **Scope:** distinguish player, team, and game-level effects.
- **Causality:** describe associations as associations, not causes.
- **Calibration:** confidence is a quality judgement about evidence, not a probability that the game outcome will occur.
- **Audit:** retain rejected and superseded records with reasons.

## 7. Lifecycle and status definitions

- `discovered`: candidate observation captured, not yet checked.
- `recorded`: source and timestamps recorded.
- `verified`: source and factual claim checked to the stated evidence standard.
- `qualified`: signal passed evidence and classification checks.
- `rejected`: not suitable for qualified use; rejection reason required.
- `superseded`: replaced by newer or corrected information.
- `expired`: validity window ended.

## 8. Non-goals and safeguards

LUNA is not a sentiment-reading engine, medical assessment tool, or rumor amplifier. It must not infer private thoughts, motivation, conflict, pain, or fatigue from appearance or unsupported commentary. It must not convert ordinal ratings into score adjustments in this release.

## 9. Version boundary

LUNA 0.1 establishes definitions and process only. Automated ingestion, live refresh, model weighting, score/total adjustments, and JUPITER interfaces require later versions and explicit validation.
