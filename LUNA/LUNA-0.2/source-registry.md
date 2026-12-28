# LUNA 0.2 — Source Registry & Media Monitoring

**Purpose:** define a practical, evidence-ranked map of public NBA information sources. This is a source strategy and operating specification, not a claim that every source is already connected or continuously monitored.

## 1. Source tiers

### Tier A — First-party / authoritative
Use these to establish facts whenever possible.
- NBA official injury report: https://www.nba.com/players/injury-report
- NBA stats and glossary: https://www.nba.com/stats
- Official NBA team websites, roster/transactions, game notes and press releases.
- Official team/player/coach media availability and verified team social accounts.
- Official NBA schedule, box scores and play-by-play.

Best for: availability, official status, transactions, lineup confirmation, schedule, measured game data, attributed statements.

### Tier B — Established reporting
Use for early discovery, context and corroboration; confirm consequential claims against first-party sources where possible.
- ESPN NBA: https://www.espn.com/nba/
- The Athletic NBA: https://www.nytimes.com/athletic/nba/
- The Ringer NBA: https://www.theringer.com/nba
- NBC Sports / Rotoworld: https://www.nbcsports.com/fantasy/basketball/player-news
- RotoWire NBA: https://www.rotowire.com/basketball/
- Reuters Sports: https://www.reuters.com/sports/
- Associated Press Sports: https://apnews.com/hub/nba
- Local beat reporters with a verifiable publication, named author and track record.

Best for: injury context, role/rotation reporting, coach comments, locker-room developments, tactical context, credible early reporting.

### Tier C — Direct media and long-form
- NBA and franchise YouTube channels.
- Full press conferences, postgame interviews and media availability.
- Player/coach podcasts and interviews where the speaker and recording are identifiable.
- NBA TV and established broadcaster interviews.

Best for: exact statements, context, tone only when directly observable and relevant, clarification of role/strategy. A transcript or clip must retain its source and timestamp.

### Tier D — Public social and community signals
- X: https://x.com/
- Bluesky: https://bsky.app/
- Instagram: https://www.instagram.com/
- TikTok: https://www.tiktok.com/
- Reddit NBA and team communities: https://www.reddit.com/r/nba/
- Public fan forums and public creator discussions.

Best for: topic discovery, emerging narratives, fan reaction, breadth and speed of discussion. Not a fact authority. Community sentiment is not equivalent to player/team sentiment or objective team morale.

### Tier E — Statistical cross-check
- NBA Stats: https://www.nba.com/stats
- Basketball Reference: https://www.basketball-reference.com/
- PBP Stats: https://www.pbpstats.com/
- Official box scores and play-by-play.

Best for: validating whether a proposed contextual mechanism appears in minutes, lineups, pace, efficiency, usage, shot profile or other on-court measures.

## 2. Initial platform access assessment

### X
Official documentation: https://docs.x.com/x-api/posts/search/introduction and https://docs.x.com/x-api/getting-started/pricing
- Recent search covers the latest seven days; full archive access is a separate paid access path.
- Pay-per-use pricing applies; cost must be monitored before broad polling.
- Good candidate for curated account lists, reporter/team/player searches, injury and lineup alerts, and topic-volume tracking.
- Do not assume unrestricted free access or scrape around access controls.

### Bluesky
Official docs: https://bsky.network/docs/protocol-services/ and https://bsky.network/docs/jetstream/
- Public app endpoints and public event streams are documented.
- Jetstream can provide filtered public events over WebSocket.
- Smaller and differently composed audience than X; treat it as a distinct sample, not a representative proxy for all NBA fans.

### Reddit
Official terms: https://redditinc.com/policies/data-api-terms
Developer access guidance: https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data
- API access is subject to approval, rate limits and terms.
- Commercial use requires Reddit's permission / separate agreement where applicable.
- Do not scrape or bulk-export around restrictions.
- Until permission is established, use manually reviewed public links for discovery only; do not build an automated Reddit ingestion dependency.

### Instagram and TikTok
- Treat as discovery and direct-media surfaces, not assumed open firehoses.
- Use authorized platform interfaces, permitted embeds, official accounts, and links to original posts.
- Avoid scraping private, gated, or access-controlled content.
- Reposts and clipped video must be traced back to the original source where possible.

### YouTube
- Prefer official NBA/team channels and full-length interviews.
- Store video URL, channel, publication time, speaker, relevant timestamp and transcript provenance.
- Captions/transcripts are not guaranteed to exist or be complete. Do not present generated transcripts as exact quotations without verification.

## 3. Source record fields

Each source record should include:
- source_id, platform, publisher/account, author/handle where known
- source_tier and source_class
- canonical URL / platform object ID
- published_at and collected_at
- language and content type
- primary/secondary status
- verification state
- original-source / repost relationship
- access method and terms review date
- known coverage bias and limitations

## 4. Curated account strategy

Build and maintain separate lists:
1. Official NBA and all 30 franchises.
2. Official team PR and communications accounts.
3. Named national NBA reporters.
4. Named local beat reporters for each franchise.
5. Established NBA newsrooms and broadcasters.
6. Player/coach accounts only where identity is verified.

A list membership is not an endorsement of every post. Account reliability is assessed per claim and over time. Never infer reliability solely from follower count or verification badge.

## 5. Social trend measurement

For each topic/entity/time window, calculate separate descriptive features:
- unique authors, not just post count
- original posts vs reposts/quotes/replies
- independent source clusters
- engagement velocity, normalized by account baseline where available
- topic growth vs its own recent baseline
- language and geography where responsibly available
- stance distribution (positive / negative / neutral / mixed / unknown)
- evidence-backed claim count vs speculation
- source-tier mix
- spam, duplicate and coordinated-amplification flags

Do not combine these into a single "public mood" score until the measure has been validated. Do not infer the private mental state, motivation, or locker-room mood of players from fan sentiment.

## 6. Editorial and legal safeguards

- Follow each platform's current terms, API limits, privacy rules and applicable law.
- Do not collect private messages, private accounts, sensitive personal data, or private health information.
- Injury status should come from official reports or appropriately attributed reporting; never infer a diagnosis.
- Keep short factual summaries and source links rather than republishing copyrighted articles or large post collections.
- Re-check platform terms and pricing before implementation; they can change.
- Keep a human review path for high-impact claims.
