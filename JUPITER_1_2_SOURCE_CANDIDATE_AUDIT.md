# JUPITER 1.2 — Public historical source candidate audit

## Preferred free private-research pilot: SportsDataverse / hoopR NBA Stats
- Data repository: https://github.com/sportsdataverse/hoopR-nba-stats-data
- Data-use statement: https://github.com/sportsdataverse/sportsdataverse-data/blob/main/DATA-USE.md
- The publisher states its compilation is CC BY 4.0 and private/personal/academic research downloads and analysis are free without permission from SportsDataverse. Attribution is required: Data: SportsDataverse (sportsdataverse.org), CC BY 4.0.
- Critical boundary: SportsDataverse explicitly says upstream provider terms apply separately and it cannot grant rights held by the NBA or other upstream providers. This is suitable as the first **private research technical pilot**, not a blanket commercial/public-display clearance.
- README coverage: player and team boxscores from 1994 to current; schedules, play-by-play and possessions from 1997 to current. Release assets are versioned and can be replaced when seasons are rebuilt; record the release tag, asset URL, update time and SHA-256.

### Why it is the preferred pilot
It offers several complementary resources in one documented ecosystem: player boxscores, team boxscores, schedules, play-by-play and possessions. This is a much better first research source than relying on player logs alone. Play-by-play can potentially support quarter/period reconstruction, while the schedule provides a denominator candidate. Each capability still requires sample-level validation.

### Activation status
No assets have been downloaded into JUPITER. No adapter is enabled. No sample hashes, mappings, identity crosswalks or coverage counts have been verified. The profile is a candidate record, not evidence of an imported archive.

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
Start with SportsDataverse, season 2024-25, and a small fixed date range. Preserve exact original bytes and hashes. The first pass is raw import plus schema/quality audit only. Verify:
- asset release tag, URL, last-updated time, digest and declared attribution;
- exact columns, data types, row counts, date ranges and duplicate keys;
- game, team and player identifier stability and crosswalks;
- player rows versus team totals, including DNP/zero/null semantics;
- one schedule row per expected game and postponed/cancelled/revised statuses;
- whether play-by-play reconstructs period and final scores consistently;
- publication/correction timestamps and whether point-in-time replay is possible.

Do not run a full-season backfill or model calculations until the pilot passes. No forecast release follows automatically from a successful import. Keep NocturneBear as an independent comparison source only after its ID and semantic differences are resolved.
