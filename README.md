# NBA Totals Lab — NEPTUNE

Research app for NBA game totals: ESPN box scores, a pre-game projection, Polymarket lines and prices, and prospective evaluation.

**The model has no demonstrated edge.** Do not stake money on its output.

## Layout
- `index.html`, `app.js`, `style.css`, `sw.js`, `bridge_core.js`: web app (installable on iPhone).
- `api/scoreboard.js`: Vercel function proxying ESPN live scores.
- `engine/`: data pipelines, model and evaluation.
- `data` branch: generated files, written by GitHub Actions only, read directly by the app.
- `LUNA/`: separate research drafts, not used by the app.
- `docs/NEPTUNE_AUTOMATION.md`: scheduled workflows.

On the `data` branch, `data/clv_ledger.jsonl` and `data/clv_market_snapshots.jsonl` are the frozen history of the former line-based CLV module.

## Deploy
Vercel deploys `main`. Other branches get a preview, except `data` (see `vercel.json`).

## Evaluation
- CLV is the closing minus entry price of the model's side, for the same Polymarket market.
- Validation needs 20 results, 20 CLV and 20 probability observations, positive CLV, MAE below 15 and Brier below 0.25.
- Production is VENUS 1.2 (last 5 games shrunk toward the league mean); VENUS 1.1 is recorded beside it for comparison. Only results of the current version count towards validation.
- Overtime parameters are priors, not fitted values.

## Tests
    python -m unittest discover -s tests
    node tests/test_bridge_core.js
    node tests/test_statistics_lab_ui.js
