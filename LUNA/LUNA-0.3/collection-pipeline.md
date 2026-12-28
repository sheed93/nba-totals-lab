# LUNA 0.3 — Collection Pipeline

**Release type:** implementation-ready engineering specification  
**Operating mode:** controlled, read-only ingestion; human review for consequential signals.  
**Not included:** JUPITER integration or automatic game-total adjustment.

## 1. Pipeline design

```text
SOURCE ADAPTERS
  Official NBA/team | News/RSS | X API | Bluesky Jetstream
  YouTube/press links | approved Reddit access (optional)
          |
          v
INGESTION GATE
  auth / terms / rate limits / source allowlist
          |
          v
RAW EVENT STORE (immutable)
  source payload reference + timestamps + checksum
          |
          v
NORMALIZATION
  common envelope + entity resolution + language
          |
          v
DEDUPLICATION & CLUSTERING
  canonical URL / platform ID / text similarity / event cluster
          |
          v
RELEVANCE FILTER
  NBA entity + game window + module + source tier
          |
          v
EVIDENCE REVIEW QUEUE
  verify / reject / conflict / request corroboration
          |
          v
QUALIFIED SIGNAL REGISTER
```

## 2. Adapter contract

Every adapter must implement:
- `healthcheck()`: credentials, endpoint reachability, last successful poll/heartbeat.
- `fetch(cursor, since, limit)`: bounded retrieval using official interface only.
- `normalize(item)`: map source payload to common event envelope.
- `checkpoint(cursor)`: persist safe resume point only after durable write.
- `respect_limits()`: rate-limit and backoff handling.
- `delete_or_tombstone(source_id)`: process source deletion where required by platform terms and retention policy.

Adapters must be isolated. A failure in one platform must not stop other source families.

## 3. Collection modes

- **Scheduled polling:** official injury reports, team news pages, RSS/news feeds, and permitted search endpoints.
- **Event stream:** Bluesky Jetstream with narrow collection/account filters; reconnect with cursor and idempotent writes.
- **API search:** X recent search / filtered stream through authorized API access; queries must be curated and cost-capped.
- **Manual evidence capture:** press conference links, video timestamps, articles, and social leads when automation is unavailable or disallowed.

Do not scrape gated platforms or bypass authentication, rate limits, robots controls, paywalls, or terms. Prefer RSS, official APIs, public feeds, and direct source links.

## 4. Suggested initial adapter priority

1. Official NBA injury report and official team updates — highest factual value.
2. NBA/team schedule, box score and play-by-play — reference data.
3. Established news RSS / publisher feeds — broad coverage at low ingestion complexity.
4. X API — curated reporter/team/player monitoring, subject to per-resource cost controls.
5. Bluesky Jetstream — public social discovery, narrow filtered ingestion.
6. YouTube metadata and official channel uploads — discovery; transcript extraction only where permitted.
7. Reddit — defer automated ingestion until commercial permission and terms are confirmed.

Instagram and TikTok remain link-based/manual discovery in this release; no unofficial scraping.

## 5. Reliability and resilience

- At-least-once delivery is assumed; every write must be idempotent.
- Persist cursor only after raw record is durably stored.
- Use exponential backoff with jitter for transient errors; stop and alert on authentication/permission failures.
- Maintain dead-letter queue with failure reason and replay capability.
- Record adapter lag, request count, errors, returned item count and estimated API cost.
- Keep source-specific quotas; no unbounded polling.
- Use UTC internally; preserve source timezone and original timestamp.
- Record content edits/deletions and platform tombstones where available.

## 6. Storage layers

### Raw store
Immutable source event metadata and a permitted minimal payload/reference. Retain raw text only as allowed by the source's terms. Do not assume all social content can be stored indefinitely.

### Normalized store
Common event envelope, entity links, source provenance, dedupe cluster and processing status.

### Qualified store
Only reviewed signal records that satisfy LUNA evidence standards.

### Audit store
Adapter runs, reviewer decisions, corrections, rejections, model versions and deletion requests.

## 7. Minimum operational metrics

- Source availability / adapter uptime
- Collection lag (published_at → collected_at)
- Ingestion success and retry rates
- Duplicate and near-duplicate rates
- NBA relevance precision on reviewed sample
- Entity-resolution error rate
- Source coverage by team and module
- Cost per 1,000 records and per qualified signal
- Human review time per qualified signal

## 8. Security and governance

- Secrets only in environment/secret manager; never commit tokens.
- Least-privilege read-only credentials.
- Encrypt credentials and retained data at rest and in transit.
- Do not ingest DMs, private accounts, sensitive personal data, or non-public medical information.
- Apply source-specific deletion, retention, and redistribution terms.
- Keep an access log for raw content and reviewer actions.

## 9. Release acceptance criteria

LUNA 0.3 is operationally ready when a test adapter can ingest a bounded public dataset, normalize it, deduplicate it, resume after interruption, and produce auditable review-queue records without losing provenance. Live production ingestion is enabled only after credentials, costs, terms and retention settings are approved.
