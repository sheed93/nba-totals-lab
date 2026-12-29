# NBA Totals Lab / LUNA — Partner Synchronization Brief

**Repository:** `sheed93/nba-totals-lab`  
**Branch inspected:** `main`  
**Purpose:** technical handoff for a partner system reviewing LUNA 0.6 and designing compatible LUNA 0.7 modules.  
**Critical boundary:** LUNA 0.1–0.6 are documented specifications and data contracts. The repository has an existing JavaScript/Python NBA Totals Lab application and quantitative engine, but LUNA collectors, its package builder, and a live JUPITER handoff are not implemented by these LUNA releases.

## 1. Current technical architecture — observed repository facts

### Repository-level stack
- **Browser application:** HTML, CSS, JavaScript; PWA structure with `index.html`, `app.js`, `style.css`, `sw.js`, `manifest.json`, and `assets/icon.svg`.
- **Shared browser/Node helper:** `bridge_core.js`, dependency-free JavaScript module with Node export and browser global.
- **Quantitative/data pipeline:** Python 3.12, standard-library-heavy implementation; modules under `engine/`.
- **Tests:** Python `unittest` discovery and Node test script(s).
- **Automation/deployment:** GitHub Actions workflows; GitHub Pages/PWA deployment documented.
- **Data formats:** JSON, JSONL, CSV, Markdown, HTML, CSS, JS and Python.
- **LUNA specifications:** Markdown, JSON Schema (Draft 2020-12), JSON examples and CSV registries.

### What is not currently established
- No `package.json`, `requirements.txt`, `pyproject.toml`, `Pipfile`, or lockfile appears in the inspected repository tree. Do not assume a pinned dependency graph.
- The LUNA folder has no operational Python package, collector service, API server, queue, database migration or live package publisher in versions 0.1–0.6.
- `jsonschema` is proposed for the 0.7 validator; it is not declared as an existing LUNA dependency.
- The existing root app and engine are not automatically equivalent to the future LUNA runtime. Keep the LUNA boundary isolated until a separately approved integration design.

### Existing quantitative path (high-level)
`index.html / app.js / bridge_core.js` provide the PWA/UI and isolated browser-side bridge; `engine/quant_pipeline.py` orchestrates the quantitative data pipeline, using supporting modules such as `model_factory.py`, `calibration_engine.py`, `market_engine.py`, and `walk_forward.py`. Data artifacts are stored in `data/`. GitHub Actions run scheduled/batch workflows; this is not a persistent real-time backend.

## 2. Exact current repository tree (main, recursive Git tree; 70 entries)

```text
[dir] .github
[dir] .github/workflows
[file] .github/workflows/auto_sync.yml
[file] .github/workflows/settlement_monitor.yml
[file] DEPLOYMENT_GUIDE.md
[dir] LUNA
[dir] LUNA/LUNA-0.2
[file] LUNA/LUNA-0.2/influence-mapping.md
[file] LUNA/LUNA-0.2/source-registry.md
[file] LUNA/LUNA-0.2/validation-and-measurement.md
[dir] LUNA/LUNA-0.3
[file] LUNA/LUNA-0.3/collection-pipeline.md
[file] LUNA/LUNA-0.3/normalized-event-schema.json
[dir] LUNA/LUNA-0.4
[file] LUNA/LUNA-0.4/feature-registry.csv
[file] LUNA/LUNA-0.4/historical-testing-protocol.md
[dir] LUNA/LUNA-0.5
[file] LUNA/LUNA-0.5/example-availability-influence.json
[file] LUNA/LUNA-0.5/influence-engine.md
[file] LUNA/LUNA-0.5/influence-output-schema.json
[dir] LUNA/LUNA-0.6
[file] LUNA/LUNA-0.6/README.md
[file] LUNA/LUNA-0.6/example-game-context-package.json
[file] LUNA/LUNA-0.6/handoff-contract.md
[file] LUNA/LUNA-0.6/handoff-schema.json
[file] LUNA/LUNA-0.6/readiness-and-validation.md
[file] LUNA/LUNA-0.6/translation-catalog.csv
[dir] LUNA/LUNA-0.7
[file] LUNA/LUNA-0.7/README.md
[file] LUNA/LUNA-0.7/conflict-resolution.md
[file] LUNA/LUNA-0.7/impact-matrix.csv
[file] LUNA/LUNA-0.7/partner-sync-brief.md
[file] LUNA/LUNA-0.7/requirements.txt
[file] LUNA/LUNA-0.7/validate_handoff.py
[file] LUNA/README.md
[file] LUNA/architecture.md
[file] LUNA/collection-and-qualification.md
[file] LUNA/signal-schema.json
[file] README_DEPLOY.md
[file] RELEASE_NOTES.md
[file] app.js
[dir] assets
[file] assets/icon.svg
[file] bridge_core.js
[dir] data
[file] data/backtest_report.json
[file] data/game_history.json
[file] data/market_feed.json
[file] data/market_snapshots.jsonl
[file] data/predictions_ledger.jsonl
[file] data/team_ratings_cache.json
[file] data/walk_forward_report.json
[dir] engine
[file] engine/backtest_lab.py
[file] engine/calibration_engine.py
[file] engine/market_engine.py
[file] engine/model_comparison.py
[file] engine/model_factory.py
[file] engine/quant_pipeline.py
[file] engine/settlement_monitor.py
[file] engine/walk_forward.py
[file] index.html
[file] manifest.json
[file] style.css
[file] sw.js
[dir] tests
[file] tests/test_bridge_core.js
[file] tests/test_observatory.py
[file] tests/test_singularity_x.py
[file] tests/test_venus.py
```text
[dir] .github
[dir] .github/workflows
[file] .github/workflows/auto_sync.yml
[file] .github/workflows/settlement_monitor.yml
[file] DEPLOYMENT_GUIDE.md
[dir] LUNA
[dir] LUNA/LUNA-0.2
[file] LUNA/LUNA-0.2/influence-mapping.md
[file] LUNA/LUNA-0.2/source-registry.md
[file] LUNA/LUNA-0.2/validation-and-measurement.md
[dir] LUNA/LUNA-0.3
[file] LUNA/LUNA-0.3/collection-pipeline.md
[file] LUNA/LUNA-0.3/normalized-event-schema.json
[dir] LUNA/LUNA-0.4
[file] LUNA/LUNA-0.4/feature-registry.csv
[file] LUNA/LUNA-0.4/historical-testing-protocol.md
[dir] LUNA/LUNA-0.5
[file] LUNA/LUNA-0.5/example-availability-influence.json
[file] LUNA/LUNA-0.5/influence-engine.md
[file] LUNA/LUNA-0.5/influence-output-schema.json
[dir] LUNA/LUNA-0.6
[file] LUNA/LUNA-0.6/README.md
[file] LUNA/LUNA-0.6/example-game-context-package.json
[file] LUNA/LUNA-0.6/handoff-contract.md
[file] LUNA/LUNA-0.6/handoff-schema.json
[file] LUNA/LUNA-0.6/readiness-and-validation.md
[file] LUNA/LUNA-0.6/translation-catalog.csv
[file] LUNA/README.md
[file] LUNA/architecture.md
[file] LUNA/collection-and-qualification.md
[file] LUNA/signal-schema.json
[file] README_DEPLOY.md
[file] RELEASE_NOTES.md
[file] app.js
[dir] assets
[file] assets/icon.svg
[file] bridge_core.js
[dir] data
[file] data/backtest_report.json
[file] data/game_history.json
[file] data/market_feed.json
[file] data/market_snapshots.jsonl
[file] data/predictions_ledger.jsonl
[file] data/team_ratings_cache.json
[file] data/walk_forward_report.json
[dir] engine
[file] engine/backtest_lab.py
[file] engine/calibration_engine.py
[file] engine/market_engine.py
[file] engine/model_comparison.py
[file] engine/model_factory.py
[file] engine/quant_pipeline.py
[file] engine/settlement_monitor.py
[file] engine/walk_forward.py
[file] index.html
[file] manifest.json
[file] style.css
[file] sw.js
[dir] tests
[file] tests/test_bridge_core.js
[file] tests/test_observatory.py
[file] tests/test_singularity_x.py
[file] tests/test_venus.py
```

## 3. LUNA architecture and release status

### Six observation modules
1. Player Condition — official availability, confirmed return/restrictions, minutes/workload, role and observable form.
2. Team Dynamics — lineup/rotation continuity, role redistribution, team trends and documented coaching decisions.
3. Physical Rhythm — rest, back-to-back, schedule density, travel/time-zone sequence; workload exposure is not a fatigue diagnosis.
4. Human Intelligence — attributable player/coach/team statements and verified public context; anonymous rumor is not qualified evidence.
5. Game Environment — venue, home/away, schedule/competition and documented tactical/coaching changes.
6. Trend Detection — measured pace, ORtg/DRtg, minutes, shot distribution and other trends with explicit sample windows.

### Release progression
- **0.1:** core architecture, shared qualified-signal schema, collection and qualification protocol.
- **0.2:** source registry, source tiers, social-source constraints, influence mapping and validation principles.
- **0.3:** collection pipeline specification and normalized-event JSON schema; no production collectors deployed.
- **0.4:** historical testing protocol and 15-row initial feature registry; no historical backtest claimed as executed by this release.
- **0.5:** quantitative influence engine specification, output schema and non-numeric/not-estimable example; no calibrated point coefficients and no JUPITER connection.
- **0.6:** consumer-neutral Game Context Package contract, handoff schema, translation catalog, readiness/validation protocol and illustrative package; no live transport or JUPITER integration.

### End-to-end intended LUNA flow
`authorized public sources → immutable raw events → normalized events → deduplication/entity resolution → evidence qualification → contextual signals → influence/mechanism estimates → game-scoped handoff package`

The handoff package preserves source provenance, observation/publication times, information cutoff, validity, confidence, uncertainty, validation maturity, coverage gaps, exclusions and explicit not-estimable states.

## 4. Exact LUNA 0.6 Handoff Schema

The following is the exact content fetched from `LUNA/LUNA-0.6/handoff-schema.json` on `main` at synchronization time.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/sheed93/nba-totals-lab/blob/main/LUNA/LUNA-0.6/handoff-schema.json",
  "title": "LUNA Game Context Package",
  "description": "Consumer-neutral, game-scoped handoff package. LUNA 0.6 specification only; no live JUPITER integration is implied.",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "package_id",
    "package_revision",
    "schema_version",
    "mapping_version",
    "created_at_utc",
    "information_cutoff_utc",
    "game",
    "status",
    "coverage",
    "summary",
    "signals",
    "influences",
    "quality",
    "exclusions"
  ],
  "properties": {
    "package_id": {
      "type": "string",
      "minLength": 1
    },
    "package_revision": {
      "type": "integer",
      "minimum": 1
    },
    "schema_version": {
      "const": "0.6.0"
    },
    "mapping_version": {
      "type": "string",
      "minLength": 1
    },
    "created_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "information_cutoff_utc": {
      "type": "string",
      "format": "date-time"
    },
    "game": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "game_id",
        "scheduled_start_utc",
        "home_team_id",
        "away_team_id"
      ],
      "properties": {
        "game_id": {
          "type": "string"
        },
        "scheduled_start_utc": {
          "type": "string",
          "format": "date-time"
        },
        "home_team_id": {
          "type": "string"
        },
        "away_team_id": {
          "type": "string"
        }
      }
    },
    "status": {
      "enum": [
        "ready",
        "ready_with_warnings",
        "not_ready"
      ]
    },
    "coverage": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "modules_assessed",
        "modules_with_usable_evidence",
        "known_gaps"
      ],
      "properties": {
        "modules_assessed": {
          "type": "array",
          "items": {
            "type": "string"
          },
          "uniqueItems": true
        },
        "modules_with_usable_evidence": {
          "type": "array",
          "items": {
            "type": "string"
          },
          "uniqueItems": true
        },
        "known_gaps": {
          "type": "array",
          "items": {
            "type": "string"
          }
        }
      }
    },
    "summary": {
      "type": "string"
    },
    "signals": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/signal"
      }
    },
    "influences": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/influence"
      }
    },
    "quality": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "freshness_state",
        "evidence_quality",
        "uncertainty_state",
        "validation_maturity"
      ],
      "properties": {
        "freshness_state": {
          "enum": [
            "fresh",
            "mixed",
            "stale",
            "unknown"
          ]
        },
        "evidence_quality": {
          "enum": [
            "high",
            "moderate",
            "low",
            "insufficient"
          ]
        },
        "uncertainty_state": {
          "enum": [
            "low",
            "moderate",
            "high",
            "unquantified"
          ]
        },
        "validation_maturity": {
          "enum": [
            "exploratory",
            "retrospective_tested",
            "prospective_shadow_tested",
            "not_validated"
          ]
        }
      }
    },
    "exclusions": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "item_ref",
          "reason_code"
        ],
        "properties": {
          "item_ref": {
            "type": "string"
          },
          "reason_code": {
            "type": "string"
          },
          "note": {
            "type": "string"
          }
        }
      }
    }
  },
  "$defs": {
    "signal": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "signal_id",
        "module",
        "signal_type",
        "information_class",
        "claim",
        "direction",
        "observed_at_utc",
        "qualification_status",
        "confidence",
        "source_event_refs"
      ],
      "properties": {
        "signal_id": {
          "type": "string"
        },
        "module": {
          "enum": [
            "Player Condition",
            "Team Dynamics",
            "Physical Rhythm",
            "Human Intelligence",
            "Game Environment",
            "Trend Detection"
          ]
        },
        "signal_type": {
          "type": "string"
        },
        "information_class": {
          "enum": [
            "fact",
            "observation",
            "inference",
            "hypothesis"
          ]
        },
        "subject_id": {
          "type": [
            "string",
            "null"
          ]
        },
        "claim": {
          "type": "string"
        },
        "direction": {
          "enum": [
            "increase",
            "decrease",
            "neutral",
            "mixed",
            "unknown"
          ]
        },
        "observed_at_utc": {
          "type": "string",
          "format": "date-time"
        },
        "published_at_utc": {
          "type": [
            "string",
            "null"
          ],
          "format": "date-time"
        },
        "valid_from_utc": {
          "type": [
            "string",
            "null"
          ],
          "format": "date-time"
        },
        "valid_until_utc": {
          "type": [
            "string",
            "null"
          ],
          "format": "date-time"
        },
        "qualification_status": {
          "enum": [
            "verified",
            "qualified",
            "provisional"
          ]
        },
        "confidence": {
          "type": "number",
          "minimum": 0,
          "maximum": 1
        },
        "uncertainty_note": {
          "type": "string"
        },
        "source_event_refs": {
          "type": "array",
          "minItems": 1,
          "items": {
            "type": "string"
          }
        },
        "deduplication_cluster_id": {
          "type": [
            "string",
            "null"
          ]
        }
      }
    },
    "influence": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "influence_id",
        "mechanism",
        "target_variable",
        "linked_signal_ids",
        "status",
        "direction",
        "uncertainty",
        "validation_maturity"
      ],
      "properties": {
        "influence_id": {
          "type": "string"
        },
        "mechanism": {
          "type": "string"
        },
        "scope_id": {
          "type": "string"
        },
        "target_variable": {
          "type": "string"
        },
        "unit": {
          "type": "string"
        },
        "linked_signal_ids": {
          "type": "array",
          "minItems": 1,
          "items": {
            "type": "string"
          }
        },
        "status": {
          "enum": [
            "estimable",
            "not_estimable",
            "descriptive_only"
          ]
        },
        "direction": {
          "enum": [
            "increase",
            "decrease",
            "neutral",
            "mixed",
            "unknown"
          ]
        },
        "estimate": {
          "type": [
            "number",
            "null"
          ]
        },
        "lower_bound": {
          "type": [
            "number",
            "null"
          ]
        },
        "upper_bound": {
          "type": [
            "number",
            "null"
          ]
        },
        "distribution_ref": {
          "type": [
            "string",
            "null"
          ]
        },
        "method": {
          "type": "string"
        },
        "baseline_window": {
          "type": "string"
        },
        "uncertainty": {
          "enum": [
            "low",
            "moderate",
            "high",
            "unquantified"
          ]
        },
        "evidence_confidence": {
          "type": "number",
          "minimum": 0,
          "maximum": 1
        },
        "validation_maturity": {
          "enum": [
            "exploratory",
            "retrospective_tested",
            "prospective_shadow_tested",
            "eligible_for_integration_design",
            "not_validated"
          ]
        },
        "overlap_group_id": {
          "type": [
            "string",
            "null"
          ]
        },
        "not_estimable_reason": {
          "type": [
            "string",
            "null"
          ]
        }
      }
    }
  }
}
```

## 5. Exact LUNA 0.6 Example Game Context Package

The following is the exact content fetched from `LUNA/LUNA-0.6/example-game-context-package.json` on `main`. It is deliberately illustrative and contains no real player/game claim.

```json
{
  "package_id": "example-gcp-2026-12-28-game-demo",
  "package_revision": 1,
  "schema_version": "0.6.0",
  "mapping_version": "1.0",
  "created_at_utc": "2026-12-28T18:00:00Z",
  "information_cutoff_utc": "2026-12-28T17:55:00Z",
  "game": {
    "game_id": "DEMO_GAME_ID",
    "scheduled_start_utc": "2026-12-28T23:00:00Z",
    "home_team_id": "DEMO_HOME",
    "away_team_id": "DEMO_AWAY"
  },
  "status": "ready_with_warnings",
  "coverage": {
    "modules_assessed": [
      "Player Condition",
      "Team Dynamics",
      "Physical Rhythm",
      "Human Intelligence",
      "Game Environment",
      "Trend Detection"
    ],
    "modules_with_usable_evidence": [
      "Player Condition",
      "Physical Rhythm"
    ],
    "known_gaps": [
      "Illustrative fixture only; no live sources queried.",
      "Team rotation evidence not supplied."
    ]
  },
  "summary": "Illustrative contract example only. One hypothetical availability designation is represented as a qualified signal; no numerical basketball effect is asserted.",
  "signals": [
    {
      "signal_id": "SIG-DEMO-001",
      "module": "Player Condition",
      "signal_type": "availability_status",
      "information_class": "fact",
      "subject_id": "DEMO_PLAYER_ID",
      "claim": "Illustrative official designation: questionable; not a real player or current injury report.",
      "direction": "unknown",
      "observed_at_utc": "2026-12-28T17:40:00Z",
      "published_at_utc": "2026-12-28T17:35:00Z",
      "valid_from_utc": "2026-12-28T17:35:00Z",
      "valid_until_utc": null,
      "qualification_status": "qualified",
      "confidence": 0.95,
      "uncertainty_note": "Demonstration value only; actual source evidence would be required in production.",
      "source_event_refs": [
        "SRC-DEMO-001"
      ],
      "deduplication_cluster_id": "CLUSTER-DEMO-001"
    }
  ],
  "influences": [
    {
      "influence_id": "INF-DEMO-001",
      "mechanism": "Potential rotation redistribution if player availability changes; minutes allocation cannot be inferred from status alone.",
      "scope_id": "DEMO_HOME",
      "target_variable": "replacement_minutes_share",
      "unit": "share_0_to_1",
      "linked_signal_ids": [
        "SIG-DEMO-001"
      ],
      "status": "not_estimable",
      "direction": "unknown",
      "estimate": null,
      "lower_bound": null,
      "upper_bound": null,
      "distribution_ref": null,
      "method": "Not estimated: no verified rotation, role or substitution evidence supplied.",
      "baseline_window": "Not available",
      "uncertainty": "unquantified",
      "evidence_confidence": 0.95,
      "validation_maturity": "not_validated",
      "overlap_group_id": null,
      "not_estimable_reason": "Availability designation alone does not establish who receives minutes or by how much."
    }
  ],
  "quality": {
    "freshness_state": "fresh",
    "evidence_quality": "moderate",
    "uncertainty_state": "high",
    "validation_maturity": "not_validated"
  },
  "exclusions": [
    {
      "item_ref": "SOCIAL-DEMO-001",
      "reason_code": "MECHANISM_UNVALIDATED",
      "note": "Hypothetical social attention is not eligible for direct basketball impact."
    }
  ]
}
```

## 6. Exact LUNA 0.6 Translation Catalog (17 mappings)

The following is the exact CSV content fetched from `LUNA/LUNA-0.6/translation-catalog.csv` on `main`.

```csv
"mapping_version","source_concept","target_variable","unit","scope","aggregation_window","allowed_direction","required_evidence","estimation_status","notes"
"1.0","player_availability","availability_state","categorical","player","as_of_cutoff","available|questionable|out|unknown","official_report_or_attributed_reliable_report","descriptive_only","Preserve source designation; do not infer medical diagnosis"
"1.0","expected_player_minutes","expected_minutes","minutes_per_game","player","game_specific","up|down|neutral|unknown","role_and_rotation_evidence_plus_historical_minutes","requires_validation","Use range/distribution; distinguish restriction from forecast"
"1.0","replacement_role","replacement_minutes_share","share_0_to_1","team_or_lineup","game_specific","up|down|neutral|unknown","availability_change_and_rotation_evidence","requires_validation","Do not assume minutes transfer one-for-one"
"1.0","rotation_continuity","lineup_continuity_index","index_0_to_1","team","rolling_window","up|down|neutral|unknown","verified_lineup_and_minutes_history","requires_validation","Define eligible rotation and window before calculation"
"1.0","rest_context","rest_days","days","team","pre_game","up|down|neutral|unknown","official_schedule","descriptive_only","Schedule fact not a fatigue diagnosis"
"1.0","schedule_density","back_to_back_flag","boolean","team","pre_game","up|down|neutral|unknown","official_schedule","descriptive_only","Do not equate back-to-back with guaranteed performance decline"
"1.0","workload","rolling_minutes_load","minutes","player","rolling_3_5_10_games","up|down|neutral|unknown","official_box_scores","requires_validation","Use multiple windows and account for role"
"1.0","team_pace_trend","rolling_pace","possessions_per_48","team","rolling_5_10_20_games","up|down|neutral|unknown","play_by_play_or_reliable_box_score_data","requires_validation","Opponent and game-state adjustment required"
"1.0","offensive_efficiency_trend","rolling_ortg","points_per_100_possessions","team","rolling_5_10_20_games","up|down|neutral|unknown","official_or_validated_statistics","requires_validation","Opponent adjustment and uncertainty required"
"1.0","defensive_efficiency_trend","rolling_drtg","points_allowed_per_100_possessions","team","rolling_5_10_20_games","up|down|neutral|unknown","official_or_validated_statistics","requires_validation","Opponent adjustment and uncertainty required"
"1.0","shot_profile_trend","shot_profile_vector","rate_vector","team_or_player","rolling_window","up|down|neutral|unknown","shot_level_data_and_minimum_sample","requires_validation","Keep components separate; avoid a single opaque score"
"1.0","turnover_trend","turnover_rate","rate","team_or_player","rolling_window","up|down|neutral|unknown","play_by_play_or_box_score_data","requires_validation","Contextualize opponent pressure and possession type"
"1.0","rebounding_trend","rebound_rate","rate","team_or_player","rolling_window","up|down|neutral|unknown","rebound_opportunity_data","requires_validation","Separate offensive and defensive rebounding"
"1.0","free_throw_trend","free_throw_rate","rate","team_or_player","rolling_window","up|down|neutral|unknown","shot_and_foul_data","requires_validation","Do not infer referee effects from small samples"
"1.0","coaching_or_tactical_change","tactical_state","structured_text","team","validity_window","changed|unchanged|unknown","attributed_public_statement_or_verified_lineup_pattern","descriptive_until_tested","Describe observable change; avoid speculative motive"
"1.0","social_attention","social_attention_metrics","metric_vector","topic_or_entity","short_window","up|down|neutral|unknown","public_platform_metadata_and_spam_controls","discovery_only","Never map directly to points, motivation or team chemistry"
"1.0","source_consensus","independent_report_count","count","claim_cluster","as_of_cutoff","up|down|neutral|unknown","independent_source_cluster_analysis","descriptive_only","Count independent reporting origins not repost volume"
```

## 7. Interoperability rules for partner modules

- Treat `schema_version=0.6.0` and `mapping_version=1.0` as explicit contracts.
- Do not silently rename variables, alter units, or reinterpret categorical states.
- Keep facts, observations, inferences and hypotheses distinct.
- Preserve UTC cutoff and all source timestamps; never use post-cutoff information in a historical package.
- A social attention metric is discovery-only and must not become a direct basketball effect.
- Keep influence estimates in their natural basketball units; do not convert to game-total points without a separately validated model.
- Deduplicate by underlying event/source origin, not by article count or repost count.
- Do not double-count correlated effects; preserve `overlap_group_id`.
- Unknown, conflicting, stale or unsupported information remains explicit; it is never imputed as a certain value.
- No JUPITER reads/writes, coefficients, production score adjustments or live transport are authorized by LUNA 0.6.

## 8. Known contract gaps for LUNA 0.7 review

The 0.6 JSON Schema provides structural validation, but several cross-field invariants are not expressible in the current schema alone. LUNA 0.7 should add semantic validation for:
- `not_estimable` implies null/absent numeric estimates and a non-empty reason.
- `estimable` requires a numeric estimate or a resolvable distribution reference.
- Every `linked_signal_ids` value resolves to a signal in the same package.
- No signal publication/observation timestamp exceeds the package cutoff.
- No included signal is already expired at the cutoff or not yet valid.
- Home and away team IDs differ.
- Module coverage is internally consistent.
- Duplicate signal/influence identifiers are rejected.
- Provisional signals are not used as evidence for a downstream quantitative influence without an explicit policy.
- `status=not_ready` must block downstream consumption even if the JSON is structurally valid.

**Synchronization note:** the exact canonical files remain in the repository. If this briefing and the source files ever differ, the versioned source files on the specified branch and commit are authoritative.
