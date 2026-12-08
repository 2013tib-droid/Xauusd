"""Durable deterministic test double, stored outside the protected database."""

from contextlib import closing
import sqlite3


class SyntheticWatermark:
    def __init__(self, path):
        self.path = path

    def provision(self):
        with closing(self._connect()) as db, db:
            db.execute("CREATE TABLE anchor (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("INSERT INTO anchor VALUES (1, 'uninitialized')")

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA synchronous = FULL")
        return db

    def read(self):
        with closing(self._connect()) as db:
            row = db.execute("SELECT value FROM anchor WHERE id = 1").fetchone()
            return row[0] if row else None

    def compare_and_set(self, expected, value):
        with closing(self._connect()) as db, db:
            return db.execute("UPDATE anchor SET value = ? WHERE id = 1 AND value = ?",
                              (value, expected)).rowcount == 1
