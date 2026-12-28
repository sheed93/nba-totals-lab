# JUPITER 1.2 — Data Flow & Historical Activation

## Mission
Move JUPITER from a historical storage foundation to a controlled, resumable and measurable historical-data operation. JUPITER 1.2 owns ingestion planning, provider activation gates, source coverage and readiness reporting. It does not claim a complete NBA archive until an independently verified schedule denominator and required historical feeds have been loaded.

## Six execution stages
1. **Source access and provenance:** use licensed feeds when available; until then accept lawfully obtained CSV/JSON exports. Record exact bytes, source label, file name, timestamps and SHA-256. No scraping or provider API is silently assumed.
2. **Identity and normalization:** require explicit field maps and reviewed player/team crosswalks. Unresolved rows are quarantined.
3. **Historical backfill:** create deterministic tasks per season, competition and resource. A planner is offline; a source connector executes only after access and mapping are verified.
4. **Multi-source reconciliation:** compare fixtures only on exact season, competition, canonical home/away team IDs and UTC start time. Status conflicts, duplicate provider IDs and unmatched fixtures remain visible; no fuzzy joins.
5. **Coverage and quality audit:** report observed batches, rows, periods, player games, schedule denominator, missing fixtures, quarantines and archive integrity. Never infer league completeness from raw row counts.
6. **Descriptive computation and validation:** compute player/team/game features after ingestion; then perform point-in-time replay and rolling-origin backtests. Predictions remain blocked until calibration and stability checks pass.

## Historical scope
Initial backfill resources: NBA schedule and revisions; team-game final scores and margin; quarter scores and overtime periods; player boxscores (minutes, points, assists, rebounds, 3PM/3PA, steals, blocks); player availability and roster/transaction history where licensed and timestamped.

The planner emits deterministic tasks per provider, competition, season and resource. It records a stable task ID, request fingerprint, pagination cursor, counts and status. The planner makes ZERO network calls. A licensed provider connector must execute tasks and return auditable receipts. Failed tasks can be retried without silently replacing prior batches. The local JSON/CSV reader accepts user-supplied or lawfully exported files, hashes exact bytes and preserves them for the archive; parsing does not normalize or infer fields.

## Source activation gate
A provider is not active merely because it appears in the candidate registry. Activation requires connected access and a license reference; documented endpoints and permitted historical/derived use; versioned adapter mapping; verified sample payload hash and field semantics; tested pagination, timezone, correction and identity-crosswalk behavior.

Sportradar remains the proposed first commercial pilot; SportsDataIO is the comparison candidate; ESPN and NBA Stats remain reference candidates pending access, reliability and permitted-use review. Polymarket remains a separate market-data stream and is never a source of basketball outcome facts.

## Readiness states
- NO_HISTORICAL_DATA_LOADED: archive has no raw payloads or ingestion batches.
- DATA_INGESTED_BUT_NOT_MODEL_READY: some data exists, but required resources, schedule denominator, integrity or conflict gates remain open.
- HISTORICAL_DATA_READY_FOR_BACKTEST: observed resource coverage and a verified denominator are present, archive integrity is good and conflicts are resolved.
- Forecast release remains separately gated by point-in-time leakage checks, rolling-origin backtests, calibration and stability.

## Integrity and non-goals
- Do not synthesize missing games, quarters, players or stats; do not turn missing/null into zero.
- Keep provider-native IDs and raw payloads. Corrections are appended as new observations.
- Never use future information in historical replay.
- No automatic source winner or provider reliability weight from row volume.
- Do not import NEPTUNE/VÉNUS databases, code or state. JUPITER adopts only independently implemented methodological concepts.
- No paid API is called and no credentials are stored by this milestone.

## Current operational truth
The 1.1 branch contains the append-only archive, schedule ledger, provider-neutral adapters and scorecard/player-stat structures. Public research-source candidates are now documented, but none is activated and the archive remains unpopulated. JUPITER 1.2 adds the deterministic backfill planner, local file/Parquet ingestion, source-specific audits and readiness gates. No paid provider API or credentials are required for the initial private-research pilot.


## Public-source research pilot (2026-12-28)
A no-paid-license research candidate has been reviewed: SportsDataverse / hoopR NBA Stats. Its data-use statement says private/personal/academic research is free on the SportsDataverse side with CC BY 4.0 attribution, while upstream NBA/provider terms remain separate. This is not a blanket commercial-use clearance.

The 2024-25 pilot is pinned to three public Parquet assets:
- Schedule master: `nba_stats/nba_stats_schedule_master.parquet` (Git blob SHA-1 `773e70166b30a8685eb7464662b4b454ee482d6e`).
- Player boxscores, ending-year 2025: official release tag `nba_stats_player_boxscores`, asset `player_boxscores_2025.parquet`; repository-file blob SHA is kept as a comparison reference, while the release asset SHA-256 and Git blob SHA-1 are captured on retrieval.
- Team boxscores, ending-year 2025: official release tag `nba_stats_team_boxscores`, asset `team_boxscores_2025.parquet`; repository-file blob SHA is kept as a comparison reference, while the release asset SHA-256 and Git blob SHA-1 are captured on retrieval.

The downloader verifies the pinned Git blob SHA-1 for the schedule master; for the official release assets it records the actual Git blob SHA-1 and SHA-256 at retrieval, then checks existing local bytes against the prior manifest on reruns. It also records size, retrieval time, ETag and Last-Modified. Local raw assets and SQLite archives are gitignored. The raw-only pilot runner:
1. imports the exact Parquet bytes into the append-only SQLite archive with zero normalized facts;
2. filters the schedule master to a small UTC date window in regular season 2024-25;
3. audits player/team schemas, DNP semantics, duplicate keys, team pairing and schedule coverage flags;
4. reports disagreements between schedule flags and actual file presence.

The player-boxscore documentation reports 1,321 games built versus 1,400 games known for ending-year 2025. This is a documented source gap. JUPITER must measure the exact missing games from the schedule master; it must not assume the season is complete.

The pilot commands and gates are documented in `JUPITER_1_2_PILOT_RUNBOOK.md`. A successful raw audit does not activate normalization, calculations or forecast release.


## Independent comparison source
SportsDataverse / hoopR NBA Data also exposes a separate ESPN upstream pipeline: schedules, player/team boxscores and game rosters from 1994-current, plus play-by-play from 2002-current. ESPN game/player/team crosswalks map to NBA Stats identifiers. It is registered as Phase 2 independent cross-check only; it is not part of the first narrow import. Upstream ESPN terms remain separate from SportsDataverse's CC BY 4.0 compilation license.


## Phase 2 targeted ESPN cross-check — team identity corroboration

The narrow ESPN bundle now contains the 2024-25 player boxscore plus schedule, player and team crosswalks. The comparison does not treat the published player crosswalk as identity proof on its own: player crosswalk ESPN team ID must agree with the independent NBA-to-ESPN team crosswalk and with the actual ESPN player-box team ID. Crosswalk match methods and confidence values remain visible in the audit.

Only after this identity check does JUPITER compare minutes and player boxscore fields. No name-based join is performed by JUPITER, no ambiguous mapping is selected, and no source wins automatically.


### Full-season anomaly audit outcome

The 2024-25 regular-season scan found 50 M:60 player-minute rows. All 50 have ESPN minute values equal to the next whole minute and pass team-ID corroboration. Six of seven player-stat fields match in all 50 rows; steals match in 49/50, with one explicit NBA Stats 2 vs ESPN 1 conflict. This is a field-level evidence result, not an automatic correction. The 2024-25 M:60 normalization rule remains unapproved pending event-level/third-source review of the steals conflict and validation across additional seasons.


### Team steals reconciliation

Across the 50 affected game-team pairs, 49 reconcile between NBA Stats and ESPN, including player-level sums against each provider's own team box. One game remains a genuine one-steal source conflict: NBA Stats 12 vs ESPN 11, with each provider's player sum matching its own team total. This is retained as an open field-level evidence conflict for play-by-play review. No source winner or normalization rule is applied.


### Conflict review and data-quality ledger

The full 2024-25 M:60 audit now checks both teams in each affected game: 96 game-team pairs, with 92 fully reconciled, 3 incomplete due unknown ESPN participation, and 1 open steals source conflict. Targeted PBP confirms that NBA Stats credits two steals to the player (Q4 09:50 and Q4 03:29) while ESPN credits one (Q4 03:29). Each feed agrees with its own boxscore; no cross-provider winner can be established from this evidence alone.

The conflict is preserved in `data/jupiter_1_2_source_conflicts.json` and validated by a regression test. The data-quality ledger preserves provider values, event provenance, identity crosswalk evidence, and the unresolved status. No source value is rewritten.
