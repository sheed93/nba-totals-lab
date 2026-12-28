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

Target: a private Box folder controlled by the user. The Box connection is a separate authorization step and is not assumed active by this release. The encrypted backup should be uploaded only after the private folder and connection are confirmed. Do not use the current public GitHub repository for database storage.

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
- Remote private storage: pending user-authorized Box connection and first successful upload/restore.
- Historical archive population: not yet persistent; prior CI archives were ephemeral.
- Historical completeness: not established.
- Prediction release: remains closed pending data coverage, chronological validation and calibration.

LUNA is out of scope. No LUNA fields, scores or signals are read by JUPITER 1.3.
