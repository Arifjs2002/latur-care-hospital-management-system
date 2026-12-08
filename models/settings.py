"""
settings.py
-----------
Hospital profile and other application settings stored in the
app_settings key/value table.
"""

from models.base import BaseModel, ValidationError
from utils.validators import first_error, validate_email, validate_not_empty, validate_phone

DEFAULT_PROFILE = {
    "hospital_name": "Latur Care Multispeciality Clinic (Demo)",
    "hospital_address": "Demo Address, Main Road, Latur, Maharashtra 413512",
    "hospital_phone": "9000000000",
    "hospital_email": "contact@laturcare.example",
    "registration_no": "DEMO-REG-0000 (Fictional)",
}


class Settings(BaseModel):
    def get(self, key, default=None):
        row = self.db.fetch_one(
            "SELECT setting_value FROM app_settings WHERE setting_key = ?", (key,))
        return row["setting_value"] if row else default

    def set(self, key, value):
        self.db.execute(
            "INSERT INTO app_settings (setting_key, setting_value) VALUES (?, ?) "
            "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value",
            (key, str(value)),
        )

    def get_profile(self):
        return {key: self.get(key, default) for key, default in DEFAULT_PROFILE.items()}

    def save_profile(self, profile):
        error = first_error(
            validate_not_empty(profile.get("hospital_name"), "Hospital name"),
            validate_not_empty(profile.get("hospital_address"), "Address"),
            validate_phone(profile.get("hospital_phone", ""), "Phone number"),
            validate_email(profile.get("hospital_email", "")),
        )
        if error:
            raise ValidationError(error)
        with self.db.transaction():
            for key in DEFAULT_PROFILE:
                self.set(key, (profile.get(key) or "").strip())
            self.log("Settings", "Hospital profile updated", profile.get("hospital_name", ""))
