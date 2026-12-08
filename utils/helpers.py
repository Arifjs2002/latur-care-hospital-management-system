"""
helpers.py
----------
Small shared helpers: CSV export, opening files/folders, safe file names,
and database backup & restore.
"""

import csv
import glob
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime

import config
from database import migrations
from database.db import Database

REQUIRED_TABLES = {"users", "patients", "doctors", "appointments", "medicines", "bills"}


# ----------------------------------------------------------------------
# Files
# ----------------------------------------------------------------------
def safe_filename(text):
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", text).strip("_")


def timestamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def open_path(path):
    """Open a file or folder with the default Windows program."""
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: S606 - local file chosen by the user
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def export_csv(path, headers, rows):
    """Write rows to CSV. utf-8-sig makes Excel show the ₹ symbol correctly."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(["" if value is None else value for value in row])
    return path


# ----------------------------------------------------------------------
# Backup & restore
# ----------------------------------------------------------------------
def create_backup(label="backup"):
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    path = os.path.join(config.BACKUP_DIR, f"latur_care_{label}_{timestamp()}.db")
    db = Database()
    db.backup_to(path)
    if label == "backup":
        db.execute("INSERT INTO activity_log (module, action, details) VALUES (?, ?, ?)",
                   ("Settings", "Database backup created", os.path.basename(path)))
    return path


def list_backups():
    files = glob.glob(os.path.join(config.BACKUP_DIR, "*.db"))
    return sorted(files, key=os.path.getmtime, reverse=True)


def validate_backup_file(path):
    """Return (ok, message). Checks that the file is a healthy Latur Care DB."""
    if not os.path.isfile(path):
        return False, "The selected backup file does not exist."
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                return False, "The backup file is damaged (integrity check failed)."
            tables = {r[0] for r in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
            missing = REQUIRED_TABLES - tables
            if missing:
                return False, ("This file is not a Latur Care database backup "
                               f"(missing tables: {', '.join(sorted(missing))}).")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > migrations.LATEST_VERSION:
                return False, "This backup was made by a newer version of Latur Care."
        finally:
            connection.close()
    except sqlite3.DatabaseError:
        return False, "The selected file is not a valid SQLite database."
    return True, ""


def restore_backup(path):
    """Replace the live database with a backup. A safety copy of the current
    database is taken first and put back automatically if anything fails."""
    ok, message = validate_backup_file(path)
    if not ok:
        raise ValueError(message)
    safety_copy = create_backup(label="before_restore")
    db = Database()
    db.close()
    try:
        for suffix in ("-wal", "-shm", "-journal"):
            if os.path.exists(config.DB_PATH + suffix):
                os.remove(config.DB_PATH + suffix)
        shutil.copy2(path, config.DB_PATH)
        db.reconnect()   # also applies migrations if the backup is older
    except Exception:
        db.close()
        shutil.copy2(safety_copy, config.DB_PATH)
        db.reconnect()
        raise
    db.execute("INSERT INTO activity_log (module, action, details) VALUES (?, ?, ?)",
               ("Settings", "Database restored", os.path.basename(path)))
    return safety_copy
