"""
settings_view.py
----------------
Settings in five tabs: Hospital Profile, Security (change password),
Appearance (light / dark theme), Data Management (backup, restore, remove
demo data) and About (version, disclaimer and original-source attribution).
"""

import os
import tkinter as tk
from tkinter import filedialog

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, LEFT, X, YES

import config
from database import migrations
from database.db import Database
from database.seed_data import clear_demo_data, has_demo_data
from models.base import ValidationError
from models.settings import DEFAULT_PROFILE, Settings
from models.user import User
from utils import dialogs
from utils.helpers import create_backup, list_backups, open_path, restore_backup
from utils.theme_manager import DARK_THEME, LIGHT_THEME, ThemeManager
from utils.ui import Card, DataTable, PageHeader, card_check, font, load_image, run_safely

PROFILE_LABELS = {
    "hospital_name": "Hospital / clinic name", "hospital_address": "Address",
    "hospital_phone": "Phone number", "hospital_email": "Email address",
    "registration_no": "Registration number",
}


class SettingsView(tb.Frame):
    def __init__(self, master, app, **_options):
        super().__init__(master)
        self.app = app
        self.settings = Settings()
        PageHeader(self, "Settings", "Hospital profile, security, appearance and data management").pack(
            fill=X, pady=(0, 12))
        notebook = tb.Notebook(self)
        notebook.pack(fill=BOTH, expand=YES)
        for title, builder in [("Hospital Profile", self._profile_tab), ("Security", self._security_tab),
                               ("Appearance", self._appearance_tab), ("Data Management", self._data_tab),
                               ("About Latur Care", self._about_tab)]:
            tab = tb.Frame(notebook, style="Card.TFrame", padding=22)
            notebook.add(tab, text=title)
            builder(tab)

    # ------------------------------------------------------------------
    def _profile_tab(self, tab):
        tb.Label(tab, text="Hospital profile", style="CardTitle.TLabel").pack(anchor="w")
        tb.Label(tab, text="Shown in the header and printed on every PDF invoice and report.",
                 style="CardMuted.TLabel").pack(anchor="w", pady=(0, 14))
        profile = self.settings.get_profile()
        self.profile_vars = {}
        form = tb.Frame(tab, style="Card.TFrame")
        form.pack(anchor="w")
        for row, key in enumerate(DEFAULT_PROFILE):
            tb.Label(form, text=PROFILE_LABELS[key], style="FieldLabel.TLabel").grid(row=row, column=0, sticky="w",
                                                                                   pady=6, padx=(0, 16))
            var = tk.StringVar(value=profile[key])
            tb.Entry(form, textvariable=var, width=60).grid(row=row, column=1, sticky="w", pady=6)
            self.profile_vars[key] = var
        tb.Button(tab, text="Save Profile", bootstyle="primary", command=self.save_profile).pack(anchor="w", pady=16)

    def save_profile(self):
        values = {key: var.get() for key, var in self.profile_vars.items()}
        if run_safely(self, lambda: self.settings.save_profile(values), "Hospital profile saved."):
            self.app.refresh_header()

    # ------------------------------------------------------------------
    def _security_tab(self, tab):
        tb.Label(tab, text="Change administrator password", style="CardTitle.TLabel").pack(anchor="w")
        tb.Label(tab, text="Passwords are stored as salted PBKDF2-SHA256 hashes - never as plain text. "
                           "Minimum 8 characters with at least one letter and one number.",
                 style="CardMuted.TLabel").pack(anchor="w", pady=(0, 14))
        form = tb.Frame(tab, style="Card.TFrame")
        form.pack(anchor="w")
        self.password_vars = {}
        self.password_entries = []
        for row, (key, label) in enumerate([("current", "Current password"), ("new", "New password"),
                                            ("confirm", "Confirm new password")]):
            tb.Label(form, text=label, style="FieldLabel.TLabel").grid(row=row, column=0, sticky="w", pady=6,
                                                                       padx=(0, 16))
            var = tk.StringVar()
            entry = tb.Entry(form, textvariable=var, show="•", width=36)
            entry.grid(row=row, column=1, sticky="w", pady=6)
            self.password_vars[key] = var
            self.password_entries.append(entry)
        self.show_password = tk.BooleanVar(value=False)
        card_check(form, "Show passwords", self.show_password, command=self._toggle_passwords).grid(
            row=3, column=1, sticky="w", pady=6)
        tb.Button(tab, text="Change Password", bootstyle="primary", command=self.change_password).pack(
            anchor="w", pady=16)

    def _toggle_passwords(self):
        for entry in self.password_entries:
            entry.configure(show="" if self.show_password.get() else "•")

    def change_password(self):
        username = self.app.current_user["username"]
        values = {k: v.get() for k, v in self.password_vars.items()}
        try:
            User().change_password(username, values["current"], values["new"], values["confirm"])
        except ValidationError as error:
            dialogs.warning(self, str(error))
            return
        for var in self.password_vars.values():
            var.set("")
        dialogs.success(self, "Password changed successfully. Use the new password at your next login.")

    # ------------------------------------------------------------------
    def _appearance_tab(self, tab):
        tb.Label(tab, text="Application theme", style="CardTitle.TLabel").pack(anchor="w")
        tb.Label(tab, text="Your choice is remembered the next time Latur Care starts.",
                 style="CardMuted.TLabel").pack(anchor="w", pady=(0, 14))
        self.theme_var = tk.StringVar(value=ThemeManager.current)
        for value, label, description in [
                (LIGHT_THEME, "Light (recommended)", "Light slate background with teal accents"),
                (DARK_THEME, "Dark", "Deep navy background - easier on the eyes in low light")]:
            row = tb.Frame(tab, style="Card.TFrame")
            row.pack(anchor="w", pady=4)
            card_check(row, label, self.theme_var, value=value, radio=True).pack(side=LEFT)
            tb.Label(row, text=f"  —  {description}", style="CardMuted.TLabel").pack(side=LEFT)
        tb.Button(tab, text="Apply Theme", bootstyle="primary",
                  command=lambda: self.app.apply_theme(self.theme_var.get())).pack(anchor="w", pady=16)

    # ------------------------------------------------------------------
    def _data_tab(self, tab):
        top = tb.Frame(tab, style="Card.TFrame")
        top.pack(fill=X)
        tb.Label(top, text="Backup & restore", style="CardTitle.TLabel").pack(anchor="w")
        tb.Label(top, text="Backups are complete copies of the SQLite database saved in the 'backups' folder. "
                           "Restoring replaces ALL current data; a safety copy is taken automatically first.",
                 style="CardMuted.TLabel", wraplength=900, justify=LEFT).pack(anchor="w", pady=(0, 10))
        buttons = tb.Frame(top, style="Card.TFrame")
        buttons.pack(anchor="w")
        tb.Button(buttons, text="Create Backup Now", bootstyle="primary", command=self.backup).pack(side=LEFT)
        tb.Button(buttons, text="Restore Selected Backup", bootstyle="warning",
                  command=self.restore_selected).pack(side=LEFT, padx=8)
        tb.Button(buttons, text="Restore From File...", bootstyle="warning-outline",
                  command=self.restore_from_file).pack(side=LEFT)
        tb.Button(buttons, text="Open Backups Folder", bootstyle="secondary-outline",
                  command=self.open_backup_folder).pack(side=LEFT, padx=8)

        self.backup_table = DataTable(tab, [("path", "Backup file", 420, "w"), ("size", "Size", 90, "e"),
                                            ("when", "Created", 170, "w")], height=6)
        self.backup_table.pack(fill=BOTH, expand=YES, pady=12)
        self._load_backups()

        demo = tb.Frame(tab, style="Card.TFrame")
        demo.pack(fill=X)
        tb.Label(demo, text="Demonstration data", style="CardTitle.TLabel").pack(anchor="w")
        status = ("Fictional sample records are currently loaded." if has_demo_data(Database())
                  else "No fictional sample records are present.")
        tb.Label(demo, text=f"{status} Remove them before entering real information. Records linked to demo "
                            "patients or doctors are removed too.", style="CardMuted.TLabel", wraplength=900,
                 justify=LEFT).pack(anchor="w", pady=(0, 8))
        tb.Button(demo, text="Remove All Demo Data", bootstyle="danger-outline", command=self.remove_demo).pack(
            anchor="w")
        tb.Label(demo, text=f"Database file: {config.DB_PATH}   •   Schema version "
                            f"{migrations.get_version(Database().connection)}",
                 style="CardSmall.TLabel").pack(anchor="w", pady=(10, 0))

    def _load_backups(self):
        from datetime import datetime
        rows = []
        for path in list_backups():
            rows.append((os.path.basename(path), f"{os.path.getsize(path) / 1024:,.0f} KB",
                         datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d %b %Y, %I:%M %p")))
        self.backup_table.load(rows)

    def backup(self):
        path = run_safely(self, create_backup)
        if path:
            self._load_backups()
            dialogs.success(self, f"Backup created successfully:\n{path}")

    def _restore(self, path):
        if not dialogs.confirm(self, f"Restore the database from:\n{os.path.basename(path)}\n\nAll current data "
                                     "will be replaced. A safety copy of the current data is made first.\n\n"
                                     "Continue?", "Restore database"):
            return
        safety = run_safely(self, lambda: restore_backup(path))
        if safety:
            dialogs.success(self, "Database restored successfully.\n\nSafety copy of the previous data:\n"
                                  f"{os.path.basename(safety)}")
            self.app.build_shell("settings")

    def restore_selected(self):
        name = self.backup_table.selected_id()
        if not name:
            dialogs.info(self, "Select a backup in the list first, or use 'Restore From File...'.")
            return
        self._restore(os.path.join(config.BACKUP_DIR, name))

    def restore_from_file(self):
        path = filedialog.askopenfilename(parent=self, title="Choose a Latur Care backup",
                                          initialdir=config.BACKUP_DIR,
                                          filetypes=[("SQLite database", "*.db"), ("All files", "*.*")])
        if path:
            self._restore(path)

    def open_backup_folder(self):
        os.makedirs(config.BACKUP_DIR, exist_ok=True)
        run_safely(self, lambda: open_path(config.BACKUP_DIR))

    def remove_demo(self):
        db = Database()
        if not has_demo_data(db):
            dialogs.info(self, "There is no demonstration data to remove.")
            return
        if not dialogs.confirm(self, "Remove ALL fictional demonstration records (patients, doctors, medicines, "
                                     "and their appointments and invoices)?\n\nTip: create a backup first.",
                               "Remove demo data"):
            return
        counts = run_safely(self, lambda: clear_demo_data(db))
        if counts:
            dialogs.success(self, f"Removed {counts['patients']} patients, {counts['doctors']} doctors and "
                                  f"{counts['medicines']} medicines.")
            self.app.build_shell("settings")

    # ------------------------------------------------------------------
    def _about_tab(self, tab):
        logo = load_image(config.LOGO_WHITE if ThemeManager.is_dark() else config.LOGO_FULL, 70)
        if logo:
            tk.Label(tab, autostyle=False, image=logo, bg=ThemeManager.palette()["card"]).pack(anchor="w")
        tb.Label(tab, text=config.APP_FULL_TITLE, style="CardTitle.TLabel", font=font(14, "bold")).pack(
            anchor="w", pady=(14, 0))
        tb.Label(tab, text=f"Version {config.APP_VERSION}  •  {config.APP_TAGLINE}",
                 style="CardMuted.TLabel").pack(anchor="w")
        facts = [
            ("Application type", "Desktop application for Windows 10 / 11"),
            ("Technology", "Python, Tkinter + ttkbootstrap, SQLite, Matplotlib, ReportLab, Pillow"),
            ("Disclaimer", config.APP_DISCLAIMER + " All sample records are fictional."),
            ("Original source", f"{config.ORIGINAL_PROJECT} by {config.ORIGINAL_AUTHOR} "
                                f"({config.ORIGINAL_LICENSE}) - {config.ORIGINAL_URL}"),
            ("Customisation", "Re-branded, redesigned and extended as Latur Care for an academic project. "
                              "See CUSTOMIZATION_CHANGELOG.md for inherited vs. new features."),
        ]
        grid = tb.Frame(tab, style="Card.TFrame")
        grid.pack(anchor="w", pady=16, fill=X)
        for row, (label, value) in enumerate(facts):
            tb.Label(grid, text=label, style="FieldLabel.TLabel").grid(row=row, column=0, sticky="nw", pady=5,
                                                                       padx=(0, 20))
            tb.Label(grid, text=value, style="Card.TLabel", wraplength=760, justify=LEFT).grid(
                row=row, column=1, sticky="w", pady=5)
