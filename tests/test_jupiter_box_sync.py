import sys
import types
from unittest.mock import MagicMock

boxsdk_stub = types.ModuleType("boxsdk")
boxsdk_stub.Client = MagicMock
boxsdk_stub.CCGAuth = MagicMock
sys.modules["boxsdk"] = boxsdk_stub

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.jupiter_box_sync import (
    CHUNKED_UPLOAD_THRESHOLD,
    DEFAULT_BOX_FOLDER_ID,
    _manifest_path,
    _write_audit,
    execute_backup_cycle,
    load_box_client,
    sha256_file,
    upload_encrypted_file,
    validate_manifest,
    verify_restored_database,
)
from engine.jupiter_vault import create_encrypted_backup


class JupiterBoxSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "source.sqlite3"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE sample (value TEXT)")
            conn.execute("INSERT INTO sample VALUES ('safe')")
        self.vault = self.root / "source.vault"
        self.password = "a-very-long-test-passphrase"
        self.manifest = create_encrypted_backup(self.db, self.vault, self.password)
        self.manifest_path = _manifest_path(self.vault)

    def tearDown(self):
        self.temp.cleanup()

    def test_default_box_folder(self):
        self.assertEqual(DEFAULT_BOX_FOLDER_ID, "452053432308")

    def test_manifest_checks_encrypted_hash(self):
        validated = validate_manifest(self.vault, self.manifest_path)
        self.assertEqual(validated["encrypted_sha256"], sha256_file(self.vault))
        self.vault.write_bytes(self.vault.read_bytes() + b"x")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            validate_manifest(self.vault, self.manifest_path)

    def test_restored_database_matches_manifest_and_integrity(self):
        result = verify_restored_database(self.vault, self.manifest, self.password)
        self.assertEqual(result["sqlite_integrity"], "ok")
        self.assertEqual(result["restored_sha256"], self.manifest["plaintext_sha256"])

    def test_restore_refuses_preexisting_destination(self):
        target = self.root / "existing-restore.sqlite3"
        target.write_text("do not overwrite")
        from engine.jupiter_vault import decrypt_backup
        with self.assertRaises(FileExistsError):
            decrypt_backup(self.vault, target, self.password)
        self.assertEqual(target.read_text(), "do not overwrite")

    def test_plaintext_sha_mismatch_is_rejected(self):
        manifest = dict(self.manifest)
        manifest["plaintext_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Restored database SHA-256"):
            verify_restored_database(self.vault, manifest, self.password)

    def test_vault_backup_refuses_to_overwrite_existing_archive(self):
        with self.assertRaises(FileExistsError):
            create_encrypted_backup(self.db, self.vault, self.password)
        self.assertTrue(self.vault.is_file())

    def test_small_file_uses_standard_upload(self):
        client = Mock()
        path = self.root / "small.vault"
        path.write_bytes(b"small")
        upload_encrypted_file(client, path, "folder")
        client.folder.return_value.upload.assert_called_once_with(
            file_path=str(path), file_name=path.name
        )
        client.folder.return_value.get_chunked_uploader.assert_not_called()

    def test_large_file_uses_chunked_upload(self):
        client = Mock()
        path = self.root / "large.vault"
        with path.open("wb") as stream:
            stream.truncate(CHUNKED_UPLOAD_THRESHOLD + 1)
        upload_encrypted_file(client, path, "folder")
        client.folder.return_value.get_chunked_uploader.assert_called_once_with(
            file_path=str(path), file_name=path.name
        )
        client.folder.return_value.get_chunked_uploader.return_value.start.assert_called_once_with()
        client.folder.return_value.upload.assert_not_called()

    def test_complete_backup_cycle_uploads_both_objects_and_verifies_remote_restore(self):
        from types import SimpleNamespace
        from engine.jupiter_vault import MAGIC

        remote_objects = {}
        uploaded_names = []

        def upload(*, file_path, file_name):
            file_id = f"remote-{len(remote_objects) + 1}"
            remote_objects[file_id] = Path(file_path).read_bytes()
            uploaded_names.append(file_name)
            return SimpleNamespace(id=file_id)

        client = Mock()
        client.folder.return_value.upload.side_effect = upload

        def remote_file(file_id):
            item = Mock()
            item.download_to.side_effect = lambda destination: Path(destination).write_bytes(
                remote_objects[file_id]
            )
            return item

        client.file.side_effect = remote_file
        env = {
            "JUPITER_BACKUP_PASSPHRASE": self.password,
            "BOX_CLIENT_ID": "client",
            "BOX_CLIENT_SECRET": "secret",
            "BOX_USER_ID": "user-123",
        }
        audit = self.root / "logs" / "cycle.jsonl"
        with patch.dict(os.environ, env, clear=True), \
             patch("scripts.jupiter_box_sync.load_box_client", return_value=client):
            result = execute_backup_cycle(
                self.db, self.root / "private-vault", audit, folder_id="452053432308"
            )

        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(result["sqlite_integrity"], "ok")
        self.assertEqual(result["downloaded_sha256"], result["encrypted_sha256"])
        self.assertEqual(
            result["downloaded_manifest_sha256"], result["manifest_sha256"]
        )
        self.assertEqual(len(remote_objects), 2)
        self.assertEqual(len(uploaded_names), 2)
        self.assertTrue(any(name.endswith(".vault") for name in uploaded_names))
        self.assertTrue(any(name.endswith(".vault.manifest.json") for name in uploaded_names))
        self.assertTrue(remote_objects[result["box_file_id"]].startswith(MAGIC))
        self.assertNotEqual(remote_objects[result["box_file_id"]], self.db.read_bytes())
        self.assertTrue(audit.is_file())
        audit_record = json.loads(audit.read_text().splitlines()[0])
        self.assertEqual(audit_record["status"], "SUCCESS")
        self.assertEqual(audit_record["box_manifest_file_id"], result["box_manifest_file_id"])

    def test_audit_appends_valid_jsonl_and_uses_restricted_permissions(self):
        audit = self.root / "logs" / "audit.jsonl"
        _write_audit(audit, {"status": "SUCCESS", "sequence": 1})
        _write_audit(audit, {"status": "FAILED", "sequence": 2})
        rows = [json.loads(line) for line in audit.read_text().splitlines()]
        self.assertEqual([row["sequence"] for row in rows], [1, 2])
        self.assertEqual(audit.stat().st_mode & 0o777, 0o600)

    def test_audit_refuses_symlink_target(self):
        target = self.root / "real-audit.jsonl"
        target.write_text("keep")
        link = self.root / "audit-link.jsonl"
        link.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            _write_audit(link, {"status": "FAILED"})
        self.assertEqual(target.read_text(), "keep")

    def test_audit_failure_does_not_mask_backup_cycle_failure(self):
        missing_database = self.root / "does-not-exist.sqlite3"
        target = self.root / "real-audit.jsonl"
        target.write_text("keep")
        link = self.root / "audit-link.jsonl"
        link.symlink_to(target)
        with self.assertRaises(FileNotFoundError):
            execute_backup_cycle(missing_database, self.root / "vaults", link)
        self.assertEqual(target.read_text(), "keep")

    def test_ccg_user_subject_uses_legacy_sdk_user_argument(self):
        env = {
            "BOX_CLIENT_ID": "client",
            "BOX_CLIENT_SECRET": "secret",
            "BOX_USER_ID": "user-123",
        }
        with patch.dict(os.environ, env, clear=True), \
             patch("scripts.jupiter_box_sync.CCGAuth") as auth_cls, \
             patch("scripts.jupiter_box_sync.Client") as client_cls:
            client = load_box_client()
        auth_cls.assert_called_once_with(
            client_id="client", client_secret="secret", user="user-123"
        )
        client_cls.assert_called_once_with(auth_cls.return_value)
        self.assertIs(client, client_cls.return_value)

    def test_ccg_requires_exactly_one_subject(self):
        env = {
            "BOX_CLIENT_ID": "client",
            "BOX_CLIENT_SECRET": "secret",
            "BOX_ENTERPRISE_ID": "enterprise",
            "BOX_USER_ID": "user",
        }
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(RuntimeError, "exactly one"):
                load_box_client()


if __name__ == "__main__":
    unittest.main()
