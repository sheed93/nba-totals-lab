# JUPITER 1.3 Box backup integration — isolated candidate

Branch: `feat/jupiter-1.3-box-sync`  
Base: `jupiter-1.3-vault`  
Box folder: `NBA Totals Lab - JUPITER 1.3` (`452053432308`)  
Status: draft candidate; no live CCG upload/restore has been performed.

## Safety properties

- Only the encrypted vault and its non-secret sidecar manifest are uploaded; plaintext SQLite content is never sent to Box.
- The manifest's encrypted SHA-256 and byte count are checked before upload.
- The downloaded encrypted archive and manifest must both match their local SHA-256 values.
- The downloaded manifest is validated against the downloaded archive before restore.
- Restore occurs only inside a TemporaryDirectory owned by the restore-verification function.
- Restored plaintext SHA-256 must match the manifest and SQLite integrity_check must return `ok`.
- Existing local backup/restore destinations are not overwritten, including publication races.
- Backup filenames include a random suffix to avoid same-second collisions.
- Audit records omit secrets and SDK exception messages; writes are append-locked, fsynced, owner-only, and protected against symlink following where supported.
- An audit-write failure does not replace an already raised backup/transfer exception.
- The encrypted local recovery copy is retained.

## Box SDK compatibility

This adapter uses the legacy `boxsdk` interface (`Client`, `CCGAuth`, `folder.upload`, `get_chunked_uploader`). Official Box documentation states that SDK v10 contains only `box_sdk_gen`, while v4 contains both the legacy `boxsdk` and generated `box_sdk_gen` packages. Therefore the candidate pins `boxsdk[jwt]>=4,<5` and imports the actual legacy classes in CI.

- Direct upload: `folder.upload(file_path=..., file_name=...)`
- Chunked upload: `folder.get_chunked_uploader(file_path=..., file_name=...).start()`
- CCG enterprise subject: `enterprise_id=...`
- CCG user subject: `user=...`

CI verifies the real imports and runs the test suite. This is still not a substitute for live authentication and a real transfer.

## Runtime variables

Required:
- `JUPITER_BACKUP_PASSPHRASE`
- `BOX_CLIENT_ID`
- `BOX_CLIENT_SECRET`
- exactly one of `BOX_ENTERPRISE_ID` or `BOX_USER_ID`

The Box application must be configured and approved for Client Credentials Grant (CCG), with the required file read/write scope and access to the destination folder. Credentials must be supplied through a secret manager or local environment, never committed.

## Usage

```bash
python -m pip install -r requirements-box.txt
python scripts/jupiter_box_sync.py --database /absolute/path/to/jupiter.sqlite3
```

The intended canonical database path in the JUPITER 1.3 design is local `data/archive/jupiter.sqlite3` (gitignored). The file's presence on the user's machine is not yet verified; do not assume or create a substitute from partial research data.

## Upload strategy

Direct upload is used through the legacy SDK for files at or below 50 MiB. Larger files use the legacy chunked uploader. This is a client-side choice aligned with Box's published direct/chunked upload limits; it is not a universal Box maximum.

## Current limitations

- Box connector confirms the dedicated folder exists and currently has upload/download permissions; it was empty at the last inspection.
- Connector folder permissions do not prove that the separate CCG app is authorized.
- No live CCG credentials have been configured or tested.
- No encrypted archive or manifest has yet been uploaded through this adapter.
- No remote restore has been performed.
- The canonical local SQLite archive is gitignored and its local presence/population is unverified.
- Do not call the integration production-ready until a real encrypted archive and manifest have been uploaded, downloaded, hash-verified, restored in isolation, and passed SQLite integrity validation.
