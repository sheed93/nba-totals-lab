# NBA TOTALS LAB — NEPTUNE

## Release posture
NEPTUNE is a cleaned, consolidated release built on the latest VÉNUS implementation, with duplicate historical archives and obsolete milestone reports removed. It is a deployable code package, not a claim of empirically validated betting performance.

## Included
- iPhone-oriented PWA shell, Zurich-local display formatting, and service worker.
- ESPN-derived pregame team ratings and expected-pace / opponent-adjusted efficiency projection.
- Regulation + overtime-mixture predictive distribution.
- Polymarket market parsing, executable ask-side edge and capped quarter-Kelly helper.
- Append-only prediction and market snapshot ledgers, settlement metrics, CLV and readiness gate.
- Local-only Live Intel Bridge and copy-state action.
- GitHub Actions workflow with write permission and three daily UTC runs.

## Validation performed for this archive
- Python unit tests: 15 passed.
- JavaScript syntax checks: app.js, bridge_core.js, sw.js passed.
- Bridge/market helper test: passed.
- JSON and JSONL structural checks: passed.
- Production ledgers reset to 0 bytes; feed and team cache contain no seeded games/ratings.
- ZIP integrity and root layout checked.

## Important model limitations — do not overstate
- The overtime probability and overtime point uplift are transparent priors, not empirically fitted NBA parameters.
- The predictive variance uses prior-weighted shrinkage from settled residuals; this is not a fully specified Bayesian posterior calibration model.
- Rest days and B2B are measured, but no fatigue points adjustment is applied without adequate out-of-sample evidence.
- The market helper parses bid/ask/spread/liquidity and computes executable ask-side edge; the live pipeline's matching path does not yet guarantee a complete order-book snapshot for every market.
- No historical Polymarket archive is bundled. MAE, Brier, CLV and ROI remain unavailable until prospective ledger records settle.
- S/A/B tiers remain locked until the configured sample and quality gates all pass.
- GitHub Actions, live external APIs, and installation on a physical iPhone were not exercised in this local build verification.

## Deployment
Upload the contents of this ZIP directly to the repository root (not a wrapper folder). See DEPLOYMENT_GUIDE.md and README_DEPLOY.md.
