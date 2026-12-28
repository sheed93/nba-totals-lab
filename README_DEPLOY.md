# NBA TOTALS LAB — NEPTUNE

A mobile-first NBA totals research PWA with an ESPN-derived pregame baseline, an explicit regulation/overtime mixture distribution, Polymarket market parsing, an isolated external-intelligence bridge, and conservative binary-contract Kelly simulation.

## Deploy
1. Upload the repository contents to GitHub, preserving the folder structure.
2. Enable GitHub Actions and Pages. Run the workflow manually and inspect its logs.
3. Open the Pages URL in iPhone Safari and select Share → Add to Home Screen.

## Quantitative notes
- Overtime probability and overtime scoring parameters are transparent priors, not empirically fitted rates.
- The probability output is not empirically calibrated until enough chronological historical outcomes are available.
- Binary Kelly requires a positive executable edge greater than 1.5 percentage points; Quarter Kelly is capped at 5% of bankroll.
- Live Bridge inputs are unverified external overrides stored separately in localStorage; they never mutate the prediction ledger.
- Public ESPN and Polymarket endpoints may change, rate-limit, or block browser CORS.
- GitHub Actions is scheduled batch automation, not a persistent real-time backend.

See `AUDIT_REPORT.md`, `MODEL_VALIDATION_REPORT.md`, `TEST_REPORT.md`, and `DEPLOYMENT_GUIDE.md`.
