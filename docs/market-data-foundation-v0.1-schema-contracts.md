# Market Data Foundation v0.1 — Schema Contracts

Status: research / schema proposal only  
Parent specification: `docs/market-data-foundation-v0.1.md`  
Target branch: `research/market-data-foundation-v0.1`  
Production impact: none.

## 1. Design rules

- JSON objects are versioned and append-only once persisted.
- IDs are application-generated stable identifiers; provider identifiers remain provenance fields.
- Unknown, unavailable, and unverified values are represented as `null` plus an explicit status where applicable.
- Timestamps are RFC 3339 UTC strings ending in `Z`.
- A record with unresolved identity may be retained for diagnostics, but cannot become decision-eligible.
- The examples below are illustrative contract fixtures, not observed market data.

## 2. Fixture identity record

```json
{
  "schema_version": "market-data.v1",
  "record_type": "fixture",
  "fixture_id": "fx_01JEXAMPLE0000000000000000",
  "sport": "NBA",
  "season": "2026-27",
  "home_team": "BOS",
  "away_team": "CLE",
  "scheduled_start_utc": "2026-12-30T00:30:00Z",
  "identity_status": "verified",
  "provider_event_refs": [
    {
      "provider": "espn",
      "provider_event_id": "example-event-id",
      "first_seen_at_utc": "2026-12-29T18:00:00Z",
      "last_seen_at_utc": "2026-12-29T18:00:00Z"
    }
  ],
  "identity_evidence": ["teams_match", "scheduled_time_match"]
}
```

Validation:
- `home_team` and `away_team` must be distinct canonical NBA team codes.
- `identity_status` is one of `verified | ambiguous | unresolved`.
- A verified identity requires at least one provider reference and explicit matching evidence.
- A reschedule is represented as a new identity revision/event, never by rewriting prior snapshots.

## 3. Canonical contract record

```json
{
  "schema_version": "market-data.v1",
  "record_type": "contract",
  "canonical_contract_id": "ct_01JEXAMPLE0000000000000000",
  "fixture_id": "fx_01JEXAMPLE0000000000000000",
  "provider": "polymarket",
  "provider_market_id": "example-market-id",
  "provider_market_slug": "nba-bos-cle-2026-12-29-total-219pt5",
  "market_type": "full_game_total",
  "market_line": 219.5,
  "period_scope": "full_game_including_overtime",
  "contract_opened_at_utc": null,
  "contract_closed_at_utc": null,
  "first_seen_at_utc": "2026-12-29T18:00:00Z",
  "last_seen_at_utc": "2026-12-29T18:00:00Z",
  "identity_status": "verified",
  "identity_evidence": ["fixture_slug_match", "full_game_total_scope"]
}
```

Validation:
- `market_line` must be a finite number.
- `period_scope` may be asserted only when provider evidence confirms it; otherwise use `null`.
- Same provider ID across different fixtures is a conflict to investigate, not an automatic merge.
- Different lines on the same fixture remain different contracts.

## 4. Candidate set record

```json
{
  "schema_version": "market-data.v1",
  "record_type": "candidate_set",
  "candidate_set_id": "cs_01JEXAMPLE0000000000000000",
  "fixture_id": "fx_01JEXAMPLE0000000000000000",
  "scanned_at_utc": "2026-12-29T18:00:00Z",
  "resolver_version": "shadow-resolver.v0.1",
  "candidates": [
    {
      "provider_market_id": "example-market-id",
      "provider_market_slug": "nba-bos-cle-2026-12-29-total-219pt5",
      "market_type": "full_game_total",
      "market_line": 219.5,
      "volume_24h": 12500.0,
      "eligible": true,
      "rejection_reasons": []
    },
    {
      "provider_market_id": "example-alt-id",
      "provider_market_slug": "nba-bos-cle-2026-12-29-total-220pt5",
      "market_type": "full_game_total",
      "market_line": 220.5,
      "volume_24h": 9000.0,
      "eligible": true,
      "rejection_reasons": []
    }
  ],
  "selected_provider_market_id": "example-market-id",
  "selection_method": "unique_highest_24h_volume",
  "selection_status": "selected"
}
```

Validation:
- Preserve every candidate and every rejection reason.
- `selection_status` is `selected | no_selection | ambiguous`.
- A tie among eligible candidates produces `ambiguous` or `no_selection`; never break it arbitrarily.
- Selection does not prove economic quality or canonical identity.

## 5. Market snapshot record

```json
{
  "schema_version": "market-data.v1",
  "record_type": "market_snapshot",
  "snapshot_id": "sn_01JEXAMPLE0000000000000000",
  "fixture_id": "fx_01JEXAMPLE0000000000000000",
  "canonical_contract_id": "ct_01JEXAMPLE0000000000000000",
  "candidate_set_id": "cs_01JEXAMPLE0000000000000000",
  "provider_market_id": "example-market-id",
  "observed_at_utc": null,
  "captured_at_utc": "2026-12-29T18:00:02Z",
  "source_timestamp_status": "unavailable",
  "market_line": 219.5,
  "over_price": 0.51,
  "under_price": null,
  "volume_24h": 12500.0,
  "resolver_version": "shadow-resolver.v0.1",
  "raw_payload_hash": "sha256:example-placeholder"
}
```

Validation:
- `source_timestamp_status` is `provided | unavailable | invalid`.
- If source time is unavailable or invalid, `observed_at_utc` remains null.
- Prices must be finite and within the provider's documented valid range; do not infer one side from the other.
- Repeated ingestion of the same source observation must be idempotent under a documented stable observation key.
- Captures are never labelled closing solely because they occur at a fixed clock time.

## 6. Decision price record

```json
{
  "schema_version": "market-data.v1",
  "record_type": "decision_price",
  "decision_id": "dc_01JEXAMPLE0000000000000000",
  "prediction_id": "pr_01JEXAMPLE0000000000000000",
  "fixture_id": "fx_01JEXAMPLE0000000000000000",
  "canonical_contract_id": "ct_01JEXAMPLE0000000000000000",
  "snapshot_id": "sn_01JEXAMPLE0000000000000000",
  "decision_at_utc": "2026-12-29T18:01:00Z",
  "side": "OVER",
  "market_line": 219.5,
  "execution_price": 0.51,
  "price_status": "observed",
  "model_probability": null,
  "model_version": "venus-1.0",
  "selection_policy_version": "market-selection.v0.1"
}
```

Validation:
- `side` is `OVER | UNDER`.
- `price_status` is `observed | missing | stale | rejected`.
- Decision eligibility requires verified fixture and contract identities, a linked snapshot captured no later than decision time, and an observed fresh price for the selected side.
- A missing side price remains null and makes price/EV evaluation unavailable.
- `model_probability` remains null unless supplied by a separately validated model output.

## 7. Temporal invariants

For each linked decision and snapshot:
1. `captured_at_utc <= decision_at_utc`.
2. If source time is available: `observed_at_utc <= captured_at_utc`.
3. No snapshot captured after decision time may be linked to that decision.
4. A valid close reference must be later than decision time and earlier than scheduled tipoff.
5. Entry and close must reference the same canonical contract and comparable side/line semantics.
6. If any condition cannot be proven, CLV is null with a reason code.

## 8. Minimum validator test matrix

| Case | Expected result |
|---|---|
| Verified fixture with matching team/date/time evidence | Accept identity |
| Home/away reversed | Reject automatic match |
| Same provider market ID on two fixtures | Flag identity conflict |
| Two lines on one fixture | Keep two contracts |
| Candidate volume tie | No selected contract |
| Quarter/half/team/player total | Reject as full-game total |
| Missing source timestamp | Keep null; mark unavailable |
| Missing UNDER price | Keep null; no inferred complement |
| Snapshot captured after decision | Reject decision linkage |
| Close captured after tipoff | Reject close reference |
| Different entry/close contract | CLV unavailable/incomparable |
| Duplicate source observation | Idempotent no-op |
| Legacy v2 record | No mutation |
| Unknown identity mapping | Fail closed |

## 9. Implementation gate

This document does not prescribe a runtime dependency or claim that automated tests currently exist. Before implementing validators:
- inspect the repository's actual test and CI conventions;
- choose standard-library validation or an already-approved dependency;
- add tests for the matrix above;
- run tests in the isolated branch;
- report coverage and unresolved cases.

No production integration, historical rewrite, PR merge, or deployment is authorized by this schema proposal.
