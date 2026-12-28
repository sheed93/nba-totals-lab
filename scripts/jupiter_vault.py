"""Create, verify or restore encrypted JUPITER archive backups."""
from __future__ import annotations
import argparse
import getpass
import os
from pathlib import Path

from engine.jupiter_vault import create_encrypted_backup, decrypt_backup, verify_backup


def _passphrase() -> str:
    value = os.environ.get("JUPITER_BACKUP_PASSPHRASE")
    if value:
        return value
    return getpass.getpass("JUPITER vault passphrase (never stored): ")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    backup = sub.add_parser("backup")
    backup.add_argument("--database", type=Path, required=True)
    backup.add_argument("--output", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--backup", type=Path, required=True)
    restore = sub.add_parser("restore")
    restore.add_argument("--backup", type=Path, required=True)
    restore.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    password = _passphrase()
    if args.command == "backup":
        result = create_encrypted_backup(args.database, args.output, password)
    elif args.command == "verify":
        result = verify_backup(args.backup, password)
    else:
        result = decrypt_backup(args.backup, args.output, password)
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
