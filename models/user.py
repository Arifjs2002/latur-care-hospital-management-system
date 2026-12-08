"""
user.py
-------
Administrator authentication: login, failed-attempt lock-out and password
change. Passwords are stored only as salted PBKDF2 hashes.
"""

import time

from models.base import BaseModel, ValidationError
from utils.security import check_password_strength, hash_password, verify_password

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 30


class User(BaseModel):
    # Shared across instances: failed attempts per username (in memory only)
    _failed_attempts = {}
    _locked_until = {}

    def create(self, username, password, full_name, role="Administrator"):
        self.db.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
            (username.strip(), hash_password(password), full_name.strip(), role),
        )

    def seconds_locked(self, username):
        remaining = self._locked_until.get(username.lower(), 0) - time.time()
        return max(0, int(remaining + 0.999))

    def authenticate(self, username, password):
        """Return the user row on success. Raise ValidationError with a
        friendly message on failure."""
        username = (username or "").strip()
        if not username or not password:
            raise ValidationError("Please enter both username and password.")

        key = username.lower()
        locked = self.seconds_locked(username)
        if locked:
            raise ValidationError(
                f"Too many failed attempts. Please wait {locked} seconds and try again.")

        row = self.db.fetch_one("SELECT * FROM users WHERE username = ?", (username,))
        if row is None or not verify_password(password, row["password_hash"]):
            attempts = self._failed_attempts.get(key, 0) + 1
            self._failed_attempts[key] = attempts
            if attempts >= MAX_FAILED_ATTEMPTS:
                self._locked_until[key] = time.time() + LOCKOUT_SECONDS
                self._failed_attempts[key] = 0
                raise ValidationError(
                    f"Too many failed attempts. Login is locked for {LOCKOUT_SECONDS} seconds.")
            left = MAX_FAILED_ATTEMPTS - attempts
            raise ValidationError(
                f"Invalid username or password. {left} attempt(s) remaining before a short lock-out.")

        self._failed_attempts.pop(key, None)
        self.db.execute("UPDATE users SET last_login = ? WHERE user_id = ?",
                        (self.now(), row["user_id"]))
        self.log("Authentication", "Login", f"{row['full_name']} signed in")
        return row

    def change_password(self, username, current_password, new_password, confirm_password):
        row = self.db.fetch_one("SELECT * FROM users WHERE username = ?", (username,))
        if row is None or not verify_password(current_password, row["password_hash"]):
            raise ValidationError("The current password is incorrect.")
        if new_password != confirm_password:
            raise ValidationError("New password and confirmation do not match.")
        if new_password == current_password:
            raise ValidationError("New password must be different from the current password.")
        ok, message = check_password_strength(new_password)
        if not ok:
            raise ValidationError(message)
        self.db.execute("UPDATE users SET password_hash = ? WHERE user_id = ?",
                        (hash_password(new_password), row["user_id"]))
        self.log("Settings", "Password changed", f"Password updated for '{username}'")

    def count(self):
        return self.db.scalar("SELECT COUNT(*) FROM users")
