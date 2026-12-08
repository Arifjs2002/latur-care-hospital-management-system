"""
sidebar.py
----------
Deep-navy navigation sidebar with the Latur Care logo, icon menu items,
the signed-in user and a logout button. Built with plain tk widgets so the
brand colours stay the same in light and dark themes.
"""

import tkinter as tk

import config
from utils.ui import font, load_icon, load_image

NAV_ITEMS = [
    ("dashboard", "Dashboard", "dashboard"),
    ("patients", "Patients", "patients"),
    ("doctors", "Doctors", "doctors"),
    ("appointments", "Appointments", "appointments"),
    ("billing", "Billing & Invoices", "billing"),
    ("medicines", "Medicine Inventory", "medicines"),
    ("reports", "Reports & Analytics", "reports"),
    ("settings", "Settings", "settings"),
]

BG = config.NAVY
HOVER = "#1E293B"
ACTIVE = config.TEAL
TEXT = "#CBD5E1"


class NavItem(tk.Frame):
    def __init__(self, master, key, label, icon, on_click):
        super().__init__(master, bg=BG, cursor="hand2", autostyle=False)
        self.key, self.icon_name = key, icon
        self.active = False
        self.icon_label = tk.Label(self, autostyle=False, image=load_icon(icon, "muted"), bg=BG)
        self.icon_label.pack(side="left", padx=(14, 10), pady=9)
        self.text_label = tk.Label(self, autostyle=False, text=label, bg=BG, fg=TEXT, font=font(10), anchor="w")
        self.text_label.pack(side="left", fill="x", expand=True)
        for widget in (self, self.icon_label, self.text_label):
            widget.bind("<Button-1>", lambda _e: on_click(key))
            widget.bind("<Enter>", lambda _e: self._hover(True))
            widget.bind("<Leave>", lambda _e: self._hover(False))

    def _paint(self, bg, fg, icon_color, weight):
        for widget in (self, self.icon_label, self.text_label):
            widget.configure(bg=bg)
        self.text_label.configure(fg=fg, font=font(10, weight))
        self.icon_label.configure(image=load_icon(self.icon_name, icon_color))

    def _hover(self, inside):
        if not self.active:
            self._paint(HOVER if inside else BG, "#FFFFFF" if inside else TEXT,
                        "white" if inside else "muted", "normal")

    def set_active(self, active):
        self.active = active
        if active:
            self._paint(ACTIVE, "#FFFFFF", "white", "bold")
        else:
            self._paint(BG, TEXT, "muted", "normal")


class Sidebar(tk.Frame):
    def __init__(self, master, on_navigate, on_logout, user=None):
        super().__init__(master, bg=BG, width=228, autostyle=False)
        self.pack_propagate(False)
        self.on_navigate = on_navigate
        self.items = {}

        brand = tk.Frame(self, autostyle=False, bg=BG)
        brand.pack(fill="x", padx=16, pady=(18, 6))
        logo = load_image(config.LOGO_WHITE, 46)
        if logo:
            tk.Label(brand, autostyle=False, image=logo, bg=BG).pack(anchor="w")
        else:
            tk.Label(brand, autostyle=False, text=config.APP_NAME, bg=BG, fg="#FFFFFF", font=font(16, "bold")).pack(anchor="w")

        tk.Frame(self, autostyle=False, bg="#1E293B", height=1).pack(fill="x", padx=16, pady=(12, 10))
        tk.Label(self, autostyle=False, text="MAIN MENU", bg=BG, fg="#64748B", font=font(8, "bold")).pack(
            anchor="w", padx=20, pady=(0, 4))

        menu = tk.Frame(self, autostyle=False, bg=BG)
        menu.pack(fill="x", padx=10)
        for key, label, icon in NAV_ITEMS:
            item = NavItem(menu, key, label, icon, self._clicked)
            item.pack(fill="x", pady=1)
            self.items[key] = item

        footer = tk.Frame(self, autostyle=False, bg=BG)
        footer.pack(side="bottom", fill="x", padx=14, pady=14)
        tk.Frame(footer, autostyle=False, bg="#1E293B", height=1).pack(fill="x", pady=(0, 12))
        name = (user or {}).get("full_name", "Administrator")
        initials = "".join(part[0] for part in name.split()[:2]).upper()
        user_row = tk.Frame(footer, autostyle=False, bg=BG)
        user_row.pack(fill="x")
        avatar = tk.Label(user_row, autostyle=False, text=initials, bg=config.BLUE, fg="#FFFFFF", font=font(10, "bold"),
                          width=3, height=1)
        avatar.pack(side="left", ipady=4)
        info = tk.Frame(user_row, autostyle=False, bg=BG)
        info.pack(side="left", padx=10, fill="x", expand=True)
        tk.Label(info, autostyle=False, text=name, bg=BG, fg="#FFFFFF", font=font(9, "bold"), wraplength=145,
                 justify="left").pack(anchor="w")
        tk.Label(info, autostyle=False, text=(user or {}).get("role", "Administrator"), bg=BG, fg="#94A3B8",
                 font=font(8)).pack(anchor="w")

        logout = tk.Label(footer, autostyle=False, text="  Log out", image=load_icon("logout", "white"), compound="left",
                          bg="#1E293B", fg="#FFFFFF", font=font(9, "bold"), cursor="hand2", pady=7)
        logout.pack(fill="x", pady=(12, 0))
        logout.bind("<Button-1>", lambda _e: on_logout())
        logout.bind("<Enter>", lambda _e: logout.configure(bg=config.DANGER))
        logout.bind("<Leave>", lambda _e: logout.configure(bg="#1E293B"))
        tk.Label(footer, autostyle=False, text=f"Version {config.APP_VERSION}", bg=BG, fg="#475569", font=font(7)).pack(
            pady=(8, 0))

    def _clicked(self, key):
        self.on_navigate(key)

    def set_active(self, active_key):
        for key, item in self.items.items():
            item.set_active(key == active_key)
