# JUPITER — Historical Provider Evaluation (2026-12-28)

## Decision

Use a multi-source architecture. Sportradar NBA API is the first paid-source pilot candidate; SportsDataIO is the independent commercial comparison; ESPN is a reference source already used by the project; NBA Stats is supplementary only after access, stability and permitted-use review. Do not bind the canonical database to one provider. Run field-level proof-of-coverage and rights review before ingestion. No provider is currently connected or licensed.

## Candidate A — Sportradar NBA API

Official docs:
- Historical data: https://developer.sportradar.com/basketball/docs/nba-ig-historical-data
- NBA API overview: https://developer.sportradar.com/basketball/reference/nba-overview
- API basics: https://developer.sportradar.com/basketball/docs/nba-ig-api-basics
- B2B/API security: https://developer.sportradar.com/getting-started/docs/how-our-apis-work

Documented characteristics:
- Historical NBA statistics are available back to the 2013 season.
- 2017 is the transition to official NBA data.
- Play-in coverage starts in 2019; In-Season Tournament coverage starts in 2023.
- Season schedule and game summary/boxscore feeds can be used to retrieve player-game
  statistics game by game.
- Historical season feeds include player and team seasonal statistics.
- Daily injury, transfer and change-log feeds are listed among historical-capable feeds.
- Historical data may be enhanced; some statistics may be unavailable in older seasons
  or API versions. Past-season changes can be monitored through the daily change log.
- The current documentation confirms a game boxscore feed with top-level team scores by
  quarter, and describes the broader API as providing schedules, player/team statistics,
  injuries, transactions, substitutions and live event data.
- Official documentation is clear that authentication is required; exact subscription
  tiers, backfill rights, archival retention and downstream commercial rights still need
  written confirmation.
- API authentication is required. Provider documentation describes a B2B service;
  credentials must be kept server-side.

JUPITER interpretation:
- Strong candidate for a consistent, officially sourced player-game archive from 2013
  onward, but it does not by itself supply a complete pre-2013 history.
- Need a pilot proving actual player-game boxscore fields, injury-history granularity,
  transaction effective/publication timestamps, player identity stability, correction
  handling and price/licensing terms.
- Do not assume that a historical injury feed is equivalent to a complete immutable
  archive of every past injury-report snapshot; verify exact historical snapshot depth.

## Candidate B — SportsDataIO

Official docs:
- NBA API docs: https://sportsdata.io/developers/api-documentation/nba
- Historical data integration: https://sportsdata.io/help/historical-data-integration-guide
- NBA confirmed coverage: https://sportsdata.io/nba-confirmed-coverage

Documented characteristics:
- API exposes player game logs by season and player game stats by date, alongside
  final boxscores and player/team season stats.
- SportsDataIO Vault provides prior-season data, with access enabled by its staff /
  account settings and sales process.
- Historical coverage varies by year and data point; some metrics may be missing or
  partially populated.
- Historical rosters are overwritten each season; provider documentation recommends
  using player statistics to identify which team a player recorded stats for.
- SportsDataIO's historical integration guide states that its archive retains captured
  past live coverage, but does not retain prior record versions, correction logs or
  point-in-time snapshots; historical records are treated as stable after the season.
- The provider states its historical archive covers more than ten years generally;
  NBA coverage page advertises historical season stats/boxscores back to 2008-09 and
  play-by-play from 2014-15 onward. Exact endpoint-level availability must be verified.

JUPITER interpretation:
- Useful comparison candidate for player-game boxscores and a longer advertised NBA
  archive window. Its stated lack of historical record-version snapshots is a major
  limitation for JUPITER's exact as-of replay requirement; preserve our own raw captures
  prospectively if its license permits.
- The overwritten roster limitation means it cannot be treated as a standalone
  historical roster-stint database.
- Verify Vault entitlement, full historical player-game coverage, source timestamps,
  transaction/injury snapshots and terms before adapter implementation.

## Candidate C — NBA Stats

Reference:
- Community-maintained endpoint documentation for PlayerGameLog:
  https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/playergamelog.md

JUPITER interpretation:
- Potential NBA-native cross-check and supplementary source.
- The cited endpoint wrapper is community-maintained documentation, not an NBA
  service-level agreement or data license.
- Do not rely on it as the only production ingestion route. Test availability,
  throttling, response stability, historical depth and permitted use separately.

## Required proof-of-coverage pilot

Before selecting a provider, retrieve a small, representative sample:
- One recent regular-season month.
- One season from the 2010s.
- One season from the 2020s.
- One playoff sample.
- One player with a mid-season trade.
- One player with a documented injury/return timeline.

For each sample, record:
1. schedule games expected vs games returned;
2. player-game rows expected vs returned, including DNP and zero-minute handling;
3. field-level null rates;
4. player/team/game ID consistency and crosswalk failures;
5. corrections, source update times and whether old payload versions can be replayed;
6. injury and transaction event effective times vs publication times;
7. endpoint rate limits, pagination and backfill cost;
8. written licensing rights for storage, derived features, model training, display and
   commercial use.

## Source selection rule

Choose the provider only after a written comparison of data coverage, timestamp fidelity,
identity quality, historical depth, update cadence, operational reliability, total cost
and contractual rights. Provider-specific IDs remain crosswalks; internal JUPITER UUIDs
remain canonical. Keep raw provider payloads isolated and immutable.

## Current status

Research completed; no provider credentials or subscription are assumed. No historical
records have been downloaded or ingested from these providers. The source registry
therefore remains UNCONFIGURED.