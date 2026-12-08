"""
validators.py
-------------
Reusable input-validation helpers (extended from the original project).
Every function returns a tuple: (is_valid: bool, message: str).
"""

import re
from datetime import date, datetime

from config import BLOOD_GROUPS, GENDERS


def validate_not_empty(value, field_name):
    if value is None or str(value).strip() == "":
        return False, f"{field_name} is required."
    return True, ""


def validate_name(value, field_name="Name"):
    ok, msg = validate_not_empty(value, field_name)
    if not ok:
        return ok, msg
    value = value.strip()
    if len(value) < 3 or len(value) > 80:
        return False, f"{field_name} must be between 3 and 80 characters."
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]*", value):
        return False, f"{field_name} may contain only letters, spaces, dots and hyphens."
    return True, ""


def validate_phone(phone, field_name="Mobile number"):
    phone = (phone or "").strip()
    if not re.fullmatch(r"[6-9]\d{9}", phone):
        return False, f"{field_name} must be a valid 10-digit Indian mobile number (starting 6-9)."
    return True, ""


def validate_optional_phone(phone, field_name="Phone number"):
    if not (phone or "").strip():
        return True, ""
    return validate_phone(phone, field_name)


def validate_email(email):
    email = (email or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", email):
        return False, "Enter a valid email address (e.g. name@example.com)."
    return True, ""


def validate_number(value, field_name, allow_zero=True, max_value=None):
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return False, f"{field_name} must be a valid number."
    if number < 0 or (not allow_zero and number == 0):
        return False, f"{field_name} must be {'zero or more' if allow_zero else 'greater than zero'}."
    if max_value is not None and number > max_value:
        return False, f"{field_name} cannot be more than {max_value:,.0f}."
    return True, ""


def validate_integer(value, field_name, allow_zero=True, max_value=None):
    text = str(value).strip()
    if not re.fullmatch(r"\d+", text):
        return False, f"{field_name} must be a whole number (no decimals or minus sign)."
    number = int(text)
    if not allow_zero and number == 0:
        return False, f"{field_name} must be greater than zero."
    if max_value is not None and number > max_value:
        return False, f"{field_name} cannot be more than {max_value:,}."
    return True, ""


def parse_date(value):
    return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()


def validate_date(value, field_name="Date"):
    try:
        parse_date(value)
        return True, ""
    except (TypeError, ValueError):
        return False, f"{field_name} must be a valid date in YYYY-MM-DD format."


def validate_date_of_birth(value):
    ok, msg = validate_date(value, "Date of birth")
    if not ok:
        return ok, msg
    dob = parse_date(value)
    if dob > date.today():
        return False, "Date of birth cannot be in the future."
    if (date.today() - dob).days > 120 * 365:
        return False, "Date of birth gives an age above 120 years."
    return True, ""


def validate_not_past(value, field_name="Date"):
    ok, msg = validate_date(value, field_name)
    if not ok:
        return ok, msg
    if parse_date(value) < date.today():
        return False, f"{field_name} cannot be in the past."
    return True, ""


def validate_time(value, field_name="Time"):
    try:
        datetime.strptime(str(value).strip(), "%H:%M")
        return True, ""
    except (TypeError, ValueError):
        return False, f"{field_name} must be in HH:MM (24-hour) format."


def validate_choice(value, choices, field_name):
    if value not in choices:
        return False, f"Please select a valid {field_name.lower()}."
    return True, ""


def validate_gender(value):
    return validate_choice(value, GENDERS, "Gender")


def validate_blood_group(value):
    return validate_choice(value, BLOOD_GROUPS, "Blood group")


def validate_medicine_dates(manufacturing_date, expiry_date):
    for value, name in ((manufacturing_date, "Manufacturing date"), (expiry_date, "Expiry date")):
        ok, msg = validate_date(value, name)
        if not ok:
            return ok, msg
    mfg, exp = parse_date(manufacturing_date), parse_date(expiry_date)
    if mfg > date.today():
        return False, "Manufacturing date cannot be in the future."
    if exp <= mfg:
        return False, "Expiry date must be after the manufacturing date."
    return True, ""


def first_error(*checks):
    """Run several (ok, msg) results and return the first error message, or None."""
    for ok, msg in checks:
        if not ok:
            return msg
    return None
