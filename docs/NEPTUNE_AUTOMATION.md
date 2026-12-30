# NEPTUNE automatic data and Statistics Lab refresh

## Daily quantitative cycle
- `auto_sync.yml` runs the full quantitative pipeline daily at 08:00 UTC.
- This corresponds to 09:00 Europe/Zurich during winter time and 10:00 during summer time; GitHub Actions cron is UTC-based and is not DST-aware.
- It refreshes the ESPN-derived season/team cache, market feed, ledger calibration and walk-forward artifacts.
- All generated files are published to the `data` branch by `scripts/publish_data.sh`.
- On `main`, publication is recomputed from the latest fetched main and retried after a non-fast-forward rejection. Generated data is validated before commit.

## Intraday cycle
- `intraday_markets.yml` runs every 10 minutes.
- It refreshes the current scoreboard window and Polymarket matching using the validated team cache.
- The pipeline fails closed when the team cache is missing, invalid or older than 36 hours.
- It does not rebuild season history or walk-forward results.
- It records announced player absences in `data/injury_reports.jsonl`, one row per team when its report changes. This is a research archive; the model does not use it.

## Completed-game cycle
- `settlement_monitor.yml` polls ESPN every five minutes.
- It only reconciles already-recorded pregame predictions against completed scoreboard events. It never creates a new prediction.
- It appends settlement events and refreshes `backtest_report.json` when new results are available.
- Each workflow has its own concurrency group and recomputes from the latest `main` if a push is rejected.

## Browser refresh
- The page fetches `market_feed.json`, `backtest_report.json`, `walk_forward_report.json`, `predictions_ledger.jsonl` and `market_snapshots.jsonl` with cache-busting URLs.
- It refreshes every 30 seconds while visible and immediately on tab visibility return or network reconnect.
- Statistics Lab displays source health and freshness separately from browser refresh time. A fresh browser render does not imply fresh source data.

## Integrity rules
- Prediction-time values remain immutable; settlement only appends outcomes.
- Missing market lines, prices, CLV and timestamps remain null/unavailable; no inference from market text.
- A connected source is not automatically a complete source. Coverage counts and source ages are visible.
- Calibration readiness remains false until all configured sample-size and quality gates pass.
- No JUPITER coefficients are modified by these workflows.

## Operational expectation
The morning dashboard is prepared by the 08:00 UTC full cycle (09:00 Zurich in winter; 10:00 in summer), with results reconciled throughout the night every five minutes and intraday market snapshots refreshed every 10 minutes. GitHub scheduled workflows are best-effort, not a hard real-time guarantee; the visible source timestamps and failed-run status are the operational truth. If Actions is delayed or a provider is unavailable, the page must show stale/partial data rather than claim "up to date".
