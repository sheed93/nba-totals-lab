# JUPITER 1.3 — Stabilization record

**Status:** STABILIZATION IN PROGRESS — NOT RELEASED  
**Stable base:** `jupiter-1.3-vault`  
**Candidate:** `feat/jupiter-1.3-box-sync`  
**Pull request:** #17 (draft; do not merge without explicit human approval)

## Non-negotiable boundaries

- No merge to the stable base and no production deployment without explicit human approval.
- No plaintext SQLite database, raw payload, passphrase, token, or Box credential in Git or public CI artifacts.
- LUNA remains independent and is not read by JUPITER 1.3.
- Unknown archive paths, missing data, and unverified provider claims remain explicitly unknown.
- CI unit tests are not evidence of a live Box transfer or disaster-recovery test.

## Stabilization work completed in the candidate branch

- AES-256-GCM authenticated vault encryption with Scrypt key derivation.
- SQLite online backup snapshot and SQLite integrity checks.
- Atomic no-clobber publication for vault and restored files; destination collisions fail rather than overwrite.
- Unique timestamp-plus-random backup filenames.
- Restore verification owns and cleans its temporary directory.
- Box archive and sidecar manifest are both uploaded; the downloaded copies are SHA-256 checked against the local originals before remote restore verification.
- Box upload path is being aligned with the legacy `boxsdk` API shipped in Box Python SDK v4. The code uses CCGAuth and the legacy folder upload/chunked uploader methods.
- Audit log writes use append mode, file locking, owner-only permissions, no-follow protection where supported, complete-write handling and fsync. Audit-write failure does not mask an already-raised backup/transfer failure.
- NEPTUNE's scheduled collection workflow is scoped to `main` pushes so candidate-branch JUPITER work does not trigger data collection from a feature branch. The workflow explicitly installs the JUPITER vault dependency before tests.

## Evidence and current state

Latest candidate source/test head at the time of this record: `26bf9a45089f73b69da72c219f694f865e17a0be`.

- Dedicated Box push validation workflow: run `52501123537` — **success**.
- Dedicated Box PR validation workflow: run `52501130368` — **success**.
- JUPITER PR validation workflow: run `52501130346` — the 290-test suite and leakage-safe walk-forward report rebuild succeeded; report artifact publication was still running at the time of the check.
- Dedicated workflow installed Box Python SDK `4.23.0`, successfully imported the real `Client` and `CCGAuth` classes, and ran **290 tests successfully**.
- A new mocked full-cycle test verifies that the encrypted archive and manifest are both uploaded, both downloaded copies are hash-checked, and the downloaded archive is restored and SQLite-verified. This remains a mock, not a live Box integration test.

| Gate | State | Evidence / remaining proof |
|---|---|---|
| Existing JUPITER and candidate regression suite | PASS | 290 tests on current candidate source/test code |
| Box SDK import compatibility | PASS | Real `boxsdk` v4.23.0 import smoke test in CI |
| Box adapter API contract | PARTIALLY VERIFIED | Signatures aligned with official v4 legacy API docs; still requires live authenticated upload/download |
| Box integration unit tests | PASS | Included in 290-test suite; full transfer orchestration is mocked, with a separate real-import smoke test |
| Box folder access | Connector reports upload/download permissions | Does not prove CCG application authorization |
| Box destination folder | Verified empty at last inspection | No encrypted archive has been uploaded |
| Real encrypted archive transfer | NOT VERIFIED | Requires actual CCG credentials/runtime |
| Remote manifest transfer | Implemented in candidate | Must be exercised in real Box run |
| Remote restore and SQLite integrity | Implemented in candidate | Must pass against the actual downloaded Box objects |
| Canonical SQLite database | NOT LOCATED IN REPOSITORY | Design documentation specifies local `data/archive/jupiter.sqlite3`, gitignored; presence on user's machine is unverified |
| Historical archive population | NOT COMPLETE | Runtime status reports ephemeral pilot only; persistent archive population not established |
| Prediction release | CLOSED | Coverage, source conflicts, backtest sample and calibration remain insufficient |

## Box SDK compatibility decision

The candidate originally used the legacy `boxsdk` import surface while installing Box Python SDK v10. Official Box migration documentation states that v10 contains `box_sdk_gen` only; v4 is the combined release that retains both `boxsdk` and `box_sdk_gen`. Because this adapter uses the legacy `Client`, `CCGAuth`, folder upload and chunked uploader interface, the candidate now targets `boxsdk[jwt]>=4,<5` and verifies the actual import in CI.

The large-file path uses the legacy chunked uploader (`get_chunked_uploader(...).start()`). The direct-upload path uses `file_path`. CCG user-subject authentication passes `user`, not `user_id`. These API signatures must still be exercised by current CI and a live non-production Box test.

## Required closure gates

1. Current-head CI passes, including the full suite, real SDK imports, and walk-forward report rebuild.
2. Box CCG credentials are configured outside source control, with exactly one subject type and least-privilege access to the dedicated folder.
3. A non-production encrypted vault and its manifest are uploaded to Box.
4. Both remote objects are downloaded and byte-for-byte SHA-256 checked.
5. The downloaded archive is decrypted only in a fresh temporary directory; plaintext hash and SQLite integrity checks pass.
6. The temporary plaintext restore is removed; the encrypted local recovery copy remains available.
7. Audit output records a complete success with both Box object IDs, archive and manifest hashes, restore hash and SQLite integrity result.
8. The actual local canonical archive path and its population status are confirmed without committing it.
9. A final review confirms no secrets, plaintext archives, or unintended production changes.
10. Human approval is obtained before the PR is marked ready or merged.

## Stop conditions

Stop and preserve the local encrypted recovery copy if authentication, upload, download, hash comparison, restore, integrity validation, or audit recording fails. Do not delete remote or local recovery material automatically during an uncertain failure. Do not retry by overwriting an existing remote object; use a new unique archive name and record the orphaned/partial object for reconciliation.

## Release decision

JUPITER 1.3 is **not yet closed**. Passing offline tests is necessary but insufficient. No JUPITER 1.4 implementation is authorized by this document.
