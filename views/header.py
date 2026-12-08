"""
header.py
---------
Top header bar: current page (breadcrumb), hospital name, a "Fictional demo
data" badge while sample records exist, and a live date/time clock.
"""

import tkinter as tk

import ttkbootstrap as tb
from ttkbootstrap.constants import LEFT, RIGHT, X

import config
from models.settings import Settings
from utils.formatters import now_display
from utils.theme_manager import ThemeManager
from utils.ui import font, load_image


class Header(tb.Frame):
    def __init__(self, master, app):
        super().__init__(master, style="Card.TFrame", padding=(22, 10))
        self.app = app
        palette = ThemeManager.palette()

        left = tb.Frame(self, style="Card.TFrame")
        left.pack(side=LEFT, fill=X, expand=True)
        mark = load_image(config.LOGO_MARK, 30)
        if mark:
            tk.Label(left, autostyle=False, image=mark, bg=palette["card"]).pack(side=LEFT, padx=(0, 10))
        titles = tb.Frame(left, style="Card.TFrame")
        titles.pack(side=LEFT)
        self.page_label = tb.Label(titles, text="", style="CardTitle.TLabel")
        self.page_label.pack(anchor="w")
        self.hospital_label = tb.Label(titles, text="", style="CardSmall.TLabel")
        self.hospital_label.pack(anchor="w")

        right = tb.Frame(self, style="Card.TFrame")
        right.pack(side=RIGHT)
        self.clock_label = tb.Label(right, text="", style="CardMuted.TLabel")
        self.clock_label.pack(side=RIGHT, padx=(14, 0))
        self.demo_badge = tk.Label(right, autostyle=False, text="  FICTIONAL DEMO DATA  ", bg="#FEF3C7", fg="#92400E",
                                   font=font(8, "bold"), padx=4, pady=3)
        self.refresh()
        self._tick()

    def set_page(self, title):
        self.page_label.configure(text=f"{config.APP_NAME}  /  {title}")

    def refresh(self):
        profile = Settings().get_profile()
        self.hospital_label.configure(text=f"{profile['hospital_name']}  •  {config.APP_TAGLINE}")
        if self.app.has_demo_data():
            self.demo_badge.pack(side=RIGHT)
        else:
            self.demo_badge.pack_forget()

    def _tick(self):
        if not self.winfo_exists():
            return
        self.clock_label.configure(text=now_display())
        self.after(20_000, self._tick)
