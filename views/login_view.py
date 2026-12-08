"""
login_view.py
-------------
Split-screen login: a navy brand panel on the left and the sign-in card on
the right with show/hide password, inline error messages, and a one-click
"use demo credentials" helper for the project demonstration.
"""

import tkinter as tk

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, YES

import config
from models.base import ValidationError
from models.user import User
from utils.theme_manager import ThemeManager
from utils.ui import font, load_icon, load_image

FEATURES = [
    ("patients", "Patient, doctor & appointment management"),
    ("billing", "Smart billing with professional PDF invoices"),
    ("medicines", "Medicine inventory with stock & expiry alerts"),
    ("reports", "Live dashboard, reports & analytics"),
]


class LoginView(tb.Frame):
    def __init__(self, master, on_login_success):
        super().__init__(master)
        self.on_login_success = on_login_success
        self.user_model = User()
        self.password_visible = False
        self._build_brand_panel()
        self._build_form_panel()

    # ------------------------------------------------------------------
    def _build_brand_panel(self):
        panel = tk.Frame(self, autostyle=False, bg=config.NAVY, width=500)
        panel.pack(side=LEFT, fill="y")
        panel.pack_propagate(False)

        inner = tk.Frame(panel, autostyle=False, bg=config.NAVY)
        inner.place(relx=0.5, rely=0.47, anchor="center", relwidth=0.8)
        logo = load_image(config.LOGO_WHITE, 78)
        if logo:
            tk.Label(inner, autostyle=False, image=logo, bg=config.NAVY).pack(anchor="w")
        tk.Label(inner, autostyle=False, text="Smart Hospital\nManagement System", bg=config.NAVY, fg="#FFFFFF",
                 font=font(24, "bold"), justify="left").pack(anchor="w", pady=(34, 8))
        tk.Label(inner, autostyle=False, text="One secure desktop workspace for your clinic's patients, doctors, "
                 "appointments, billing and pharmacy.", bg=config.NAVY, fg="#94A3B8", font=font(10),
                 wraplength=380, justify="left").pack(anchor="w", pady=(0, 24))
        for icon, text in FEATURES:
            row = tk.Frame(inner, autostyle=False, bg=config.NAVY)
            row.pack(anchor="w", pady=6)
            badge = tk.Frame(row, autostyle=False, bg="#134E4A", width=34, height=34)
            badge.pack(side="left")
            badge.pack_propagate(False)
            tk.Label(badge, autostyle=False, image=load_icon(icon, "white", 18), bg="#134E4A").place(
                relx=0.5, rely=0.5, anchor="center")
            tk.Label(row, autostyle=False, text=text, bg=config.NAVY, fg="#E2E8F0", font=font(10)).pack(side="left", padx=12)

        tk.Label(panel, autostyle=False, text=config.APP_DISCLAIMER, bg=config.NAVY, fg="#64748B", font=font(8),
                 wraplength=420, justify="left").place(relx=0.08, rely=0.94, anchor="sw")

    def _build_form_panel(self):
        right = tb.Frame(self)
        right.pack(side=RIGHT, fill=BOTH, expand=YES)
        palette = ThemeManager.palette()

        card = tb.Frame(right, style="Card.TFrame", padding=(40, 34))
        card.place(relx=0.5, rely=0.48, anchor="center")

        mark = load_image(config.LOGO_MARK, 52)
        if mark:
            tk.Label(card, autostyle=False, image=mark, bg=palette["card"]).pack(anchor="w")
        tb.Label(card, text="Welcome back", style="CardTitle.TLabel", font=font(20, "bold")).pack(
            anchor="w", pady=(14, 0))
        tb.Label(card, text="Sign in to the Latur Care administrator console",
                 style="CardMuted.TLabel").pack(anchor="w", pady=(2, 22))

        tb.Label(card, text="Username", style="FieldLabel.TLabel").pack(anchor="w")
        self.username_var = tk.StringVar()
        self.username_entry = tb.Entry(card, textvariable=self.username_var, width=38, font=font(11))
        self.username_entry.pack(fill=X, pady=(4, 14), ipady=3)

        tb.Label(card, text="Password", style="FieldLabel.TLabel").pack(anchor="w")
        password_row = tb.Frame(card, style="Card.TFrame")
        password_row.pack(fill=X, pady=(4, 4))
        self.password_var = tk.StringVar()
        self.password_entry = tb.Entry(password_row, textvariable=self.password_var, show="•",
                                       font=font(11))
        self.password_entry.pack(side=LEFT, fill=X, expand=YES, ipady=3)
        self.toggle_button = tb.Button(password_row, text="Show", width=6, bootstyle="secondary-outline",
                                       command=self.toggle_password)
        self.toggle_button.pack(side=LEFT, padx=(6, 0))

        self.error_label = tb.Label(card, text="", style="Error.TLabel", wraplength=360, justify=LEFT)
        self.error_label.pack(anchor="w", pady=(8, 4))

        self.login_button = tb.Button(card, text="Sign in", bootstyle="primary", command=self.attempt_login)
        self.login_button.pack(fill=X, ipady=5, pady=(4, 18))

        demo = tk.Frame(card, autostyle=False, bg="#ECFDF5" if not ThemeManager.is_dark() else "#134E4A",
                        highlightthickness=1, highlightbackground="#A7F3D0")
        demo.pack(fill=X)
        demo_bg = demo.cget("bg")
        demo_fg = "#065F46" if not ThemeManager.is_dark() else "#D1FAE5"
        tk.Label(demo, autostyle=False, text="Demonstration login", bg=demo_bg, fg=demo_fg, font=font(9, "bold")).pack(
            anchor="w", padx=12, pady=(8, 0))
        tk.Label(demo, autostyle=False, text=f"Username: {config.DEMO_USERNAME}     Password: {config.DEMO_PASSWORD}",
                 bg=demo_bg, fg=demo_fg, font=font(9)).pack(anchor="w", padx=12)
        fill = tk.Label(demo, autostyle=False, text="Use demo credentials →", bg=demo_bg, fg=config.TEAL,
                        font=font(9, "bold", ), cursor="hand2")
        fill.pack(anchor="w", padx=12, pady=(2, 8))
        fill.bind("<Button-1>", lambda _e: self.fill_demo_credentials())

        tb.Label(right, text=f"{config.APP_FULL_TITLE}  •  Version {config.APP_VERSION}",
                 style="Muted.TLabel").place(relx=0.5, rely=0.97, anchor="s")

        self.username_entry.bind("<Return>", lambda _e: self.password_entry.focus_set())
        self.password_entry.bind("<Return>", lambda _e: self.attempt_login())
        self.after(100, self.username_entry.focus_set)

    # ------------------------------------------------------------------
    def fill_demo_credentials(self):
        self.username_var.set(config.DEMO_USERNAME)
        self.password_var.set(config.DEMO_PASSWORD)
        self.password_entry.focus_set()

    def toggle_password(self):
        self.password_visible = not self.password_visible
        self.password_entry.configure(show="" if self.password_visible else "•")
        self.toggle_button.configure(text="Hide" if self.password_visible else "Show")

    def attempt_login(self):
        self.error_label.configure(text="")
        try:
            user = self.user_model.authenticate(self.username_var.get(), self.password_var.get())
        except ValidationError as error:
            self.error_label.configure(text=str(error))
            self.password_var.set("")
            self.password_entry.focus_set()
            return
        self.on_login_success(user)
