"""
base.py
-------
Common features shared by every model class.

Bug fixed from the original project: IDs used to be generated as
COUNT(*) + 1. After deleting a record that produced an ID that already
existed and the insert crashed. Here the next ID is based on the highest
number used so far (see next_id), so IDs are always unique and never reused.
"""

from datetime import datetime

from database.db import Database, DatabaseError  # noqa: F401  (re-exported)


class ValidationError(Exception):
    """Raised by models when user input breaks a business rule."""


class BaseModel:
    def __init__(self):
        self.db = Database()

    def next_id(self, table, column, prefix, width):
        """Return the next ID such as LC-PAT-0007 for prefix 'LC-PAT-'.

        next number = 1 + the larger of
          (a) the highest number currently in the table, and
          (b) the last number ever issued (stored in app_settings),
        so a deleted record's ID is never given to a new record.
        Always called inside the caller's transaction."""
        start = len(prefix) + 1  # SQLite SUBSTR is 1-based
        # table/column names come from our own code, never from user input.
        highest = self.db.scalar(
            f"SELECT MAX(CAST(SUBSTR({column}, ?) AS INTEGER)) FROM {table} "
            f"WHERE {column} LIKE ?",
            (start, prefix + "%"),
            default=0,
        )
        counter_key = f"last_id_{table}"
        last_issued = self.db.scalar(
            "SELECT CAST(setting_value AS INTEGER) FROM app_settings WHERE setting_key = ?",
            (counter_key,), default=0)
        next_number = max(int(highest), int(last_issued)) + 1
        self.db.execute(
            "INSERT INTO app_settings (setting_key, setting_value) VALUES (?, ?) "
            "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value",
            (counter_key, str(next_number)))
        return f"{prefix}{next_number:0{width}d}"

    def log(self, module, action, details=""):
        self.db.execute(
            "INSERT INTO activity_log (module, action, details) VALUES (?, ?, ?)",
            (module, action, details),
        )

    @staticmethod
    def now():
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
