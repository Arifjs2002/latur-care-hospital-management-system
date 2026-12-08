"""
config.py
---------
Central place for application-wide constants: brand identity, colour
palette, fonts and file paths.

All paths are RELATIVE to the application folder, so the project works from
any drive or folder (e.g. D:\\Projects\\Latur_Care or a USB stick).
"""

import os
import sys

# ----------------------------------------------------------------------
# Brand identity
# ----------------------------------------------------------------------
APP_NAME = "Latur Care"
APP_FULL_TITLE = "Latur Care \u2013 Smart Hospital Management System"
APP_TAGLINE = "Simplifying Healthcare Management"
APP_VERSION = "1.0.0"
APP_DISCLAIMER = (
    "Latur Care is a fictional academic healthcare management application. "
    "It is not an actual hospital or government healthcare service."
)

ORIGINAL_PROJECT = "Hospital Management System (MediCare HMS)"
ORIGINAL_AUTHOR = "Anuj Jakhotiya"
ORIGINAL_LICENSE = "MIT License"
ORIGINAL_URL = "https://github.com/anujjakhotiya/Hospital-Management-System"

# Demonstration login (created automatically on first launch)
DEMO_USERNAME = "admin"
DEMO_PASSWORD = "Admin@123"

# ----------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------
if getattr(sys, "frozen", False):
    # Running as a PyInstaller EXE: read-only bundled files live in a temp
    # folder (sys._MEIPASS); writable data lives next to the EXE.
    RESOURCE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    APP_DIR = os.path.dirname(sys.executable)
else:
    RESOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
    APP_DIR = RESOURCE_DIR

ASSETS_DIR = os.path.join(RESOURCE_DIR, "assets")
ICONS_DIR = os.path.join(ASSETS_DIR, "icons")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
SCHEMA_PATH = os.path.join(RESOURCE_DIR, "database", "schema.sql")

# Writable folders. LATUR_CARE_DATA_DIR lets the automated tests use a
# temporary folder without touching the real database.
DATA_DIR = os.environ.get("LATUR_CARE_DATA_DIR", os.path.join(APP_DIR, "data"))
DB_PATH = os.path.join(DATA_DIR, "latur_care.db")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
PHOTOS_DIR = os.path.join(DATA_DIR, "patient_photos")
BACKUP_DIR = os.environ.get("LATUR_CARE_BACKUP_DIR", os.path.join(APP_DIR, "backups"))
REPORTS_DIR = os.environ.get("LATUR_CARE_REPORTS_DIR", os.path.join(APP_DIR, "reports"))
INVOICES_DIR = os.path.join(REPORTS_DIR, "invoices")
EXPORTS_DIR = os.path.join(REPORTS_DIR, "exports")

LOGO_FULL = os.path.join(ASSETS_DIR, "logo.png")
LOGO_WHITE = os.path.join(ASSETS_DIR, "logo_white.png")
LOGO_MARK = os.path.join(ASSETS_DIR, "logo_mark.png")
LOGO_ICO = os.path.join(ASSETS_DIR, "latur_care.ico")

# ----------------------------------------------------------------------
# Colour palette (brand colours from the project brief)
# ----------------------------------------------------------------------
NAVY = "#0F172A"
TEAL = "#0D9488"
BLUE = "#2563EB"
LIGHT_BG = "#F1F5F9"
WHITE = "#FFFFFF"

SLATE_700 = "#334155"
SLATE_500 = "#64748B"
SLATE_400 = "#94A3B8"
SLATE_300 = "#CBD5E1"
SLATE_200 = "#E2E8F0"
NAVY_LIGHT = "#1E293B"
SUCCESS = "#16A34A"
WARNING = "#F59E0B"
DANGER = "#DC2626"

# ----------------------------------------------------------------------
# Fonts: Segoe UI is the native Windows 10/11 UI font.
# ----------------------------------------------------------------------
FONT_FAMILY = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"

# ----------------------------------------------------------------------
# Business rules
# ----------------------------------------------------------------------
LOW_STOCK_DEFAULT = 20          # default re-order level for a medicine
EXPIRY_WARNING_DAYS = 30        # "expiring soon" window
SLOT_MINUTES = 30               # appointment slot length
BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
GENDERS = ["Male", "Female", "Other"]
APPOINTMENT_STATUSES = ["Pending", "Confirmed", "Completed", "Cancelled"]
PAYMENT_STATUSES = ["Paid", "Unpaid"]
PAYMENT_METHODS = ["Cash", "UPI", "Debit/Credit Card", "Net Banking", "Insurance"]
DOCTOR_STATUSES = ["Active", "Inactive"]
MEDICINE_CATEGORIES = [
    "Tablet", "Capsule", "Syrup", "Injection", "Ointment", "Drops", "Inhaler", "Other",
]
AVAILABILITY_PRESETS = {
    "Mon - Sat": "Mon,Tue,Wed,Thu,Fri,Sat",
    "Mon - Fri": "Mon,Tue,Wed,Thu,Fri",
    "All Days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
    "Mon, Wed, Fri": "Mon,Wed,Fri",
    "Tue, Thu, Sat": "Tue,Thu,Sat",
}
TIME_OPTIONS = [f"{h:02d}:{m:02d}" for h in range(7, 23) for m in (0, 30)]
CITIES = ["Latur", "Ausa", "Nilanga", "Udgir", "Ahmedpur", "Renapur", "Chakur"]
