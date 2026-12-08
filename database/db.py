"""
db.py
-----
SQLite connection manager used by every model.

Key ideas (useful for the viva):
* Singleton  - the whole application shares ONE connection object.
* Foreign keys are switched ON for every connection (SQLite default is OFF).
* All queries use "?" placeholders (parameterised SQL) - never string
  formatting - which prevents SQL injection.
* transaction() wraps related statements in BEGIN ... COMMIT and rolls
  everything back automatically if any statement fails.
* On first launch the database file, tables, admin account and fictional
  demonstration data are created automatically.
"""

import os
import sqlite3
from contextlib import contextmanager

import config
from database import migrations


class DatabaseError(Exception):
    """Raised with a user-friendly message when a database rule is broken."""


class Database:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            instance = super().__new__(cls)
            instance.connection = None
            instance._transaction_depth = 0
            cls._instance = instance
            instance._open()
        return cls._instance

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------
    def _open(self):
        os.makedirs(config.DATA_DIR, exist_ok=True)
        # isolation_level=None -> autocommit mode; we control transactions
        # ourselves with BEGIN / COMMIT in transaction().
        self.connection = sqlite3.connect(config.DB_PATH, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        migrations.migrate(self.connection, config.DB_PATH)
        # Imported here to avoid a circular import (seed_data uses models).
        from database.seed_data import ensure_initial_data
        ensure_initial_data(self)

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def reconnect(self):
        """Re-open the database (used after restoring a backup)."""
        self.close()
        self._transaction_depth = 0
        self._open()

    @classmethod
    def reset_instance(cls):
        """Close and forget the shared connection (used by automated tests)."""
        if cls._instance is not None:
            cls._instance.close()
        cls._instance = None

    # ------------------------------------------------------------------
    # Query helpers
    # ------------------------------------------------------------------
    def execute(self, query, params=()):
        try:
            return self.connection.execute(query, params)
        except sqlite3.IntegrityError as error:
            raise DatabaseError(_friendly_integrity_message(error)) from error

    def executemany(self, query, seq_of_params):
        try:
            return self.connection.executemany(query, seq_of_params)
        except sqlite3.IntegrityError as error:
            raise DatabaseError(_friendly_integrity_message(error)) from error

    def fetch_all(self, query, params=()):
        return self.connection.execute(query, params).fetchall()

    def fetch_one(self, query, params=()):
        return self.connection.execute(query, params).fetchone()

    def scalar(self, query, params=(), default=0):
        row = self.connection.execute(query, params).fetchone()
        if row is None or row[0] is None:
            return default
        return row[0]

    @contextmanager
    def transaction(self):
        """
        Group several statements so they succeed or fail together.

            with db.transaction():
                db.execute("INSERT ...")
                db.execute("UPDATE ...")
        """
        outermost = self._transaction_depth == 0
        if outermost:
            self.connection.execute("BEGIN IMMEDIATE")
        self._transaction_depth += 1
        try:
            yield self
        except Exception:
            self._transaction_depth -= 1
            if outermost:
                self.connection.execute("ROLLBACK")
            raise
        else:
            self._transaction_depth -= 1
            if outermost:
                self.connection.execute("COMMIT")

    # ------------------------------------------------------------------
    # Backup (uses SQLite's online backup API - safe while the app is open)
    # ------------------------------------------------------------------
    def backup_to(self, destination_path):
        target = sqlite3.connect(destination_path)
        try:
            self.connection.backup(target)
        finally:
            target.close()


def _friendly_integrity_message(error):
    text = str(error)
    if "FOREIGN KEY" in text:
        return ("This record is linked to other records (appointments, invoices "
                "or stock history) and cannot be changed or removed this way.")
    if "UNIQUE" in text:
        if "appointments" in text:
            return "This doctor already has an appointment at the selected date and time."
        if "doctors.email" in text:
            return "Another doctor already uses this email address."
        if "patients" in text:
            return "A patient with the same name and mobile number already exists."
        if "medicines" in text:
            return "A medicine with the same name and batch number already exists."
        if "users" in text:
            return "This username is already taken."
        return "A record with the same details already exists."
    if "CHECK" in text:
        return "One of the values is not allowed (for example a negative amount or quantity)."
    if "NOT NULL" in text:
        return "A required field is missing."
    return f"Database rule violated: {text}"
