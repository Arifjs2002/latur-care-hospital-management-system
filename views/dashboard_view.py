"""
dashboard_view.py
-----------------
Live overview. EVERY number on this screen is calculated from the database
when the screen opens (or Refresh is clicked) - nothing is hard-coded.
"""

import tkinter as tk
from datetime import datetime

import ttkbootstrap as tb
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, YES
from ttkbootstrap.scrolled import ScrolledFrame

import config
from models.activity import Activity
from models.appointment import Appointment
from models.bill import Bill
from models.doctor import Doctor
from models.medicine import Medicine
from models.patient import Patient
from utils import charts
from utils.formatters import format_date, format_inr, format_time, today_iso
from utils.theme_manager import ThemeManager
from utils.ui import Card, DataTable, PageHeader, StatCard, font

STATUS_COLORS = {"Pending": "#D97706", "Confirmed": config.BLUE, "Completed": config.TEAL,
                 "Cancelled": config.DANGER}


class DashboardView(tb.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.patients, self.doctors = Patient(), Doctor()
        self.appointments, self.bills = Appointment(), Bill()
        self.medicines, self.activity = Medicine(), Activity()
        self._build()
        self.refresh()

    def _build(self):
        hour = datetime.now().hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        name = (self.app.current_user or {}).get("full_name", "Administrator")
        PageHeader(self, "Dashboard", f"{greeting}, {name}. Here is today's hospital overview.",
                   [("Refresh", "secondary-outline", self.refresh),
                    ("New Appointment", "primary", lambda: self.app.navigate("appointments", open_new=True),
                     "plus")]).pack(fill=X, pady=(0, 10))

        scroller = ScrolledFrame(self, autohide=True)
        scroller.pack(fill=BOTH, expand=YES)
        body = tb.Frame(scroller, padding=(0, 0, 14, 0))   # right padding keeps clear of the scrollbar
        body.pack(fill=BOTH, expand=YES)

        # Alert banner (filled in refresh)
        self.alert = tk.Frame(body, autostyle=False, bg="#FEF3C7", highlightthickness=1, highlightbackground="#FCD34D")
        self.alert_label = tk.Label(self.alert, autostyle=False, bg="#FEF3C7", fg="#92400E", font=font(9, "bold"),
                                    anchor="w")
        self.alert_label.pack(side=LEFT, padx=12, pady=7)
        link = tk.Label(self.alert, autostyle=False, text="Open inventory →", bg="#FEF3C7", fg="#B45309",
                        font=font(9, "bold"), cursor="hand2")
        link.pack(side=RIGHT, padx=12)
        link.bind("<Button-1>", lambda _e: self.app.navigate("medicines"))

        # Statistic cards (2 rows x 4)
        self.cards_frame = tb.Frame(body)
        self.cards_frame.pack(fill=X, pady=(0, 12))
        specs = [
            ("patients", "Total Patients", "patients", config.TEAL, "patients"),
            ("doctors", "Total Doctors", "doctors", config.BLUE, "doctors"),
            ("today", "Today's Appointments", "appointments", "#7C3AED", "appointments"),
            ("pending", "Pending Appointments", "clock", "#D97706", "appointments"),
            ("completed", "Completed Appointments", "check", "#059669", "appointments"),
            ("revenue", "Total Revenue", "rupee", config.NAVY, "billing"),
            ("medicines", "Available Medicines", "medicines", "#0891B2", "medicines"),
            ("low_stock", "Low Stock Alerts", "alert", config.DANGER, "medicines"),
        ]
        self.cards = {}
        for index, (key, title, icon, accent, target) in enumerate(specs):
            card = StatCard(self.cards_frame, title, icon, accent,
                            command=lambda t=target: self.app.navigate(t))
            card.grid(row=index // 4, column=index % 4, sticky="nsew",
                      padx=(0 if index % 4 == 0 else 6, 0 if index % 4 == 3 else 6), pady=6)
            self.cards[key] = card
        for column in range(4):
            self.cards_frame.columnconfigure(column, weight=1, uniform="cards")

        # Charts row
        charts_row = tb.Frame(body)
        charts_row.pack(fill=X, pady=(0, 12))
        charts_row.columnconfigure(0, weight=3, uniform="charts")
        charts_row.columnconfigure(1, weight=2, uniform="charts")
        self.revenue_card = Card(charts_row, "Monthly Revenue", subtitle="collected, last 6 months")
        self.revenue_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.status_card = Card(charts_row, "Appointment Statistics", subtitle="all time")
        self.status_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # Tables row
        tables_row = tb.Frame(body)
        tables_row.pack(fill=X)
        tables_row.columnconfigure(0, weight=3, uniform="tables")
        tables_row.columnconfigure(1, weight=2, uniform="tables")
        recent_card = Card(tables_row, "Recent Appointments")
        recent_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.recent_table = DataTable(
            recent_card.body,
            [("id", "ID", 95, "w"), ("date", "Date", 90, "w"), ("time", "Time", 70, "w"),
             ("patient", "Patient", 130, "w"), ("doctor", "Doctor", 140, "w"), ("status", "Status", 85, "w")],
            height=7, tag_colors=STATUS_COLORS)
        self.recent_table.pack(fill=BOTH, expand=YES)

        activity_card = Card(tables_row, "Recent Activities")
        activity_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.activity_box = tb.Frame(activity_card.body, style="Card.TFrame")
        self.activity_box.pack(fill=BOTH, expand=YES)

        self._canvases = []

    # ------------------------------------------------------------------
    def refresh(self):
        today = today_iso()
        breakdown = self.appointments.status_breakdown()
        low_stock = self.medicines.get_low_stock()
        expired = self.medicines.get_expired()
        expiring = self.medicines.get_expiring_soon()

        self.cards["patients"].set(f"{self.patients.count():,}", "registered patients")
        active = self.doctors.count(active_only=True)
        self.cards["doctors"].set(self.doctors.count(), f"{active} active")
        self.cards["today"].set(self.appointments.count_on(today), format_date(today))
        self.cards["pending"].set(breakdown["Pending"], f"{breakdown['Confirmed']} confirmed")
        self.cards["completed"].set(f"{breakdown['Completed']:,}", f"{breakdown['Cancelled']} cancelled")
        self.cards["revenue"].set(format_inr(self.bills.total_revenue(), 0),
                                  f"{format_inr(self.bills.outstanding(), 0)} outstanding")
        self.cards["medicines"].set(self.medicines.available_count(),
                                    f"{int(self.medicines.total_units()):,} units in stock")
        self.cards["low_stock"].set(len(low_stock), f"{len(expired)} expired batch(es)")

        messages = []
        if low_stock:
            messages.append(f"{len(low_stock)} medicine(s) at or below re-order level")
        if expired:
            messages.append(f"{len(expired)} expired batch(es)")
        if expiring:
            messages.append(f"{len(expiring)} expiring within {config.EXPIRY_WARNING_DAYS} days")
        if messages:
            self.alert_label.configure(text="⚠  Inventory attention needed: " + "  •  ".join(messages))
            self.alert.pack(fill=X, pady=(0, 6), before=self.cards_frame)
        else:
            self.alert.pack_forget()

        self._draw_charts(breakdown)

        rows, tags = [], []
        for r in self.appointments.get_recent(9):
            rows.append((r["appointment_id"], format_date(r["appointment_date"]),
                         format_time(r["appointment_time"]), r["patient_name"], r["doctor_name"], r["status"]))
            tags.append(r["status"])
        self.recent_table.load(rows, tags)

        for child in self.activity_box.winfo_children():
            child.destroy()
        entries = self.activity.get_recent(7)
        if not entries:
            tb.Label(self.activity_box, text="No activity yet", style="CardMuted.TLabel").pack(anchor="w")
        palette = ThemeManager.palette()
        for entry in entries:
            row = tb.Frame(self.activity_box, style="Card.TFrame")
            row.pack(fill=X, pady=3)
            tk.Frame(row, autostyle=False, bg=config.TEAL, width=4, height=30).pack(side=LEFT, padx=(0, 8))
            text = tb.Frame(row, style="Card.TFrame")
            text.pack(side=LEFT, fill=X, expand=YES)
            tb.Label(text, text=f"{entry['action']}  ·  {entry['module']}",
                     style="CardBold.TLabel", font=font(9, "bold")).pack(anchor="w")
            when = datetime.strptime(entry["created_at"], "%Y-%m-%d %H:%M:%S").strftime("%d %b, %I:%M %p")
            details = (entry["details"] or "")[:52]
            tb.Label(text, text=f"{when}  —  {details}", style="CardSmall.TLabel").pack(anchor="w")
        self.app.refresh_header()
        _ = palette

    def _draw_charts(self, breakdown):
        for canvas in self._canvases:
            canvas.get_tk_widget().destroy()
        self._canvases = []
        dark = ThemeManager.is_dark()

        monthly = self.bills.monthly_revenue(6)
        figure, colors = charts.new_figure(6.2, 2.45, dark)
        charts.draw_bar(figure, colors, [label[:3] + " " + label[-2:] for label, _ in monthly],
                        [value for _, value in monthly], currency=True)
        self._embed(figure, self.revenue_card.body)

        labels = [k for k, v in breakdown.items() if v]
        figure, colors = charts.new_figure(4.2, 2.45, dark)
        charts.draw_donut(figure, colors, labels, [breakdown[k] for k in labels])
        self._embed(figure, self.status_card.body)

    def _embed(self, figure, parent):
        canvas = FigureCanvasTkAgg(figure, master=parent)
        canvas.draw()
        widget = canvas.get_tk_widget()
        widget.configure(height=245, highlightthickness=0)
        widget.pack(fill=X, expand=YES)
        self._canvases.append(canvas)
