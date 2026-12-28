# JUPITER 1.2 — Public historical source candidate audit

## Candidate
- Repository: https://github.com/NocturneBear/NBA-Data-2010-2024
- Declared repository license: MIT (LICENSE inspected).
- README documents regular-season and playoff player boxscores plus team-game totals, with coverage described as 2010–2024.
- This is a **schema-reviewed candidate**, not a legally cleared or operationally activated provider. The repository's MIT license does not by itself establish rights in underlying NBA-origin data or commercial reuse.

## Fields observed in source schemas
Player rows document game/date/team/player identifiers, minutes, points, rebounds, assists, steals, blocks, turnovers, field-goal and free-throw attempts/makes, three-point attempts/makes and plus-minus. Team totals document game/team identifiers, date, matchup, final points and team boxscore statistics.

The source does not document quarter scores, player availability history, transactions, injury timestamps, or source publication/correction timestamps.

## Pilot findings from the inspected CSV sample
1. Player rows include comment values such as DNP - Coach's Decision; those rows have blank minutes and zero counting stats. These must be classified as DNP, not treated as a played performance with zero points.
2. Player file sample game IDs look like 21000112, while team totals use IDs like 0022201230. No cross-resource join is permitted until the complete files establish the encoding and a verified crosswalk.
3. Player game_date is a calendar-date string, not a verified UTC tipoff timestamp. It cannot be silently promoted to exact UTC game time.
4. The sample schema has no publication/update timestamp. This limits point-in-time replay and makes this source unsuitable as the sole source for revision-aware historical truth.
5. Quarter/period scoring is absent from the documented resources.

## Decision
**Keep as a free-to-access technical pilot candidate; do not enable normalized production ingestion yet.**

The first pilot should be limited to a small, fixed date window after acquiring the complete CSV through a permitted download route. Preserve original bytes and hash them. First run raw import and schema/quality audits only. Then verify:
- full-file row counts, date range, duplicate (game, player) records and missing identifiers;
- DNP / inactive / played semantics and blank-vs-zero rules;
- game ID formats and exact matching between player and team resources;
- season/team/player ID stability and required identity crosswalks;
- whether team totals contain exactly one row per side for each game;
- licensing and permitted use for the intended project.

No full-season backfill, model calculation, or forecast release follows automatically from a successful raw import. Period scores and point-in-time revision data must come from additional independently audited sources.

## Sources
- Repository README and schemas: https://github.com/NocturneBear/NBA-Data-2010-2024
- Repository license: https://github.com/NocturneBear/NBA-Data-2010-2024/blob/main/LICENSE
- Inspected sample CSVs: regular_season_box_scores_2010_2024_part_1.csv and regular_season_totals_2010_2024.csv
