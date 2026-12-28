# JUPITER 1.0 — Candidate Release

## Release identity

- Version: `1.0.0-candidate`
- Branch: `jupiter-foundation`
- Scope: temporal player intelligence, age and career-stage descriptors, recent form,
  timestamp-safe availability, minute-weighted roster continuity, research simulation
  and probability calibration diagnostics.
- VÉNUS and NEPTUNE are untouched.

## Delivered in this candidate

JUPITER 1.1 foundation work is being added on the same isolated branch as a backward-compatible extension. The 1.0 candidate remains the reference release identity; see JUPITER_1_1_FOUNDATION.md for the new scorecard contract.

| Layer | Capability | Current limitation |
|---|---|---|
| 0.4 Temporal contracts | Valid-time and publication-time rules; roster, role, availability and event contracts | Historical source coverage is not yet populated |
| 0.5 Player history | Provenance-rich player-game fact schema; explicit provider-mapped player-game reader; exact identity crosswalks | No populated licensed historical archive or production provider adapter |
| 0.6 Availability / transactions | As-of filters; roster/availability inputs; future-report leakage protection | No verified historical transaction/injury snapshot feed in repository |
| 0.7 Player trajectory | Age on game date, career-stage descriptor, 5/10/20/30 descriptive windows, aggregate shooting efficiency, per-36 rates, volatility, return-ramp descriptor | Age effects are not learned; no injury severity/recovery model; role stints require sourced input |
| 0.8 Team regime | Minute-share roster continuity; longitudinal team rotation shares; team-game boxscore reconstruction | No sourced coach/system timeline yet |
| 0.9 Joint simulation | Reproducible correlated team-total research simulation | Illustrative normal assumptions only; no player-minute/usage joint scenario generator yet |
| 0.9 Advanced metrics | Context-dependent usage%, assist%, rebound%, pace and estimated team ratings | Same-scope team/opponent denominators required; missing inputs remain null |
| 0.96 Persistent memory | Append-only SQLite archive for raw payloads, manifests, normalized fact versions and timeline events; deterministic point-in-time memory fingerprints | Local single-file reference backend only; no configured provider feed, cloud storage or populated archive |
| 0.95 Analytics flow | Point-in-time snapshots connect player profiles, career/team/game histories and prediction feature candidates | Supplied validated facts only; no production provider feed or populated archive |
| 1.0 Validation | Brier, log-loss and reliability-bin diagnostics | Not calibrated until chronological out-of-sample predictions and outcomes exist |

## Player age, decline and development

Age is calculated for the actual prediction date. The engine does not apply a generic
negative age multiplier. A learned age curve must be estimated from player trajectories,
with role/position, minutes, usage and survivorship bias controls. Development, prime,
decline and retirement/exit are distinct outcomes; retirement is never inferred from
age alone. Any age effect must pass season-held-out validation and report sample size.

## Injuries and return

Availability reports are usable only after publication/observation time. A player
listed as questionable at 18:00 cannot be treated as out in a replay at 16:00.
Unknown availability remains unknown. A return from absence is represented as a
scenario; a minutes cap is used only when sourced or explicitly supplied. Absence
duration alone does not manufacture a cap or injury diagnosis.

## Form

Form is tracked separately for minutes/workload and per-minute production. Last 5/10/20
windows, EWMA, prior-window comparison and volatility are exposed with sample sizes.
Short windows are descriptive and must be shrunk/validated before influencing a betting
probability. Form labels are not used as unexplained multipliers.

## Team history and era changes

Historical franchise aggregates are not treated as today's team. Continuity is
measured by projected minute-share overlap. Player performance history can follow the
player across a trade; team tactical context does not. Coach/system effects remain
disabled until reliable time-bounded source facts and enough comparable samples exist.

## Statistical outputs

The simulation returns a distribution and interval, but is explicitly marked
`UNCALIBRATED_RESEARCH_DISTRIBUTION`. Calibration diagnostics are not proof of
calibration: they must be calculated on chronological holdouts, with no random
train/test leakage. Required reports include Brier, log loss, reliability, interval
coverage/CRPS, MAE/RMSE and baseline/market comparisons.

## Data gate — not passed

The existing repository history is team-game oriented. It does not constitute a
verified, complete player-game archive and does not provide a historical timestamped
injury feed, transaction feed, rotation history or coach/system timeline. Registries
remain intentionally empty until mappings are sourced. This release must not claim
historical player coverage that has not been ingested and audited.

## Go-live criteria

1. Provider licensing, terms, coverage, update cadence and rate limits reviewed.
2. Verified player and game identity crosswalks; duplicate audit.
3. Player-game coverage report by season/player/team and missingness.
4. Roster/transaction and injury snapshots with publication timestamps.
5. Point-in-time replay tests and future-data leakage tests.
6. Walk-forward evaluation across multiple seasons and market snapshots.
7. Calibration and drift gates met; uncertainty and abstention policy approved.
8. Shadow run against NEPTUNE without writing to or changing NEPTUNE/VÉNUS.
9. Explicit human approval before any production integration.

Until all gates pass, JUPITER 1.0 is a **candidate research engine**, not an approved
live betting model. The version number describes software scope, not validated
predictive performance.
