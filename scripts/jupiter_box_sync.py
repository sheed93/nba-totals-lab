"""JUPITER 1.3 encrypted vault -> Box -> isolated restore verification.

No live database is overwritten. No plaintext database or secret is uploaded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from boxsdk import Client, CCGAuth

DEFAULT_BOX_FOLDER_ID = "452053432308"
CHUNKED_UPLOAD_THRESHOLD = 50 * 1024 * 1024
LOGGER = logging.getLogger("jupiter_box_sync")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_box_client() -> Client:
    required = ("BOX_CLIENT_ID", "BOX_CLIENT_SECRET")
    missing = [key for key in required if not os.environ.get(key, "").strip()]
    if missing:
        raise RuntimeError("Missing Box environment variables: " + ", ".join(missing))
    enterprise_id = os.environ.get("BOX_ENTERPRISE_ID", "").strip()
    user_id = os.environ.get("BOX_USER_ID", "").strip()
    if bool(enterprise_id) == bool(user_id):
        raise RuntimeError("Set exactly one of BOX_ENTERPRISE_ID or BOX_USER_ID.")
    auth = CCGAuth(
        client_id=os.environ["BOX_CLIENT_ID"],
        client_secret=os.environ["BOX_CLIENT_SECRET"],
        enterprise_id=enterprise_id or None,
        user_id=user_id or None,
    )
    return Client(auth=auth)


def upload_encrypted_file(client: Client, path: Path, folder_id: str) -> Any:
    folder = client.folder(folder_id)
    if path.stat().st_size > CHUNKED_UPLOAD_THRESHOLD:
        LOGGER.info("Using chunked Box upload for archive larger than 50 MiB.")
        return folder.upload_large_file(file_path=str(path), file_name=path.name)
    LOGGER.info("Using standard Box upload.")
    return folder.upload(path=str(path), file_name=path.name)


def _manifest_path(vault_path: Path) -> Path:
    return vault_path.with_suffix(vault_path.suffix + ".manifest.json")


def validate_manifest(vault_path: Path, manifest_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != "jupiter-vault-manifest-1.3":
        raise ValueError("Unsupported or missing JUPITER vault manifest schema.")
    expected = manifest.get("encrypted_sha256")
    actual = sha256_file(vault_path)
    if not isinstance(expected, str) or actual != expected:
        raise ValueError("Encrypted archive SHA-256 does not match its manifest.")
    if manifest.get("encrypted_bytes") != vault_path.stat().st_size:
        raise ValueError("Encrypted archive size does not match its manifest.")
    return manifest


def verify_restored_database(vault_path: Path, manifest: dict[str, Any],
                             passphrase: str) -> dict[str, Any]:
    """Restore and verify only inside a temporary directory owned by this function."""
    from engine.jupiter_vault import decrypt_backup

    with tempfile.TemporaryDirectory(prefix="jupiter-box-restore-") as restore_dir:
        restore_root = Path(restore_dir).resolve(strict=True)
        restore_path = restore_root / "restored.sqlite3"
        if restore_path.exists() or restore_path.is_symlink():
            raise FileExistsError("Refusing to overwrite an existing restore destination.")
        if restore_path.parent.resolve(strict=True) != restore_root:
            raise ValueError("Restore path escaped its isolated temporary directory.")

        decrypt_backup(vault_path, restore_path, passphrase)
        actual_plaintext_sha = sha256_file(restore_path)
        expected_plaintext_sha = manifest.get("plaintext_sha256")
        if not isinstance(expected_plaintext_sha, str) or actual_plaintext_sha != expected_plaintext_sha:
            raise ValueError("Restored database SHA-256 does not match the vault manifest.")

        import sqlite3
        with sqlite3.connect(f"file:{restore_path}?mode=ro", uri=True) as connection:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0].lower() != "ok":
            raise ValueError("Restored SQLite PRAGMA integrity_check failed.")

        return {
            "restored_sha256": actual_plaintext_sha,
            "expected_plaintext_sha256": expected_plaintext_sha,
            "sqlite_integrity": "ok",
            "plaintext_bytes": restore_path.stat().st_size,
        }

def _write_audit(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        payload = (json.dumps(record, sort_keys=True) + "\n").encode("utf-8")
        os.write(descriptor, payload)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def execute_backup_cycle(database: Path, vault_dir: Path, audit_path: Path,
                         folder_id: str = DEFAULT_BOX_FOLDER_ID) -> dict[str, Any]:
    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "FAILED",
        "folder_id": folder_id,
        "stage": "initialization",
    }
    local_vault: Path | None = None
    try:
        if not database.is_file():
            raise FileNotFoundError("Canonical JUPITER SQLite archive not found.")
        passphrase = os.environ.get("JUPITER_BACKUP_PASSPHRASE", "")
        if len(passphrase) < 12:
            raise RuntimeError("JUPITER_BACKUP_PASSPHRASE must contain at least 12 characters.")
        vault_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        unique_suffix = uuid.uuid4().hex
        local_vault = vault_dir / f"jupiter-{stamp}-{unique_suffix}.vault"
        manifest_path = _manifest_path(local_vault)

        record["stage"] = "encrypted_backup"
        from engine.jupiter_vault import create_encrypted_backup
        create_encrypted_backup(database, local_vault, passphrase)
        manifest = validate_manifest(local_vault, manifest_path)
        local_sha = sha256_file(local_vault)
        record.update({
            "archive_name": local_vault.name,
            "archive_bytes": local_vault.stat().st_size,
            "encrypted_sha256": local_sha,
            "plaintext_sha256": manifest["plaintext_sha256"],
        })

        record["stage"] = "box_authentication"
        client = load_box_client()
        record["stage"] = "box_upload"
        uploaded = upload_encrypted_file(client, local_vault, folder_id)
        box_file_id = uploaded.id
        record["box_file_id"] = str(box_file_id)

        record["stage"] = "box_download"
        with tempfile.TemporaryDirectory(prefix="jupiter-box-download-") as download_dir:
            downloaded = Path(download_dir) / local_vault.name
            client.file(box_file_id).download_to(str(downloaded))
            downloaded_sha = sha256_file(downloaded)
            if downloaded_sha != local_sha:
                raise ValueError("Downloaded Box archive SHA-256 differs from uploaded archive.")
            record["downloaded_sha256"] = downloaded_sha

            record["stage"] = "isolated_restore"
            record.update(verify_restored_database(downloaded, manifest, passphrase))

        record["stage"] = "complete"
        record["status"] = "SUCCESS"
        record["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        return record
    except Exception as exc:
        record["error_type"] = type(exc).__name__
        record["error_code"] = "box_or_backup_cycle_failed"
        # Do not persist exception strings: SDK exceptions may contain request metadata.
        record["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        raise
    finally:
        _write_audit(audit_path, record)
        if local_vault is not None and local_vault.exists():
            LOGGER.info("Encrypted local recovery copy retained: %s", local_vault.name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True,
                        help="Path to the existing JUPITER SQLite archive.")
    parser.add_argument("--vault-dir", type=Path, default=Path("private-vault"))
    parser.add_argument("--audit-log", type=Path, default=Path("logs/jupiter_box_audit.jsonl"))
    parser.add_argument("--box-folder-id", default=DEFAULT_BOX_FOLDER_ID)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    execute_backup_cycle(args.database, args.vault_dir, args.audit_log, args.box_folder_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
