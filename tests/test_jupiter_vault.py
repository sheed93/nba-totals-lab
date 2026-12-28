import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from engine.jupiter_archive import JupiterArchive
from engine.jupiter_vault import create_encrypted_backup, decrypt_backup, verify_backup


class JupiterVaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.database = root / "jupiter.sqlite3"
        JupiterArchive(self.database)
        with sqlite3.connect(self.database) as db:
            db.execute("CREATE TABLE vault_test (value TEXT NOT NULL)")
            db.execute("INSERT INTO vault_test VALUES ('jupiter-1.3')")
        self.backup = root / "vault" / "jupiter.sqlite3.enc"
        self.passphrase = "correct-horse-battery-staple-2026"

    def tearDown(self):
        self.tmp.cleanup()

    def test_backup_restore_round_trip(self):
        created = create_encrypted_backup(self.database, self.backup, self.passphrase,
                                          created_at_utc="2026-12-28T18:00:00Z")
        self.assertTrue(self.backup.exists())
        self.assertTrue(Path(created["manifest_path"]).exists())
        self.assertNotIn(self.passphrase, self.backup.read_bytes().decode("latin1"))
        restored = Path(self.tmp.name) / "restored.sqlite3"
        result = decrypt_backup(self.backup, restored, self.passphrase)
        self.assertEqual(result["sqlite_integrity"], "OK")
        with sqlite3.connect(restored) as db:
            self.assertEqual(db.execute("SELECT value FROM vault_test").fetchone()[0], "jupiter-1.3")

    def test_verify_does_not_leave_restored_database(self):
        create_encrypted_backup(self.database, self.backup, self.passphrase)
        result = verify_backup(self.backup, self.passphrase)
        self.assertEqual(result["verification"], "PASS")

    def test_wrong_passphrase_is_rejected(self):
        create_encrypted_backup(self.database, self.backup, self.passphrase)
        with self.assertRaisesRegex(ValueError, "authentication_failed"):
            verify_backup(self.backup, "a-different-long-passphrase")

    def test_tampered_backup_is_rejected(self):
        create_encrypted_backup(self.database, self.backup, self.passphrase)
        payload = bytearray(self.backup.read_bytes())
        payload[-1] ^= 1
        self.backup.write_bytes(payload)
        with self.assertRaisesRegex(ValueError, "authentication_failed"):
            verify_backup(self.backup, self.passphrase)

    def test_live_database_is_not_overwritten(self):
        with self.assertRaisesRegex(ValueError, "must_not_overwrite_live_archive"):
            create_encrypted_backup(self.database, self.database, self.passphrase)

    def test_short_passphrase_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at_least_12"):
            create_encrypted_backup(self.database, self.backup, "short")


if __name__ == "__main__":
    unittest.main()
