# JUPITER 1.3 — Vault & persistent historical memory

## Release intent

JUPITER 1.3 introduces the first safe persistence layer for historical data. The existing append-only SQLite archive remains the single canonical database. A small encrypted backup/restore utility makes it portable and recoverable without adding a database server or paid hosting.

## Storage layout

- Canonical database: local SQLite file under `data/archive/` (gitignored).
- Original source payloads: stored inside the archive's append-only `raw_payloads` table.
- Encrypted backup: `*.sqlite3.enc` outside the repository, in a private user-controlled storage folder.
- Sidecar manifest: records format, timestamps, byte counts and SHA-256 checksums; contains no key material.
- Code, schemas and non-sensitive audit reports: versioned in Git.

The repository is currently public. Never commit raw datasets, SQLite databases, decrypted snapshots, credentials, passphrases or backup files. Do not upload plaintext data to public GitHub Actions artifacts.

## Encryption and recovery

The vault uses AES-256-GCM authenticated encryption with a Scrypt-derived key. Each backup gets a fresh random salt and nonce. The passphrase is entered interactively or supplied through the process environment; it is never written to disk, logged, placed in command-line arguments, or stored in the repository.

Backup creation uses SQLite's online backup API to produce a consistent snapshot (including committed WAL state), runs SQLite `quick_check`, encrypts the snapshot, writes atomically, and applies owner-only file permissions where supported.

Restore authenticates/decrypts to a temporary file, runs SQLite `quick_check`, then atomically moves the verified database into place. Wrong passphrases and modified backups fail closed. Keep the passphrase separately from the backup; losing it means the backup cannot be recovered.

## Provisional remote storage

Target: the user's Box account is connected and a dedicated folder `NBA Totals Lab - JUPITER 1.3` has been created (folder ID recorded in the private operational notes, not required in Git). The folder currently contains no files. The connector can list and manage Box content, but its available upload actions accept either user-attached binary files or text content; they do not provide a direct binary upload from the GitHub/CI archive. Therefore the encrypted `.sqlite3.enc` upload and remote restore test remain pending. Do not use the current public GitHub repository for database storage.

For the first stage, one encrypted full backup after each successful import is sufficient. Add dated generations only when the archive grows. Retain at least the latest two verified backups; remove old generations only after a newer backup has passed verification. Keep one local copy until remote restore has been tested.

## Commands

Install the optional vault dependency:

```bash
python -m pip install cryptography
```

Create an encrypted backup:

```bash
python scripts/jupiter_vault.py backup --database data/archive/jupiter.sqlite3 --output /private-storage/jupiter-archive.sqlite3.enc
```

Verify a backup:

```bash
python scripts/jupiter_vault.py verify --backup /private-storage/jupiter-archive.sqlite3.enc
```

Restore:

```bash
python scripts/jupiter_vault.py restore --backup /private-storage/jupiter-archive.sqlite3.enc --output data/archive/jupiter-restored.sqlite3
```

The tool prompts for a passphrase. For unattended local jobs, set `JUPITER_BACKUP_PASSPHRASE` in the process environment from a secure secret manager. Never add it to `.env` tracked by Git or to workflow logs.

## Six workstreams — current status

| Workstream | Implemented | Still required before closure |
|---|---|---|
| 1. Source reconciliation | Exact-ID cross-check, team corroboration, conflict ledger and PBP review | One steals disagreement remains unresolved; three team-game pairs remain incomplete due unknown ESPN participation |
| 2. Persistent storage | Append-only SQLite archive and encrypted backup/restore utility; vault regression tests pass | Upload the first encrypted copy to the connected private Box folder, then test remote restore |
| 3. Identity | Provider-namespaced ID contracts, strict crosswalk rules and quarantine behavior | Populate reviewed internal player/team UUID registries; both registries are currently empty |
| 4. Historical backfill | Deterministic offline task planner and raw-file ingestion path | Obtain/verify source coverage, then execute season/resource imports into the persistent archive; no full multi-season backfill is claimed |
| 5. Feature computation | Player/team/game history, longitudinal analytics and feature-candidate builders exist | Populate accepted canonical facts and verify feature coverage/quality before production use |
| 6. Backtesting | Walk-forward evaluator, rolling windows, comparison methods and calibration gates exist; same-UTC-date leakage guard added and regression-tested | Rebuild the 544-game research report under the corrected evaluator; grow point-in-time sample and obtain timestamped market history before calibration/ROI claims |

The latest successful regression run executed 276 tests. This verifies the code paths covered by the suite; it does not establish archive completeness or predictive profitability.

## JUPITER 1.3 operational gates

1. Finish exact-ID source reconciliation and keep unresolved conflicts visible.
2. Establish encrypted backup and restore, then confirm a remote private copy.
3. Keep internal player/team/game identities separate from provider IDs; quarantine ambiguous mappings.
4. Backfill by season/resource only after provider terms, hashes and schedule denominator are verified.
5. Compute descriptive team/player/game features only from accepted point-in-time facts.
6. Run chronological walk-forward validation; no forecast release until calibration and stability gates pass.

## Current honest status

- Existing SQLite archive engine: implemented and append-only.
- Encrypted backup/restore utility: implemented in this release branch; automated tests required.
- Remote private storage: Box connected and dedicated folder created; encrypted binary upload and remote restore test pending.
- Historical archive population: not yet persistent; prior CI archives were ephemeral.
- Historical completeness: not established.
- Prediction release: remains closed pending data coverage, chronological validation and calibration.

LUNA is out of scope. No LUNA fields, scores or signals are read by JUPITER 1.3.
