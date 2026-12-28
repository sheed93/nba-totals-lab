# JUPITER 1.2 — Public historical source candidate audit

## Preferred free private-research pilot: SportsDataverse / hoopR NBA Stats

- Data repository: https://github.com/sportsdataverse/hoopR-nba-stats-data
- Data-use statement: https://github.com/sportsdataverse/sportsdataverse-data/blob/main/DATA-USE.md
- The publisher states its compilation is CC BY 4.0 and private/personal/academic research downloads and analysis are free without permission from SportsDataverse. Attribution is required: Data: SportsDataverse (sportsdataverse.org), CC BY 4.0.
- Critical boundary: SportsDataverse explicitly says upstream provider terms apply separately and it cannot grant rights held by the NBA or other upstream providers. This is a suitable candidate for a private research technical pilot, not a blanket commercial/public-display clearance.
- Dataset-specific docs report player and team boxscores from 1997–2027 (last published 2026-12-12), while the top-level repository README separately claims 1994 to current. This is a real source-documentation discrepancy; use the per-resource docs provisionally and resolve it before a broad historical backfill.
- The repository publishes player and team assets as player_boxscores_{season}.{parquet,csv,rds} and team_boxscores_{season}.{parquet,csv,rds}; season is the ending year (2025 = 2024-25).
- The committed schedule master is nba_stats/nba_stats_schedule_master.parquet. It includes game_id, season, season_type_id, game_date_time_utc, home/away team IDs, status and per-game availability flags in_player_boxscores, in_team_boxscores and in_pbp.
- Player and team game IDs are 10-character zero-padded strings. Never cast them to integers or strip leading zeros.
- The play-by-play resource carries period_number and running home_score/away_score fields, which may support period reconstruction after a separate schema and consistency audit.
- Player/team boxscores, schedule master, play-by-play and possessions are compiled from the stats.nba.com raw-data pipeline. They are complementary datasets, not independent providers. NocturneBear is a separate packaging candidate but its original upstream provenance still needs verification.

### Why it is the preferred pilot

It offers complementary player boxscores, team boxscores, a schedule master, play-by-play and possession datasets in one documented ecosystem. This is stronger than a player-log-only source and enables measured coverage by game.

### Important measured incompleteness

The player-boxscore dataset documentation reports, for ending-year season 2025, **1,321 games built versus 1,400 games known**. That is a source-published coverage gap, not a JUPITER estimate. JUPITER must use the schedule master and per-game flags to identify exactly which games are present or missing; it must not treat the season as complete.

### First pilot execution — 2026-12-28

The pinned 2024-25 assets were downloaded from the official release tags, hashed, and imported as raw payloads into an ephemeral CI SQLite archive. The pilot window 2024-10-22 through 2024-11-30 returned:
- 289 scheduled games, all FINAL;
- 7,699 player-boxscore rows and 578 team-boxscore rows;
- schedule master flags player and team boxscores present for all 289 games;
- exactly two distinct team IDs per game;
- zero duplicate player-game or team-game keys;
- player participation comments: 1,255 DNP, 139 DND and 11 NWT;
- zero blank-minute rows without an explicit participation status;
- 16 minute values in the non-canonical form M:60.

Schedule and team audits pass. Player audit remains PARTIAL_SEMANTIC_REVIEW_REQUIRED because the 16 M:60 values need independent validation. No minutes are silently corrected. No normalized facts or predictions were produced.

Raw SQLite archive receipts (ephemeral CI only):
- Schedule master SHA-256: bfcd9aa430fb4a5d1832350d5efe3cab3c37dc830d3066980215e88fa19ad1aa
- Player boxscores SHA-256: 414480718d58be6eb88db2c642d3d6469ee3be6320eb3bec3631667c7ded966d
- Team boxscores SHA-256: 00146a2abf0350296ad8e4e81a28a6213a48b80deb1e48282dbe0daadf58af0b

Workflow: https://github.com/sheed93/nba-totals-lab/actions/runs/52344043935

The raw database was not retained as a repository artifact; only the download manifest and metadata audit report were published. There is still no persistent local JUPITER archive, no normalized player facts, no identity crosswalk activation and no forecast release.

## Secondary comparison source: NocturneBear NBA Data 2010–2024

- Repository: https://github.com/NocturneBear/NBA-Data-2010-2024
- Declared repository license: MIT (LICENSE inspected).
- README documents regular-season and playoff player boxscores plus team-game totals, with coverage described as 2010–2024.
- The repository's MIT license does not by itself establish rights in underlying NBA-origin data or commercial reuse.

### Fields and sample findings

Player rows document game/date/team/player identifiers, minutes, points, rebounds, assists, steals, blocks, turnovers, field-goal and free-throw attempts/makes, three-point attempts/makes and plus-minus. Team totals document game/team identifiers, date, matchup, final points and team boxscore statistics.

1. Player rows include comment values such as DNP - Coach's Decision; those rows have blank minutes and zero counting stats. These must be classified as DNP, not treated as a played performance with zero points.
2. Player file sample game IDs look like 21000112, while team totals use IDs like 0022201230. No cross-resource join is permitted until the complete files establish the encoding and a verified crosswalk.
3. Player game_date is a calendar-date string, not a verified UTC tipoff timestamp.
4. The sample schema has no publication/update timestamp, limiting point-in-time revision replay.
5. Quarter/period scoring is absent from the documented resources.

## Pilot protocol

1. Acquire only the 2024-25 ending-year 2025 player-boxscore and team-boxscore assets plus the schedule master. Record the exact release/tag or repository commit, URL, file size, retrieval timestamp and SHA-256.
2. Start with a small fixed date window (October/November 2024) selected from schedule master game_date_time_utc. Keep the full schedule master only as the denominator reference; do not import all seasons.
3. Preserve exact original bytes. Run raw schema and coverage audits first; do not normalize identities or write derived facts yet.
4. Verify duplicate keys, missing columns, null rates, game/player/team IDs, DNP/zero/null semantics and the schedule flags for player/team/PBP availability.
5. Compare player aggregates to team boxscores for matched games, then compare a sample against NocturneBear where exact game and player identity matching is independently proven.
6. Reconstruct period scores from play-by-play only after the player/team pilot passes; reconcile final PBP score to team/schedule final score.
7. Record all missing games, quarantined rows, and disagreements. No fuzzy matching, no inferred values, and no source winner.

Do not run a full-season backfill or model calculations until the pilot passes. No forecast release follows automatically from a successful import. Period scores and point-in-time revision history still require their own validation.

## Independent cross-check candidate: SportsDataverse / ESPN NBA

- Repository: https://github.com/sportsdataverse/hoopR-nba-data
- This is a separate upstream lineage: the repository documents ESPN game data collected by hoopR-nba-raw, then compiled into versioned SportsDataverse releases.
- Coverage in the repository overview: schedules, player boxscores, team boxscores and game rosters from 1994 to current; play-by-play from 2002 to current.
- ESPN player boxscores contain player and team IDs, game date/time, minutes as Float64, shooting, rebounds, assists, steals, blocks, turnovers, points, starter, ejected, did_not_play, reason, active, team_score and opponent_team_score. This is particularly useful for independently checking the 16 NBA Stats M:60 minute strings.
- ESPN schedules expose home/away scores and linescores, plus per-game PBP/team_box/player_box availability flags.
- Published schedule, player and team crosswalks map ESPN game/player/team IDs to NBA Stats/Fox/Yahoo ID spaces. They are valuable candidate mappings, but must be audited and versioned before use.
- ESPN team boxscores have documented historical data issues: total_turnovers was doubled in 2002–2012, team_turnovers semantics change around 2013, and rebounds have a 2007–08 column shift plus mixed team-rebound inclusion around 2019–21. These fields need season-specific treatment.
- The same SportsDataverse private-research terms apply on the compilation side; ESPN upstream terms remain separate.
- This is the preferred independent comparison source for **Phase 2**, after the NBA Stats raw pilot. It is not included in the first import slice to keep the initial validation narrow.

### Phase 2 comparison targets
First, resolve the 16 NBA Stats M:60 minute cases using exact schedule/player crosswalk IDs and ESPN Float64 minutes. Compare DNP/DND/NWT states using player_box.did_not_play/reason and game_rosters, without treating ESPN active as a general availability flag. Then compare the same canonical games' player points, rebounds, assists, steals, blocks and 3PM/3PA. Later compare final team scores and period reconstruction from ESPN PBP with NBA Stats PBP. Preserve match_method, match_confidence and every mismatch; no automatic winner.

NocturneBear remains a tertiary static CSV comparison candidate. Its source packaging and schema are useful, but upstream provenance and exact game-ID equivalence remain unresolved.


### Team-ID corroboration added to the targeted cross-check

The Phase 2 bundle now includes `nba_team_crosswalk_2025.parquet`. A player mapping is not considered matched unless:
1. the NBA player ID maps to one ESPN athlete ID;
2. the NBA team ID maps to one ESPN team ID;
3. the player crosswalk's ESPN team ID agrees with that team mapping; and
4. the ESPN player-box row's actual team ID agrees as well.

This deliberately tests the published player crosswalk's candidate identity mapping with a second, independent key. A crosswalk confidence of 1.0 is retained as source metadata, not interpreted as a guarantee.


### Full 2024-25 anomaly cross-check result

The initial pilot window contained 16 M:60 rows. The follow-up scanned the full 2024-25 regular season and found 50. All 50 have exact game/player crosswalk matches, team-ID corroboration, and ESPN minutes equal to the next whole minute.

Player stat comparisons:
- points: 50/50 match;
- rebounds: 50/50;
- assists: 50/50;
- steals: 49/50;
- blocks: 50/50;
- 3PM: 50/50;
- 3PA: 50/50.

One unresolved steals conflict is retained: NBA Stats 2 vs ESPN 1 for game 0022400802 / player 1630572 (ESPN game 401705368 / athlete 4278580). It requires targeted event-level or third-source review.

This supports a provider/season-specific display-rounding hypothesis for M:60 but does not yet authorize a global parser change or source winner. No normalized facts have been written.


### Team-level steals reconciliation

The 50 affected game-team pairs were compared against both providers' team boxscores and player-level sums:
- 49/50 pairs reconcile at team level, with each provider's player sum matching its own team box.
- One game/team remains a genuine cross-provider conflict: NBA Stats team steals 12 vs ESPN 11; their player sums also match their respective team totals. The player attribution differs by one steal (NBA Stats 2 vs ESPN 1).

This rules out a simple player-row aggregation bug for that case: both sources are internally consistent but disagree across providers. Keep the field conflict open for targeted play-by-play review; do not choose a source automatically.


### Implemented Phase 2 validation code (not yet executed)

The ESPN cross-check branch now includes a five-asset raw bundle: player boxscores, team boxscores and the schedule/player/team crosswalks. The targeted M:60 comparison audits crosswalk missingness, duplicate exact pairs, ambiguity, confidence validity, team-ID agreement, duplicate ESPN player-game rows, minutes, participation status and seven player boxscore statistics. A second control compares team steals between providers and reconciles each provider's player-level steals sum to its own team boxscore.

The team-steals denominator comes from both home/away team IDs in the NBA Stats schedule for every affected game. A missing team boxscore row cannot disappear by being absent from the observed table. Player sums are withheld if any player ID is missing, a player-game key is duplicated, or a player steals value is missing/non-integral. No source values are rewritten. These new checks are implemented and regression cases are added; the updated ESPN download and comparison workflow has not yet produced a confirmed CI run.


### Corrected schedule denominator and full PBP conflict review

The latest run used the rebuilt schedule master pinned to upstream commit 344a1e8391a12f2acb446c8f56f4197f8f840226. The 50 M:60 player rows occur across 48 games, so the two-team reconciliation covers 96 game-team pairs: 92 reconcile, 3 remain incomplete due an ESPN UNKNOWN participation row, and 1 is a genuine cross-provider steals conflict.

For the conflict game 0022400802 / player 1630572, NBA Stats PBP credits two steals (Q4 09:50 and Q4 03:29); ESPN PBP credits one (Q4 03:29). Both PBP feeds align with their own player/team boxscore. The Q4 03:29 event is shared; the additional NBA Stats event at Q4 09:50 is not credited to this player in ESPN's PBP. This confirms the event-level disagreement but does not determine the authoritative record.

The open conflict is recorded in `data/jupiter_1_2_source_conflicts.json`. No value is overwritten and no global M:60 rule is activated.
