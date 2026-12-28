# JUPITER 1.2 — SportsDataverse pilot runbook

## Purpose

Run a controlled raw-data pilot for the 2024-25 NBA season (ending-year label 2025). The initial window is 2024-10-22 through 2024-11-30. This is intentionally a small slice of the season, not a backfill.

## Data-use boundary

SportsDataverse states that private, personal or academic research is free on its side under CC BY 4.0 with attribution:

> Data: SportsDataverse (sportsdataverse.org), CC BY 4.0.

The publisher also states that the license does not grant upstream NBA/provider rights. This runbook is for private research only and does not clear commercial use, paid distribution, public display or trading.

## Pinned assets

The downloader accepts only these three reviewed public files. Player and team boxscores are fetched from the official SportsDataverse release tags; their exact SHA-256 and Git blob SHA-1 are recorded at retrieval and checked against the prior manifest on reruns. The schedule master is a pinned file from the public data repository and its Git blob SHA-1 is verified before writing:

| Asset | Resource | Pinned Git blob SHA-1 |
|---|---|---|
| nba_stats_schedule_master.parquet | Schedule denominator candidate — commit 344a1e8391a12f2acb446c8f56f4197f8f840226 | 8a65d70bb02ff46643868515eff2659dbc97e1a1 |
| player_boxscores_2025.parquet | Player game boxscores — release tag nba_stats_player_boxscores | Repository-file reference only: f4039f9c172d8052dc250552c3a51aeedecde78a |
| team_boxscores_2025.parquet | Team game boxscores — release tag nba_stats_team_boxscores | Repository-file reference only: f100e08ff6f050aa2fb51afbe6246c90c0711ede |

The downloader computes SHA-256 independently and stores URL, final URL, ETag, Last-Modified, retrieval time, byte count and the actual Git blob SHA-1 in download_manifest.json. For the release assets, the repository-file SHA values above are comparison references, not assumed release hashes. If the upstream files change, the pinned-hash check fails closed; do not silently accept the new bytes. Review and pin a new source revision explicitly.

## Local execution

From the repository root:

```bash
python -m pip install pyarrow
python scripts/jupiter_download_sportsdataverse_pilot.py
python scripts/jupiter_sportsdataverse_pilot.py --ingested-at-utc "<ISO-8601 UTC timestamp>"
```

Optional pilot window override:

```bash
python scripts/jupiter_sportsdataverse_pilot.py \
  --ingested-at-utc "<ISO-8601 UTC timestamp>" \
  --start-date 2024-10-22 \
  --end-date 2024-11-30
```

Files are stored under data/raw/sportsdataverse/pilot_2024_25/. The raw-only pilot runner stores exact bytes and manifests in data/archive/jupiter_sportsdataverse_pilot_2024_25.sqlite3 and writes its audit to data/reports/. These local paths are gitignored.

## What the pilot verifies

- exact raw payload hashes and byte counts;
- Parquet schemas and required columns;
- game/player/team IDs and preservation of zero-padded game IDs;
- duplicate player-game and team-game keys;
- DNP comments versus blank/zero minutes;
- two distinct team IDs per game;
- schedule master UTC dates, season type and status;
- per-game flags for player boxscore, team boxscore and play-by-play availability;
- whether rows exist when the schedule says they should, and whether rows appear when the schedule flag says they should not.

## What it deliberately does not do

- no player/team identity crosswalk creation;
- no fuzzy joins;
- no normalization into player_game_facts;
- no inference of missing values;
- no automatic conflict winner;
- no period score reconstruction yet;
- no feature computation, model calculation, backtest or prediction;
- no claim of full season or league completeness.

## Known source gap

The SportsDataverse player-boxscore dataset documentation reports 1,321 games built versus 1,400 games known for ending-year 2025. The schedule master is therefore essential to enumerate missing games. A raw audit can pass while the source remains incomplete; that result must be reported as audited-with-gaps, not complete.

## Next gate after the pilot

Only after the raw audit is reviewed:
1. resolve any schema, ID, DNP and team-pairing issues;
2. compare player aggregates against team boxscores for matched games;
3. after the NBA Stats pilot passes, compare the same canonical games against ESPN NBA as the independent Phase 2 source;
4. test PBP period-score reconstruction against final team scores;
5. then design explicit field mappings and canonical identity crosswalks.

A successful pilot is permission to begin the next validation step, not permission to launch a season-wide backfill or forecasts.


## First raw pilot execution — 2026-12-28

The first CI pilot successfully downloaded and immutably archived all three raw assets. For the selected date window it observed:
- 289 schedule games, all FINAL;
- 7,699 player-boxscore rows and 578 team-boxscore rows;
- all 289 games flagged as having player and team boxscores in the schedule master;
- no duplicate player-game or team-game keys;
- exactly two distinct team IDs for every game.

The first player-minute audit found 1,255 explicit DNP rows, 150 rows with blank/zero minutes and no explicit participation status, and 16 minute strings not understood by the initial parser. This correctly held normalization closed. The audit now recognizes ISO-8601 duration strings and records representative ambiguous/invalid rows for the next pass. The pilot must be rerun before any decision about player participation semantics.

The CI run stores the SQLite raw archive only on the ephemeral runner; it publishes the metadata report and download manifest, not bulk source data. For a persistent local archive, run the same pilot script locally as described above.


## Player-minute and participation semantics — second audit pass

The initial 1,405 blank-minute player rows were not all an unknown state. The comment values split into explicit source statuses: DNP, DND and NWT. The audit now reports these separately rather than merging them:
- DNP — did not play;
- DND — did not dress;
- NWT — not with team.

The remaining 16 non-canonical minute strings have the form M:60 (for example 13:60). The audit preserves the raw string, records it as a rounding-overflow case, and keeps the player layer in review status. It does not silently convert M:60 to the next whole minute. The next validation compares these rows with the independent ESPN boxscore source before any canonical minutes mapping is approved.


### Final audited counts for this pilot window

The refined second-pass audit classifies all 1,405 blank-minute rows explicitly:
- 1,255 DNP;
- 139 DND;
- 11 NWT;
- 0 blank-minute rows without an explicit status.

Among rows with minute values, 6,278 use ordinary MM:SS and 16 use M:60. The 16 are retained as raw values and flagged as rounding overflow; they are not converted. The player audit therefore remains PARTIAL_SEMANTIC_REVIEW_REQUIRED, while the schedule and team audits pass. This is a measured data-quality issue, not a reason to discard the entire source.

CI run: https://github.com/sheed93/nba-totals-lab/actions/runs/52344043935


## Phase 2 — exact-ID ESPN minute cross-check

The next narrow validation is not a season backfill. It downloads three 2024-25 ESPN/SportsDataverse Parquet assets:
- `player_box_2025.parquet` from release tag `espn_nba_player_boxscores`;
- `nba_schedule_crosswalk_2025.parquet` from `nba_crosswalk`;
- `nba_player_crosswalk_2025.parquet` from `nba_crosswalk`;
- `nba_team_crosswalk_2025.parquet` from `nba_crosswalk`.

The cross-check joins NBA Stats game/player IDs to ESPN IDs only through these crosswalks. It preserves `match_method` and `match_confidence`, refuses ambiguous mappings and duplicate ESPN player-game rows, and never uses names as join keys. The player crosswalk itself includes `exact_name` as its matching method, so it is treated only as a candidate mapping: the mapped ESPN team ID must also agree with the independent NBA-to-ESPN team crosswalk and the actual ESPN player-box team ID.

For each of the 16 M:60 NBA Stats rows in the pilot date window, it compares ESPN Float64 minutes and player points, rebounds, assists, steals, blocks, 3PM and 3PA. A result where ESPN minutes equal the next whole minute is labeled `ESPN_MATCHES_ROUNDED_UP_CANDIDATE`; this is evidence for review, not an automatic correction or source winner. Team-ID corroboration is a prerequisite before player statistics are compared. Any mismatch stays explicit.

The ESPN raw files and manifests are appended as raw payloads to the same JUPITER SQLite archive. No normalized player facts are written. The CI workflow publishes the cross-check report and both source manifests; the SQLite file remains ephemeral in CI.

Run locally after both source bundles are present:

```bash
python scripts/jupiter_download_espn_crosscheck.py
python scripts/jupiter_espn_m60_crosscheck.py \
  --ingested-at-utc "<ISO-8601 UTC timestamp>"
```


## Full-season 2024-25 M:60 cross-check — completed 2026-12-28

The anomaly scan was expanded from the initial 289-game window to every regular-season game in ending-year 2025. It found 50 NBA Stats player rows with M:60 minutes.

All 50:
- map to one ESPN game and one ESPN athlete through the published crosswalks;
- pass team-ID corroboration: NBA team -> ESPN team crosswalk, player crosswalk team membership, and the actual ESPN player-box team ID;
- have ESPN Float64 minutes equal to the next whole minute;
- have matching points, rebounds, assists, blocks, 3PM and 3PA.

One of the 50 has a steals disagreement: NBA Stats records 2, ESPN records 1 (NBA game ID 0022400802, NBA player ID 1630572; ESPN game ID 401705368, athlete ID 4278580). This is retained as a field-level conflict, not averaged or resolved automatically.

The player crosswalk method for these records is `exact_name` with reported confidence 1.0; the team crosswalk method is `game_dates` with reported confidence approximately 0.988. Both methods and confidence values are preserved. Team corroboration passes, but the source crosswalks remain evidence, not canonical identity authority.

CI: https://github.com/sheed93/nba-totals-lab/actions/runs/52348919353

**Decision:** the 2024-25 evidence strongly supports interpreting M:60 as a rounded-up minute display for this provider/season. JUPITER has not applied a global normalization rule, written normalized facts, or selected a winning source. The single steals conflict remains open for a targeted play-by-play/third-source review.


## ESPN cross-check execution

The next controlled CI pass downloads five ESPN assets for the 2024-25 ending-year season:
- ESPN player boxscores;
- ESPN team boxscores;
- NBA↔ESPN schedule crosswalk;
- NBA↔ESPN player crosswalk;
- NBA↔ESPN team crosswalk.

The comparison is exact-ID only. The NBA schedule/game and player/team crosswalks must agree on the ESPN team ID, and the ESPN player-box row must independently carry that same team ID. Ambiguous mappings, duplicate ESPN player-game rows, missing rows and statistic disagreements remain explicit review outcomes.

The first target is every NBA Stats M:60 row in the 2024-25 regular season, with a separate count for the original 2024-10-22 to 2024-11-30 pilot window. The report also compares points, rebounds, assists, steals, blocks, 3PM and 3PA. A candidate minute rounding match is evidence for review only; it does not rewrite the NBA Stats value or select a winning source.

The CI runner archives the four exact ESPN raw assets into the same SQLite archive as the NBA Stats pilot. In CI that archive is ephemeral. The JSON report and source manifest are published as workflow artifacts; a persistent local archive requires running the documented scripts locally.


## Team-level steals reconciliation — completed 2026-12-28

For all 50 game-team pairs containing an M:60 player row, JUPITER compared NBA Stats team boxscores and ESPN team boxscores, and independently summed player steals within each provider.

- 49/50 affected team-game pairs reconcile: NBA team steals = ESPN team steals, and each provider's player sum equals its own team boxscore.
- One conflict remains for NBA game 0022400802 / team 1610612759 (ESPN game 401705368 / team 24):
  - NBA Stats team box: 12 steals; NBA player sum: 12.
  - ESPN team box: 11 steals; ESPN player sum: 11.
  - The player-level difference is NBA Stats 2 vs ESPN 1 for player 1630572 / ESPN athlete 4278580.

Both providers are internally consistent for this game, but disagree with each other by one team steal. JUPITER therefore does not choose a winner. The conflict is now isolated to a specific player, game and field and is ready for event-level play-by-play review.

CI: https://github.com/sheed93/nba-totals-lab/actions/runs/52349486336


### Crosswalk and comparison quality controls

The ESPN exact-ID comparison now reports, separately for schedule, player and team crosswalks:
- missing source or target IDs;
- missing match method or match confidence;
- invalid or out-of-range match confidence;
- duplicate exact pairs versus genuinely ambiguous one-to-many mappings.

Duplicate copies of the same ID pair are measured but do not create a false ambiguity. Multiple target IDs for one source ID block the join. The comparison also requires the ESPN player-box team ID to agree with both the player crosswalk's ESPN team and the NBA-to-ESPN team crosswalk. An ESPN DNP flag against a nonzero NBA minutes row is retained as a participation conflict.

Integer statistics compare by numeric value, so 18 and 18.0 are equivalent. Missing or nonnumeric values remain incomplete rather than being forced to zero. These checks do not promote a source or normalize a canonical fact.


### Team-level consistency check

The ESPN Phase 2 bundle also includes the 2024-25 team boxscore asset. For every NBA Stats game containing an M:60 player row, JUPITER uses the NBA Stats schedule's home and away team IDs to require both expected team-game rows. It then compares team steals across NBA Stats and ESPN and checks each provider's player-level steals sum against its own team boxscore. Missing player values, missing team rows, duplicate team rows, missing schedule pairings and source disagreements remain separate outcomes. Partial player sums cannot pass as reconciled.

Steals are selected as the first team-level control because the ESPN team-box documentation identifies historical turnover and rebound anomalies, including season-specific repairs. Those fields are deliberately not the first cross-source reconciliation target. The pilot window is 2024-25; the documented 2002-2012 turnover and 2007-08 rebound issues are retained as future historical mapping constraints.


### Schedule-master pin refresh — 2026-12-28

The first pilot's schedule master was an older compiled snapshot. The upstream repository subsequently rebuilt it from the raw `scheduleleaguev2` store, replacing a frozen/incomplete R-era schedule family. The rebuild documents 42,291 games across 31 seasons, including previously missing 2023-24 and 2024-25 schedules and 90 omitted 2022-23 playoff/play-in games, with no duplicate game IDs.

JUPITER now pins the rebuilt master to upstream commit `344a1e8391a12f2acb446c8f56f4197f8f840226` and Git blob SHA-1 `8a65d70bb02ff46643868515eff2659dbc97e1a1`. The old pin `773e70166b30a8685eb7464662b4b454ee482d6e` is retired. The 2024-25 pilot must be rerun against this corrected schedule denominator before any coverage conclusion is reused.


The team-steals consistency audit is intentionally limited to games containing one of the identified M:60 rows. It uses the NBA Stats schedule as the expected two-team denominator, not the set of team rows that happen to be present. The runner passes the full season player and team tables into the audit; the audit narrows by exact game/team IDs. This prevents missing opponent rows from disappearing from the denominator.


The team-steals report stores each provider's player-row count, missing player-ID count, duplicate player-game key count, missing steals count and complete-only sum. Fractional, non-finite or missing steals values are treated as incomplete; no integer truncation or partial summation is allowed to produce a false reconciliation.


### Participation-aware team aggregation

Player-to-team reconciliation now distinguishes played rows from explicit non-participation. NBA Stats DNP/DND/NWT comments and ESPN did_not_play flags are retained as explicit exclusion evidence; zero-minute rows are not added to a team total. A positive-minutes row that is simultaneously marked DNP is a participation conflict. Missing minutes with no reliable status remain unknown and block a complete sum. This avoids treating null DNP statistics as missing played-player statistics or silently filling them with zero.


## First ESPN comparison findings — 2026-12-28

The first full-season 2024-25 exact-ID pass found 50 NBA Stats M:60 player rows: 16 in the initial October 22–November 30 pilot window and 50 across the complete 2024-25 regular-season file. ESPN comparison outcomes were 49 MINUTES_AND_PLAYER_STATS_MATCH and one MINUTES_MATCH_WITH_PLAYER_STAT_CONFLICTS; the only player-stat conflict was steals.

The team-steals control covered 96 expected game-team pairs across the games containing those M:60 rows:
- 92 pairs reconciled across provider team boxscores and each provider's complete played-player sum;
- 3 pairs remain incomplete because ESPN has one row with unresolved participation/minutes semantics in each case (no missing player IDs or steals values in the played rows);
- 1 pair is a source conflict.

The source conflict is Spurs vs Detroit, NBA Stats game 0022400802 / ESPN game 401705368. For San Antonio, NBA Stats reports 12 team steals and its player rows sum to 12; ESPN reports 11 and its player rows sum to 11. Both providers are internally consistent, but disagree with one another.

The initial play-by-play probe found 20 NBA Stats steal-flag events versus 19 ESPN steal-flag events in that game. NBA Stats has two target-player steal candidates, while ESPN has one explicit steal_player_id credit. The shared candidate is at 4th-quarter 3:29. NBA Stats has an additional target-player candidate at 4th-quarter 9:50. This is evidence of where to investigate, not proof of which source is correct. The next probe preserves all events at both clock points from both providers so the 9:50 context can be inspected before any resolution.


## Final targeted conflict review — 2026-12-28

The corrected commit-pinned schedule master was used for the latest full-season run. The 50 M:60 player rows occur across 48 distinct games. The team audit therefore checks both teams in each affected game: 96 game-team pairs.

- 92 pairs fully reconcile across team boxscores and player steals sums.
- 3 pairs are marked incomplete because one ESPN roster row has UNKNOWN participation status. The player ID and steals fields are present, but JUPITER will not assume that row did or did not play.
- 1 pair remains a genuine source conflict: NBA Stats 12 team steals / 12 player-sum steals; ESPN 11 / 11.

### Play-by-play evidence for the open conflict

The targeted PBP schema probe found:
- NBA Stats PBP: 501 events in the target game, 28 rows involving the player, 2 credited steals.
  - Q4 09:50 — `Mamukelashvili STEAL (1 STL)`, action 701.
  - Q4 03:29 — `Mamukelashvili STEAL (2 STL)`, action 642.
- ESPN PBP: 476 events in the target game, 37 rows involving the player, 1 credited steal.
  - Q4 03:29 — Cade Cunningham bad-pass turnover, with Sandro Mamukelashvili credited as the stealer.

The Q4 03:29 event is represented in both feeds. NBA Stats contains one additional credited steal event at Q4 09:50 that is not credited to the player in the ESPN PBP sample. Each provider's PBP agrees with its own player/team boxscore. The evidence confirms a real cross-provider event discrepancy but does not establish which provider is correct.

The conflict is now registered in `data/jupiter_1_2_source_conflicts.json`, with schema `schemas/jupiter_source_conflict.schema.json`. Both source values remain intact; no canonical value or normalization override is applied.

Latest PBP run: https://github.com/sheed93/nba-totals-lab/actions/runs/52351424927
Regression tests: 260 passed in run https://github.com/sheed93/nba-totals-lab/actions/runs/52352783562

Raw PBP and boxscore archives are still ephemeral CI-only. The committed conflict ledger stores evidence metadata, not the bulk Parquet payloads.


The latest diagnostic pass adds representative rows for the three unresolved ESPN participation cases and clock-aligned play-by-play context for both 4th-quarter candidate times (9:50 and 3:29). The NBA Stats and ESPN PBP event counts are retained as source observations; no player-credit attribution is inferred from generic event text. The PBP report remains raw evidence only.


The play-by-play follow-up uses a five-second clock tolerance around the two candidate 4th-quarter events. This is a context window only, not an event match rule: every nearby row is retained with its source-native event fields and the target clock(s) it falls near. Exact event equivalence still requires event semantics and player-credit evidence, not clock proximity alone.


### Event-level context for the open steals conflict

The five-second clock-window report now shows the sequence around the disputed 4th-quarter event:
- NBA Stats at 9:50: Fontecchio lost-ball turnover, followed by a Mamukelashvili steal flag.
- ESPN's nearby sequence: Beasley miss at 9:53, Mamukelashvili defensive rebound at 9:51, then Vassell miss at 9:47. No corresponding turnover or steal-credit row appears in that five-second window.
- At 3:29, both sources record the Cunningham bad-pass turnover and Mamukelashvili steal; ESPN has an explicit steal_player_id.

This narrows the one-steal discrepancy to an event present in the NBA Stats feed but not represented as a steal/turnover in ESPN's nearby sequence. It remains an unresolved source discrepancy, not an adjudication.

The three remaining incomplete team sums are each caused by an ESPN player row with did_not_play=false, minutes=null and steals=0. JUPITER now maps those exact ESPN athlete IDs through the published player crosswalk to the NBA Stats player-game row. The result is diagnostic only: it will report whether NBA Stats records positive minutes, explicit non-participation, no matching row or an ambiguous mapping. It will not silently change ESPN participation status or force the team sum to pass.


The exact-ID participation diagnostic is now wired to the ESPN→NBA player crosswalk. For each ESPN row with unknown participation, JUPITER checks the corresponding NBA Stats player-game row and reports explicit nonparticipation, positive NBA minutes, missing/duplicate row or ambiguous crosswalk. This is a diagnostic only; the ESPN sum remains incomplete until the ESPN-side participation evidence is resolved. The regression suite now contains 267 tests covering this logic.


### Whole-minute versus MM:SS precision

ESPN player-box minutes are exposed as Float64 but originate from integer display-minute values in the raw ESPN payload. NBA Stats stores MM:SS. JUPITER therefore no longer counts a raw-format difference as a minute mismatch. The full-season report separately measures exact decimal matches and candidate matches under floor, nearest-half-up and ceiling whole-minute interpretations. It does not select a rounding convention until the observed distribution and provider semantics support one. The M:60 cases remain a separate, explicit rounding-overflow diagnostic.


## Full-season player reconciliation findings — 2024-25

The full-season exact-crosswalk pass matched 32,515 NBA Stats player-game-team rows to ESPN rows. No duplicate NBA player-game-team keys were found. The player-stat comparison found five disagreements:
- 2 assists disagreements involving two players in the same OKC team-game (the two values are offset by one);
- 2 blocks disagreements involving two Phoenix players in one game;
- 1 steals disagreement for Mamukelashvili in Spurs vs Detroit.

All other compared counting fields matched when both providers supplied a value. No values were normalized or selected as canonical.

Minutes require a separate precision interpretation. ESPN supplied 26,306 integer-minute values and 6,209 missing values; NBA Stats supplied 26,256 ordinary MM:SS values, 50 M:60 values and 6,209 missing values. Of the 25,804 ordinary rows where ESPN had whole minutes and NBA Stats had MM:SS, 25,744 match the nearest-half-up candidate, 12,643 match floor and 13,161 match ceiling (candidate counts overlap). There are no rows outside all three whole-minute candidates. All 50 M:60 rows match the NBA next-minute candidate. The rounding convention is not yet selected.

The published player crosswalk method counts are 32,497 exact_name, 19 espn_id_carry and 18 name_order. Joins remain ID-based at runtime; the 18 name_order mappings are surfaced for explicit review rather than treated as unquestioned canonical identity.


The player crosswalk audit now distinguishes a true repeated mapping within the same ESPN team context from the same NBA↔ESPN player identity appearing across multiple team contexts (for example, a trade). Only the former counts as a duplicate exact pair; the latter is retained as a separate context-repetition diagnostic. The report also preserves unmatched crosswalk rows and missing/invalid confidence rather than silently dropping them.


A reverse-direction coverage audit is now included in the full-season player comparison. In addition to starting from NBA Stats player-game rows, it starts from every ESPN player-game row and requires an NBA game/player/team crosswalk plus a unique NBA counterpart. This makes ESPN-only rows, missing crosswalks, team disagreements and duplicate ESPN player-game-team keys visible instead of allowing the NBA-led join to hide them.
