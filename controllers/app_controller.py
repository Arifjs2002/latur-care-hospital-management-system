"""
app_controller.py
-----------------
Controller layer.

LaturCareApp  - owns the main window, the login session and the theme.
AppController - creates and swaps module screens inside the content area
                (kept from the original project's design, extended).
"""

import sys
import tkinter as tk

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, LEFT, X, Y, YES

import config
from database.db import Database
from database.seed_data import has_demo_data
from utils import dialogs
from utils.theme_manager import ThemeManager
from views.appointment_view import AppointmentView
from views.billing_view import BillingView
from views.dashboard_view import DashboardView
from views.doctor_view import DoctorView
from views.header import Header
from views.login_view import LoginView
from views.medicine_view import MedicineView
from views.patient_view import PatientView
from views.reports_view import ReportsView
from views.settings_view import SettingsView
from views.sidebar import Sidebar


class AppController:
    """Shows one module screen at a time inside content_frame."""

    VIEWS = {
        "dashboard": ("Dashboard", DashboardView),
        "patients": ("Patients", PatientView),
        "doctors": ("Doctors", DoctorView),
        "appointments": ("Appointments", AppointmentView),
        "billing": ("Billing & Invoices", BillingView),
        "medicines": ("Medicine Inventory", MedicineView),
        "reports": ("Reports & Analytics", ReportsView),
        "settings": ("Settings", SettingsView),
    }

    def __init__(self, content_frame, app):
        self.content_frame = content_frame
        self.app = app
        self.current_key = None
        self.current_view = None

    def show(self, key, **options):
        if key not in self.VIEWS:
            return
        if self.current_view is not None:
            self.current_view.destroy()
        _, view_class = self.VIEWS[key]
        self.current_view = view_class(self.content_frame, self.app, **options)
        self.current_view.pack(fill=BOTH, expand=YES)
        self.current_key = key


class LaturCareApp:
    def __init__(self):
        self.root = tb.Window(title=config.APP_FULL_TITLE, themename="litera")
        ThemeManager.apply(self.root.style, ThemeManager.get_saved_theme())
        self._set_window_icon()
        self._size_window()

        self.current_user = None
        self.sidebar = None
        self.header = None
        self.controller = None
        # Any unexpected error inside a button/handler is logged and shown in
        # a friendly dialog instead of silently failing.
        self.root.report_callback_exception = self._handle_unexpected_error
        self.show_login()

    def _handle_unexpected_error(self, exc_type, exc_value, exc_traceback):
        import os
        import traceback
        from datetime import datetime
        log_path = os.path.join(config.DATA_DIR, "error_log.txt")
        try:
            os.makedirs(config.DATA_DIR, exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as log:
                log.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}]\n")
                log.write("".join(traceback.format_exception(exc_type, exc_value, exc_traceback)))
        except OSError:
            pass
        dialogs.error(self.root, f"An unexpected error occurred:\n{exc_value}\n\n"
                                 f"Details were saved to:\n{log_path}")

    # ------------------------------------------------------------------
    # Window setup
    # ------------------------------------------------------------------
    def _set_window_icon(self):
        try:
            if sys.platform.startswith("win"):
                self.root.iconbitmap(default=config.LOGO_ICO)
            else:
                self._icon_image = tk.PhotoImage(file=config.LOGO_MARK).subsample(8, 8)
                self.root.iconphoto(True, self._icon_image)
        except tk.TclError:
            pass  # icon is cosmetic only

    def _size_window(self):
        screen_w, screen_h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        width, height = min(1366, screen_w), min(768, screen_h - 40)
        x, y = max(0, (screen_w - width) // 2), max(0, (screen_h - height - 40) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(min(1100, screen_w), min(640, screen_h - 60))
        if sys.platform.startswith("win"):
            self.root.state("zoomed")   # start maximised on Windows

    def _clear_root(self):
        for widget in self.root.winfo_children():
            if not isinstance(widget, tk.Toplevel):
                widget.destroy()

    # ------------------------------------------------------------------
    # Session
    # ------------------------------------------------------------------
    def show_login(self):
        self._clear_root()
        self.current_user = None
        LoginView(self.root, on_login_success=self._on_login_success).pack(fill=BOTH, expand=YES)

    def _on_login_success(self, user_row):
        self.current_user = dict(user_row)
        self.build_shell("dashboard")

    def logout(self):
        if dialogs.confirm(self.root, "Do you want to log out of Latur Care?", "Log out"):
            Database().execute(
                "INSERT INTO activity_log (module, action, details) VALUES (?, ?, ?)",
                ("Authentication", "Logout", f"{self.current_user['full_name']} signed out"))
            self.show_login()

    # ------------------------------------------------------------------
    # Main shell: sidebar | (header / content)
    # ------------------------------------------------------------------
    def build_shell(self, start_key="dashboard"):
        self._clear_root()
        shell = tb.Frame(self.root)
        shell.pack(fill=BOTH, expand=YES)

        self.sidebar = Sidebar(shell, on_navigate=self.navigate, on_logout=self.logout,
                               user=self.current_user)
        self.sidebar.pack(side=LEFT, fill=Y)

        right = tb.Frame(shell)
        right.pack(side=LEFT, fill=BOTH, expand=YES)
        self.header = Header(right, self)
        self.header.pack(fill=X)
        tb.Separator(right).pack(fill=X)
        content = tb.Frame(right, padding=(22, 16, 22, 14))
        content.pack(fill=BOTH, expand=YES)

        self.controller = AppController(content, self)
        self.navigate(start_key)

    def navigate(self, key, **options):
        self.sidebar.set_active(key)
        self.header.set_page(AppController.VIEWS[key][0])
        self.controller.show(key, **options)

    def refresh_header(self):
        if self.header:
            self.header.refresh()

    def has_demo_data(self):
        return has_demo_data(Database())

    def apply_theme(self, theme_name):
        """Switch light/dark theme and rebuild the screen with new colours."""
        ThemeManager.save_theme(theme_name)
        ThemeManager.apply(self.root.style, theme_name)
        current = self.controller.current_key if self.controller else "dashboard"
        self.build_shell(current)

    def run(self):
        self.root.mainloop()
