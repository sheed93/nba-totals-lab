# JUPITER 1.1 — Match, period and player-stat foundation

## Scope

JUPITER 1.1 extends the 1.0 historical memory contract with match-level and player-level statistical history.

## Match and team scorecard grain

One sourced team-game score record per team per game contains canonical game/team identity, home/away designation, final points and period scores. Period numbers 1–4 represent regulation quarters; periods above four represent overtime periods. The scorecard builder derives each team's first-half points (periods 1 + 2), second-half regulation points (periods 3 + 4), combined match total (both final scores), home-minus-away exact margin, and combined first-/second-half totals.

Each score record requires game date, ingestion time and raw payload hash. Archived scorecard reads require an explicit as-of cutoff and exclude games, publications or ingestions later than that cutoff. A half total remains null unless both constituent quarters exist for both teams. Match total and margin remain null unless both team final scores exist and home/away assignment is unambiguous. Overtime is retained as its own period and included in sourced final score; it is not silently folded into second-half regulation points.

## Player boxscore grain

The normalized player-game fact remains one player in one game. Core outcomes are points, assists, total rebounds (plus offensive/defensive splits), three-pointers made and attempted, steals, blocks, minutes and participation status. Three-pointers made is the scoring count; attempts are separately retained. Missing values remain null.

## Quality rules

- Never synthesize missing quarters, player stats, minutes, identities or team totals.
- Keep raw source payload, normalized observations and derived scorecards separate.
- Retain provider/source record provenance and ingestion timestamps.
- A reconstructed scorecard is not proof of complete league coverage.
- Coverage audits report observed data only; expected coverage remains unknown until a verified schedule denominator is ingested.
- Keep regular season, playoffs, preseason and tournament scope explicit.
- Use exact internal IDs and reviewed provider crosswalks; no fuzzy name joins.
- Corrections are new immutable observations, not overwrites.

## Current boundary

This commit adds scorecard computation, schema contract, append-only persistence for team score facts, row-level quarantine storage, pipeline handoff, explicit point-in-time scorecard replay and scoped archive coverage audits. It does not select a provider, fetch NBA history, populate the archive or certify coverage. A reviewed provider adapter and licensed historical feed are still required. The existing player-game schema already includes the requested player boxscore categories, with nulls allowed.

## Verification

The repository's quantitative workflow must include tests/test_jupiter_periods.py, schema validation and existing regression tests.


## Multi-source and prediction philosophy

JUPITER 1.1 uses Sportradar as the first pilot candidate, with SportsDataIO and ESPN as independent comparison sources and NBA Stats as a supplementary reference. No source is connected or licensed yet. See `JUPITER_1_1_MULTISOURCE_ARCHITECTURE.md`.

The engine separates past historical memory, the exact present state known at prediction cutoff, and future player/team/game distributions. It borrows NEPTUNE's methodological lessons—possession-based pace, offensive/defensive efficiency, opponent matchup, venue shrinkage, measured rest, overtime mixtures, market snapshots, walk-forward calibration and CLV—but implements them natively in JUPITER. No NEPTUNE pipeline code or database is imported.

Multi-source disagreements remain visible; source weights are not assigned from provider popularity or row volume. Probabilities and betting edges remain disabled until point-in-time coverage, chronological backtests and calibration gates are passed.

## Verified schedule denominator layer

JUPITER now has a provider-neutral schedule observation contract, an append-only
schedule ledger and an as-of coverage report. Schedule revisions are preserved;
the latest revision visible from the explicitly selected schedule provider is
used at the requested cutoff. Coverage is scoped by provider and season.
Cancelled games are excluded from the expected-game denominator. Postponed games
remain in the schedule history but are excluded from expected final-score coverage
until a revised scheduled date/status makes them due again.

The coverage report compares the selected schedule denominator with observed
team score rows and distinguishes games with two team score observations, partial
games and games with no score observation. It reports the exact missing game IDs.
It does not select a schedule provider automatically and does not certify league-wide
completeness unless the chosen schedule source and its rights/coverage have been
independently verified.

## Schedule adapter milestone

A provider-neutral adapter now normalizes schedule records only through explicit,
versioned field paths and status maps. Unmapped or incomplete records are
quarantined with row-level reasons. Candidate Sportradar, SportsDataIO, ESPN
and NBA Stats profiles remain intentionally unconfigured until documented,
licensed sample payloads and provider semantics have been verified. No vendor
endpoint or payload shape is guessed. See
`engine/jupiter_schedule_adapters.py` and
`data/schedule_adapter_profiles.json`.
