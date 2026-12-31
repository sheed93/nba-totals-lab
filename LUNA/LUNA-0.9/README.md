# LUNA 0.9 — Live context and measurement

**Status:** collection and index. The measured effect comes from LUNA 1.0, inside VENUS 2.0; the 0.9 rule below is still evaluated on its own.

- `live_context.py` (every 30 minutes): one validated 0.6 package per game in the next 36 hours, from ESPN injury reports (`Out`, `Day-To-Day`). Each package passes the 0.7 validator and the 0.8 adapter; no numeric effect is produced.
- `evaluate.py` (daily): tests on settled games whether announced absences reduce the VENUS projection error. The rule is written at the top of the file and was fixed before any result.

## Outputs (`data` branch)
- `luna_context.json`: latest packages. Rewritten only when an announced absence or a new game appears.
- `luna_snapshots.jsonl`: append-only record of what was known before each game.
- `luna_evaluation.json`: games scored, errors with and without context, gate.

## Gate
The gate stays `closed` until 200 games are scored and the 95% interval of the gain is above zero (the first 50 games only train the slope). It can then only become `eligible_for_human_review`: connecting LUNA to the model remains a separate, explicit decision.
