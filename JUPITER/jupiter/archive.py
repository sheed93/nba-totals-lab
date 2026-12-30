"""Append-only SQLite archive: raw payloads and the facts read from them."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS payloads(
  sha256 TEXT PRIMARY KEY, source TEXT NOT NULL, ingested_at TEXT NOT NULL, content BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS facts(
  sha256 TEXT NOT NULL REFERENCES payloads(sha256), player_id TEXT NOT NULL, game_id TEXT NOT NULL,
  fact TEXT NOT NULL, PRIMARY KEY(sha256, player_id, game_id));
CREATE TABLE IF NOT EXISTS rejected(
  sha256 TEXT NOT NULL REFERENCES payloads(sha256), detail TEXT NOT NULL);
"""


class Archive:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            db.executescript(SCHEMA)
            for table in ("payloads", "facts", "rejected"):
                for action in ("UPDATE", "DELETE"):
                    db.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table} "
                               "BEGIN SELECT RAISE(ABORT, 'append-only archive'); END")

    @contextmanager
    def _open(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:  # commit, or roll back on error
                yield db
        finally:
            db.close()

    def add(self, content, facts, rejected, *, source, ingested_at):
        """Store one payload once. Returns False when it was already archived."""
        digest = hashlib.sha256(content).hexdigest()
        with self._open() as db:
            if db.execute("SELECT 1 FROM payloads WHERE sha256=?", (digest,)).fetchone():
                return False
            db.execute("INSERT INTO payloads VALUES(?,?,?,?)", (digest, source, ingested_at, content))
            db.executemany("INSERT INTO facts VALUES(?,?,?,?)",
                           [(digest, f["player_id"], f["game_id"], json.dumps(f, sort_keys=True)) for f in facts])
            db.executemany("INSERT INTO rejected VALUES(?,?)", [(digest, json.dumps(r)) for r in rejected])
        return True

    def facts(self):
        with self._open() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT fact FROM facts ORDER BY rowid")]

    def audit(self):
        with self._open() as db:
            counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("payloads", "facts", "rejected")}
            corrupt = [digest for digest, content in db.execute("SELECT sha256, content FROM payloads")
                       if hashlib.sha256(content).hexdigest() != digest]
        return dict(counts, corrupt=corrupt)
