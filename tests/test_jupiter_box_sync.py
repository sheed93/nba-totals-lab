import sys
import types
from unittest.mock import MagicMock

boxsdk_stub = types.ModuleType("boxsdk")
boxsdk_stub.Client = MagicMock
boxsdk_stub.CCGAuth = MagicMock
sys.modules.setdefault("boxsdk", boxsdk_stub)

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
        with tempfile.TemporaryDirectory() as restore_dir:
            result = verify_restored_database(
                self.vault, self.manifest, self.password, Path(restore_dir)
            )
        self.assertEqual(result["sqlite_integrity"], "ok")
        self.assertEqual(result["restored_sha256"], self.manifest["plaintext_sha256"])

    def test_restore_refuses_preexisting_destination(self):
        with tempfile.TemporaryDirectory() as restore_dir:
            target = Path(restore_dir) / "restored.sqlite3"
            target.write_text("do not overwrite")
            with self.assertRaises(FileExistsError):
                verify_restored_database(self.vault, self.manifest, self.password, Path(restore_dir))
            self.assertEqual(target.read_text(), "do not overwrite")

    def test_plaintext_sha_mismatch_is_rejected(self):
        manifest = dict(self.manifest)
        manifest["plaintext_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as restore_dir:
            with self.assertRaisesRegex(ValueError, "Restored database SHA-256"):
                verify_restored_database(self.vault, manifest, self.password, Path(restore_dir))

    def test_small_file_uses_standard_upload(self):
        client = Mock()
        path = self.root / "small.vault"
        path.write_bytes(b"small")
        upload_encrypted_file(client, path, "folder")
        client.folder.return_value.upload.assert_called_once_with(
            path=str(path), file_name=path.name
        )
        client.folder.return_value.upload_large_file.assert_not_called()

    def test_large_file_uses_chunked_upload(self):
        client = Mock()
        path = self.root / "large.vault"
        with path.open("wb") as stream:
            stream.truncate(CHUNKED_UPLOAD_THRESHOLD + 1)
        upload_encrypted_file(client, path, "folder")
        client.folder.return_value.upload_large_file.assert_called_once_with(
            file_path=str(path), file_name=path.name
        )
        client.folder.return_value.upload.assert_not_called()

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
