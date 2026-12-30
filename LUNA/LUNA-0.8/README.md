# LUNA 0.8 — JUPITER Shadow Handoff

**Purpose:** exercise the LUNA 0.6 Game Context Package through a strict, deterministic, local-only consumer adapter.  
**Status:** simulation / contract test only.  
**Production connection:** disabled. No JUPITER endpoint, credentials, database, model write, or network transport is configured.

## Architecture

LUNA 0.6 GCP → 0.7 strict validator → 0.8 allowlist + maturity gate → JUPITER shadow envelope → output-schema validation

The adapter is deliberately consumer-neutral at the mathematical boundary. The current repository does not expose a documented JUPITER runtime API or feature-ingestion interface. Therefore this release does not guess internal JUPITER field names or formulas.

## Deliverables

- consumer-contract.md: proposed downstream consumer boundary, idempotency, future transport requirements and real JUPITER information still needed.
- jupiter-shadow-policy.json: versioned variable allowlist, exclusions, validation-maturity thresholds and fail-closed rules.
- jupiter-shadow-envelope.schema.json: strict schema for the generated downstream envelope.
- build_shadow_handoff.py: deterministic adapter; validates input, filters influence records, preserves provenance and uncertainty, hashes the package and emits a local JSON envelope.
- tests/test_shadow_handoff.py: positive and negative tests for the adapter.

## Install and run on macOS

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r LUNA/LUNA-0.7/requirements.txt
python LUNA/LUNA-0.8/build_shadow_handoff.py
```

To save a dry-run artifact locally:

```bash
mkdir -p artifacts/luna-shadow
python LUNA/LUNA-0.8/build_shadow_handoff.py \
  --output artifacts/luna-shadow/example-jupiter-shadow-envelope.json
```

Run the complete verification sequence with one command:

```bash
bash LUNA/LUNA-0.8/run_local_checks.sh
```

The script uses the current Python when it already has a suitable `jsonschema` (this also works offline). Otherwise it creates or reuses an isolated virtual environment under the system temporary directory and installs the dependency there (without modifying your system Python). It then validates the reference package, creates a local shadow artifact, and runs both test suites. The same script passed in GitHub Actions: 21 tests in LUNA 0.7 and 21 tests in LUNA 0.8 (first release; more tests have been added since). [Run and CI logs](https://github.com/sheed93/nba-totals-lab/actions/runs/52495062883).

Run tests individually:

```bash
python -m unittest discover -s LUNA/LUNA-0.7/tests -v
python -m unittest discover -s LUNA/LUNA-0.8/tests -v
```

## Feature admission rules

- Only allowlisted numeric targets with the exact catalog unit can become feature candidates.
- Every candidate must carry an explicit scope, estimation method, baseline window and non-unquantified uncertainty.
- Share and continuity-index units are constrained to the interval [0, 1].
- Only retrospective_tested, prospective_shadow_tested, and eligible_for_integration_design maturity levels can pass the maturity gate.
- The resulting tier is respectively research_only, shadow_only, or integration_design_only.
- Even the highest tier does not authorize production prediction changes.
- not_estimable is retained with null numeric value and DO_NOT_IMPUTE_ZERO.
- descriptive_only stays descriptive.
- Social attention, source consensus, categorical availability, tactical text, unversioned Usage Rate, and vector-valued shot-profile targets are excluded from numeric features.
- Overlap groups are preserved and produce explicit no-summing warnings.

## What this proves — and does not prove

Passing this adapter proves that the current sample package can be validated, filtered, serialized and replayed deterministically into a shadow envelope. It does not prove that JUPITER can ingest it, that the candidate variables improve predictions, or that any estimate is calibrated. Those require the actual JUPITER consumer contract, out-of-sample evaluation and prospective shadow results.

## Next gate

Before a live integration proposal:
1. obtain the actual JUPITER input contract and model version;
2. map each LUNA target to an existing JUPITER feature or explicitly reject it;
3. define per-feature unit/range/missingness semantics and overlap handling;
4. compare JUPITER baseline versus baseline + LUNA shadow features chronologically;
5. require calibrated incremental value and human approval;
6. only then design authenticated transport, monitoring and rollback.
