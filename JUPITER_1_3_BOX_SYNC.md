# JUPITER 1.3 Box backup integration (isolated candidate)

Branch: `feat/jupiter-1.3-box-sync`  
Base: `jupiter-1.3-vault`  
Box folder: `NBA Totals Lab - JUPITER 1.3` (`452053432308`)

## Safety properties
- Only the encrypted vault is uploaded; plaintext SQLite content is never sent to Box.
- The vault manifest's encrypted SHA-256 and byte count are checked before upload.
- The downloaded Box object must match the uploaded encrypted archive SHA-256.
- Restore is performed only at a fresh, fixed filename inside a TemporaryDirectory.
- Existing restore targets are rejected, and the live source database is never used as a restore target.
- The restored SQLite file SHA-256 must match manifest `plaintext_sha256`.
- A read-only `PRAGMA integrity_check` must return `ok`.
- Append-only JSONL audit records contain status/stage and identifiers, not credentials or SDK exception text.
- The encrypted local recovery copy is retained.

## Runtime variables
Required:
- `JUPITER_BACKUP_PASSPHRASE`
- `BOX_CLIENT_ID`
- `BOX_CLIENT_SECRET`
- exactly one of `BOX_ENTERPRISE_ID` or `BOX_USER_ID`

The Box application must be configured and approved for Client Credentials Grant (CCG), with access to the destination folder. The credentials must be supplied by a secrets manager or local environment, never committed.

## Usage
```bash
python scripts/jupiter_box_sync.py --database /absolute/path/to/jupiter.sqlite3
```

The canonical SQLite database location is intentionally not guessed by this tool. Locate the real archive first and pass its path explicitly.

## Upload strategy
Files up to 50 MiB use the standard upload API. Larger files use the SDK's large-file upload API. The threshold is a client-side strategy, not a Box service-wide maximum.

## Current limitations
This candidate does not add or configure GitHub Actions secrets and does not run a real Box transfer. CCG authorization, folder access, and end-to-end restore still require credentials and a controlled test run. Do not call the integration production-ready until a real uploaded archive has been downloaded, restored, and verified.
