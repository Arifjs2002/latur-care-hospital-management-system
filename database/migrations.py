"""
migrations.py
-------------
Safe, versioned database upgrades.

SQLite stores a small integer called "user_version" inside every database
file. We use it as the schema version number:

    version 0  -> brand new, empty file
    version 1  -> base tables from schema.sql
    version 2  -> performance indexes, duplicate-prevention indexes,
                  appointment-conflict index and users.last_login column

When the application starts, every migration newer than the file's version
is applied in order, each one inside its own transaction. If an existing
database needs upgrading, a safety copy is taken first.
"""

import os
import shutil
import sqlite3
from datetime import datetime

import config

LATEST_VERSION = 2


def _run_sql_script(connection, script_text):
    """Execute a multi-statement SQL script statement-by-statement so that it
    can run inside our own transaction (executescript() would auto-commit)."""
    buffer = ""
    for line in script_text.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statement = buffer.strip()
            buffer = ""
            if statement:
                connection.execute(statement)


def _migration_1(connection):
    with open(config.SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
        _run_sql_script(connection, schema_file.read())


def _migration_2(connection):
    statements = [
        # Faster searching / filtering / dashboard queries
        "CREATE INDEX IF NOT EXISTS idx_patients_name ON patients (full_name)",
        "CREATE INDEX IF NOT EXISTS idx_appointments_date ON appointments (appointment_date)",
        "CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments (patient_id)",
        "CREATE INDEX IF NOT EXISTS idx_bills_date ON bills (invoice_date)",
        "CREATE INDEX IF NOT EXISTS idx_bills_patient ON bills (patient_id)",
        "CREATE INDEX IF NOT EXISTS idx_medicines_expiry ON medicines (expiry_date)",
        # Duplicate prevention: same name + same mobile = same patient
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_patient_name_mobile "
        "ON patients (full_name COLLATE NOCASE, mobile)",
        # Appointment conflict prevention enforced by the database itself:
        # one doctor cannot have two active appointments in the same slot.
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_doctor_slot ON appointments "
        "(doctor_id, appointment_date, appointment_time) WHERE status <> 'Cancelled'",
        "ALTER TABLE users ADD COLUMN last_login TEXT",
    ]
    for statement in statements:
        connection.execute(statement)


MIGRATIONS = {
    1: _migration_1,
    2: _migration_2,
}


def get_version(connection):
    return connection.execute("PRAGMA user_version").fetchone()[0]


def migrate(connection, db_path=None):
    """Bring the database up to LATEST_VERSION. Returns the final version."""
    current = get_version(connection)
    if current > LATEST_VERSION:
        raise RuntimeError(
            "This database was created by a newer version of Latur Care "
            f"(schema v{current}). Please update the application."
        )
    if current == LATEST_VERSION:
        return current

    # Existing data is about to be upgraded -> keep a safety copy first.
    if current > 0 and db_path and os.path.exists(db_path):
        os.makedirs(config.BACKUP_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(db_path, os.path.join(
            config.BACKUP_DIR, f"pre_migration_v{current}_{stamp}.db"))

    for version in range(current + 1, LATEST_VERSION + 1):
        connection.execute("BEGIN IMMEDIATE")
        try:
            MIGRATIONS[version](connection)
            # PRAGMA does not accept "?" placeholders; version is an int we control.
            connection.execute(f"PRAGMA user_version = {int(version)}")
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
    return get_version(connection)
