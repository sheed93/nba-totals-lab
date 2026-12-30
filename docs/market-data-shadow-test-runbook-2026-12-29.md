# NEPTUNE — Shadow Test Runbook (29 December 2026)

Status: operational test preparation; read-only against production  
Branch: research/market-data-foundation-v0.1  
Purpose: run a controlled observation of tonight's NBA slate without changing the live model or treating uncalibrated probabilities as betting recommendations.

## 1. Baseline observed before test

Source: main:data/market_feed.json, fetched read-only. Its own generated_at is 2026-12-29T22:09:22.710661Z. Audit of the same payload was performed around 22:25 UTC.

| Signal | Observed state |
|---|---:|
| ESPN events in feed | 19 |
| Future games in feed | 15 |
| Games starting in the next local-night window (Dec 30 UTC) | 9 |
| Those 9 with a unique market and a price field | 9 |
| Next-day future games without a matched market | 6 |
| Team cache age at feed generation | 4.54 h |
| Polymarket source timestamp (priceSourceTimestampUtc) | null on all 9 matched games |
| Model probability status | OT_MIXTURE_PRIOR_NOT_EMPIRICALLY_CALIBRATED |

The feed reports a market match for each of the nine games in tonight's window. This is a pipeline assertion, not independent proof that each contract is the economically correct main line. Because the source timestamp is null, source-side price freshness cannot be established from this payload. Re-fetch immediately before the test.

## 2. Tonight's nine-game smoke-test cohort

All times below are UTC from the feed. Switzerland local time on this date is UTC+1.

| Match | Tipoff UTC | Market line | Provider market ID | Feed match |
|---|---:|---:|---|---|
| CHI @ ATL | 00:00 | 232.5 | 8097935 | matched |
| ORL @ CHA | 00:00 | 203.5 | 8097965 | matched |
| LAC @ IND | 00:00 | 224.5 | 8103490 | matched |
| MIA @ DAL | 01:00 | 232.5 | 8097936 | matched |
| SAS @ MEM | 01:00 | 217.5 | 8103863 | matched |
| MIL @ OKC | 01:00 | 224.5 | 8103489 | matched |
| BKN @ POR | 03:00 | 223.5 | 8104810 | matched |
| PHI @ SAC | 03:00 | 231.5 | 8115159 | matched |
| HOU @ LAL | 03:30 | 225.5 | 8105195 | matched |

The six games on 31 December UTC are outside tonight's cohort and remain unmatched in this feed. They must not be assigned a price or an inferred probability.

## 3. Test procedure

### Gate A — refresh and freeze the observation

1. Refresh the existing NEPTUNE intraday feed through its established pipeline; do not edit data manually.
2. Confirm the feed timestamp is recent relative to the planned observation and that ESPN, team cache and Polymarket source states are visible.
3. Reconcile the nine fixtures against ESPN: exact teams, home/away orientation and scheduled UTC tipoff.
4. For every matched fixture, record provider market ID, URL/slug, market line, candidate count, alternative IDs, capture timestamp and source timestamp status.
5. Fail closed if a market ID is reused across distinct fixtures, the date is inconsistent, candidate selection is ambiguous, or the market scope is not a full-game total.

### Gate B — price and projection observation

1. Preserve the model projection and current market line as separate values.
2. Record OVER and UNDER prices independently. A missing side remains null.
3. Record decision_at_utc and link the exact market snapshot used. Do not substitute a later snapshot.
4. Preserve the probability status. The current OT-mixture prior is not empirically calibrated; probabilities are diagnostic only.
5. Do not generate a BET tier, stake, Kelly fraction or real-money recommendation from this run.

### Gate C — post-game evaluation

1. Join the final total to the pre-tipoff forecast using an explicit prediction ID.
2. Report MAE, RMSE and signed error without mixing them with market CLV.
3. Compute CLV only if a valid pre-tipoff close is captured on the exact same contract and comparable side/line. Otherwise report CLV as unavailable with a reason.
4. Keep all observations append-only. Do not retrofit missing entry prices or timestamps.
5. Compare shadow contract diagnostics with the current resolver; do not promote or deploy anything.

## 4. Pass/fail criteria

A fixture passes the operational identity check only when:
- fixture identity and home/away order are verified;
- exactly one selected contract is unambiguous under the current selection policy;
- market scope and date are compatible;
- provider ID, line and URL/slug are retained;
- snapshot capture time is present;
- decision linkage uses a snapshot captured no later than decision time.

A fixture can pass identity while failing price freshness. These states must remain separate.

The nine-game cohort is NOT ready for price-freshness validation until the provider supplies a usable source timestamp or another documented freshness proof. If this remains unavailable, run the test as a capture/identity smoke test only.

## 5. Explicit non-goals

- No changes to NEPTUNE or JUPITER production outputs.
- No new probability calibration or sigma adjustment.
- No actual wagering or stake recommendations.
- No fabricated UNDER prices, source timestamps, decision prices or closing lines.
- No historical ledger rewrite, PR merge or deployment.

## 6. Evidence to retain

For each test run, retain:
- feed generated timestamp and raw file SHA;
- source health and team-cache age;
- fixture/contract mapping and all candidate alternatives;
- snapshot capture timestamp and source-time status;
- model version, projection and probability-status label;
- pass/fail reason codes per fixture;
- later settlement reference and any valid CLV evidence.


## 7. First live shadow smoke result (22:26 UTC)

The existing NEPTUNE intraday workflow was also executed on the isolated research branch. It completed successfully; its production publish step was skipped because the ref was not main.

- Full feed: 19 games.
- Unique fixture/date market matches: 9.
- Price fields present on matched records: 9.
- Duplicate provider market IDs across fixture audit rows: none (the existing workflow assertion passed).
- All nine matched records still report source price timestamp unavailable. Their market_updated_at field is populated, but that does not replace an explicit price-source timestamp.
- No live probabilities were promoted; the model status remains an uncalibrated OT-mixture prior.

**Important observed contract-selection change:** CHI @ ATL was selected as provider market 8097935 at line 232.5 in the earlier 22:09 UTC feed. In the 22:26 UTC shadow refresh, the resolver selected provider market 8113389 at line 233.5; 8097935 appeared among the alternatives. The new candidate set contained three candidates. This is an observed selection change, not proof that either contract is the correct main line. It reinforces why candidate sets and exact contract IDs must be retained.

The run proves that the existing intraday pipeline can refresh tonight's cohort in an isolated branch runner and pass its current structural assertions. It does not prove source-price freshness, contract economics, or probability calibration.
