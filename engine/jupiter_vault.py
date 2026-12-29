"""Encrypted portable backup vault for the JUPITER SQLite archive.

The repository contains code only. Vault files must stay in private user-controlled
storage (for example a private Box folder) and must never be committed to this repo.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAGIC = b"JUPITER_VAULT_1\0"
SALT_BYTES = 16
NONCE_BYTES = 12
KEY_BYTES = 32
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1


def _crypto():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    except ImportError as exc:
        raise RuntimeError("Install the 'cryptography' package to use the JUPITER vault") from exc
    return AESGCM, Scrypt


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    if not isinstance(passphrase, str) or len(passphrase) < 12:
        raise ValueError("passphrase_must_be_at_least_12_characters")
    _, Scrypt = _crypto()
    return Scrypt(salt=salt, length=KEY_BYTES, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P).derive(passphrase.encode("utf-8"))


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sqlite_check(path: Path) -> None:
    with sqlite3.connect(str(path)) as db:
        result = db.execute("PRAGMA quick_check").fetchone()
    if not result or result[0] != "ok":
        raise ValueError("sqlite_integrity_check_failed")


def _secure_mode(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        # Windows and some mounted filesystems do not support POSIX modes.
        pass


def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        _secure_mode(temp_path)
        # Hard-link publication is atomic and fails if the destination already exists.
        # Unlike os.replace(), it cannot silently overwrite a prior backup or manifest.
        os.link(temp_path, path)
        temp_path.unlink()
        _secure_mode(path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def create_encrypted_backup(database_path: str | Path, backup_path: str | Path,
                            passphrase: str, *, created_at_utc: str | None = None) -> dict[str, Any]:
    """Create an AES-256-GCM encrypted, consistent SQLite snapshot and sidecar manifest."""
    source = Path(database_path)
    target = Path(backup_path)
    if not source.is_file():
        raise FileNotFoundError("jupiter_archive_not_found")
    if source.resolve() == target.resolve():
        raise ValueError("backup_must_not_overwrite_live_archive")
    _derive_key(passphrase, b"validation-salt")  # validate passphrase before creating files
    AESGCM, _ = _crypto()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="jupiter-vault-") as tmp_dir:
        snapshot = Path(tmp_dir) / "snapshot.sqlite3"
        with sqlite3.connect(str(source), timeout=30) as src, sqlite3.connect(str(snapshot)) as dst:
            src.backup(dst)
        _sqlite_check(snapshot)
        plaintext = snapshot.read_bytes()
        salt = os.urandom(SALT_BYTES)
        nonce = os.urandom(NONCE_BYTES)
        key = _derive_key(passphrase, salt)
        aad = MAGIC + salt + nonce
        ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad)
        encrypted = aad + ciphertext
    _atomic_write(target, encrypted)
    created = created_at_utc or _utc_now()
    manifest = {
        "schema_version": "jupiter-vault-manifest-1.3",
        "format": "AES-256-GCM+SCRYPT",
        "created_at_utc": created,
        "encrypted_file": target.name,
        "encrypted_bytes": len(encrypted),
        "encrypted_sha256": hashlib.sha256(encrypted).hexdigest(),
        "plaintext_sha256": hashlib.sha256(plaintext).hexdigest(),
        "plaintext_bytes": len(plaintext),
        "key_material_stored": False,
        "raw_data_committed_to_git": False,
    }
    manifest_path = target.with_suffix(target.suffix + ".manifest.json")
    _atomic_write(manifest_path, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return {"backup_path": str(target), "manifest_path": str(manifest_path), **manifest}


def decrypt_backup(backup_path: str | Path, output_path: str | Path, passphrase: str) -> dict[str, Any]:
    """Decrypt and integrity-check a vault backup before atomically writing the restored DB."""
    source = Path(backup_path)
    target = Path(output_path)
    if not source.is_file():
        raise FileNotFoundError("vault_backup_not_found")
    if source.resolve() == target.resolve():
        raise ValueError("restore_must_not_overwrite_backup")
    payload = source.read_bytes()
    header_len = len(MAGIC) + SALT_BYTES + NONCE_BYTES
    if len(payload) <= header_len or not payload.startswith(MAGIC):
        raise ValueError("invalid_jupiter_vault_format")
    offset = len(MAGIC)
    salt = payload[offset:offset + SALT_BYTES]
    nonce_start = offset + SALT_BYTES
    nonce = payload[nonce_start:nonce_start + NONCE_BYTES]
    ciphertext = payload[header_len:]
    AESGCM, _ = _crypto()
    key = _derive_key(passphrase, salt)
    aad = payload[:header_len]
    try:
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad)
    except Exception as exc:
        raise ValueError("vault_authentication_failed_wrong_passphrase_or_tampering") from exc
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".restore.tmp", dir=str(target.parent))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(plaintext)
            stream.flush()
            os.fsync(stream.fileno())
        _sqlite_check(temp_path)
        _secure_mode(temp_path)
        # Publish without clobbering an existing restore target, even under a race.
        os.link(temp_path, target)
        temp_path.unlink()
        _secure_mode(target)
    finally:
        if temp_path.exists():
            temp_path.unlink()
    return {"restore_path": str(target), "plaintext_bytes": len(plaintext),
            "plaintext_sha256": hashlib.sha256(plaintext).hexdigest(),
            "sqlite_integrity": "OK"}


def verify_backup(backup_path: str | Path, passphrase: str) -> dict[str, Any]:
    """Verify authentication and SQLite integrity without leaving a restored database."""
    with tempfile.TemporaryDirectory(prefix="jupiter-vault-verify-") as tmp_dir:
        result = decrypt_backup(backup_path, Path(tmp_dir) / "verified.sqlite3", passphrase)
    return {"verification": "PASS", "sqlite_integrity": result["sqlite_integrity"],
            "plaintext_bytes": result["plaintext_bytes"], "plaintext_sha256": result["plaintext_sha256"]}
