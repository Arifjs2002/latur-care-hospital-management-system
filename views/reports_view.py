"""
reports_view.py
---------------
Reports & analytics: choose a report and a date range, preview the summary,
chart and table (all built from live database records), then export to CSV
or a branded PDF.
"""

import os
import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog

import ttkbootstrap as tb
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, YES

import config
from models.reports import REPORT_TYPES, ReportService
from models.settings import Settings
from utils import charts, dialogs
from utils.helpers import export_csv, open_path, safe_filename, timestamp
from utils.pdf_generator import generate_report_pdf
from utils.theme_manager import ThemeManager
from utils.ui import Card, DataTable, DatePicker, PageHeader, font, run_safely
from utils.validators import validate_date

QUICK_RANGES = ["All time", "Today", "Last 7 days", "This month", "Last 30 days", "Last 90 days",
                "This year", "Custom"]


class ReportsView(tb.Frame):
    def __init__(self, master, app, **_options):
        super().__init__(master)
        self.app = app
        self.service = ReportService()
        self.result = None
        self._canvas = None
        self._build()
        self.generate()

    def _build(self):
        PageHeader(self, "Reports & Analytics", "Live reports generated from stored hospital records",
                   [("Export PDF", "primary", self.export_pdf), ("Export CSV", "secondary-outline",
                                                                 self.export_csv)]).pack(fill=X, pady=(0, 12))

        controls = Card(self, padding=(14, 10))
        controls.pack(fill=X, pady=(0, 10))
        bar = controls.body
        self.type_var = tk.StringVar(value=REPORT_TYPES[0])
        self.range_var = tk.StringVar(value="All time")
        tb.Label(bar, text="Report", style="CardSmall.TLabel").grid(row=0, column=0, sticky="w")
        report = tb.Combobox(bar, textvariable=self.type_var, values=REPORT_TYPES, state="readonly", width=26)
        report.grid(row=1, column=0, padx=(0, 10), sticky="w")
        report.bind("<<ComboboxSelected>>", lambda _e: self.generate())
        tb.Label(bar, text="Period", style="CardSmall.TLabel").grid(row=0, column=1, sticky="w")
        period = tb.Combobox(bar, textvariable=self.range_var, values=QUICK_RANGES, state="readonly", width=14)
        period.grid(row=1, column=1, padx=(0, 10))
        period.bind("<<ComboboxSelected>>", lambda _e: self.apply_quick_range())
        tb.Label(bar, text="From date", style="CardSmall.TLabel").grid(row=0, column=2, sticky="w")
        self.from_picker = DatePicker(bar, allow_empty=True, width=11, style_name="Card.TFrame",
                                      on_change=lambda: self.range_var.set("Custom"))
        self.from_picker.grid(row=1, column=2, padx=(0, 10))
        tb.Label(bar, text="To date", style="CardSmall.TLabel").grid(row=0, column=3, sticky="w")
        self.to_picker = DatePicker(bar, allow_empty=True, width=11, style_name="Card.TFrame",
                                    on_change=lambda: self.range_var.set("Custom"))
        self.to_picker.grid(row=1, column=3, padx=(0, 10))
        tb.Button(bar, text="Generate Report", bootstyle="info", command=self.generate).grid(row=1, column=4)
        self.period_label = tb.Label(bar, text="", style="CardSmall.TLabel")
        self.period_label.grid(row=1, column=5, sticky="w", padx=12)
        bar.columnconfigure(5, weight=1)

        self.summary_frame = tb.Frame(self)
        self.summary_frame.pack(fill=X, pady=(0, 10))

        content = tb.Frame(self)
        content.pack(fill=BOTH, expand=YES)
        content.columnconfigure(0, weight=2, uniform="r")
        content.columnconfigure(1, weight=3, uniform="r")
        content.rowconfigure(0, weight=1)
        self.chart_card = Card(content, "Chart")
        self.chart_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.table_card = Card(content, "Records")
        self.table_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.table = None

    # ------------------------------------------------------------------
    def apply_quick_range(self):
        today = date.today()
        choice = self.range_var.get()
        ranges = {
            "All time": (None, None),
            "Today": (today, today),
            "Last 7 days": (today - timedelta(days=6), today),
            "This month": (today.replace(day=1), today),
            "Last 30 days": (today - timedelta(days=29), today),
            "Last 90 days": (today - timedelta(days=89), today),
            "This year": (today.replace(month=1, day=1), today),
        }
        if choice in ranges:
            start, end = ranges[choice]
            self.from_picker.set(start.isoformat() if start else "")
            self.to_picker.set(end.isoformat() if end else "")
            self.generate()

    def generate(self):
        date_from, date_to = self.from_picker.get() or None, self.to_picker.get() or None
        for value in (date_from, date_to):
            if value and not validate_date(value)[0]:
                dialogs.warning(self, "Dates must be valid and in YYYY-MM-DD format.")
                return
        if date_from and date_to and date_from > date_to:
            dialogs.warning(self, "'From date' must be on or before 'To date'.")
            return
        result = run_safely(self, lambda: self.service.generate(self.type_var.get(), date_from, date_to))
        if not result or result is True:
            return
        self.result = result
        self.period_label.configure(text=f"Period: {result.period}")
        self._render_summary()
        self._render_chart()
        self._render_table()

    def _render_summary(self):
        for child in self.summary_frame.winfo_children():
            child.destroy()
        for index, (label, value) in enumerate(self.result.summary):
            card = Card(self.summary_frame, padding=(14, 8))
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 5, 5))
            self.summary_frame.columnconfigure(index, weight=1, uniform="s")
            tb.Label(card.body, text=label, style="CardSmall.TLabel").pack(anchor="w")
            tb.Label(card.body, text=str(value), style="CardValue.TLabel", font=font(14, "bold")).pack(anchor="w")

    def _render_chart(self):
        if self._canvas:
            self._canvas.get_tk_widget().destroy()
            self._canvas = None
        for child in self.chart_card.body.winfo_children():
            child.destroy()
        if not self.result.chart or not self.result.chart.get("values"):
            tb.Label(self.chart_card.body, text="No chart data for this selection.",
                     style="CardMuted.TLabel").pack(pady=30)
            return
        figure, colors = charts.new_figure(4.6, 3.0, ThemeManager.is_dark())
        charts.draw_chart_spec(figure, colors, self.result.chart)
        self._canvas = FigureCanvasTkAgg(figure, master=self.chart_card.body)
        self._canvas.draw()
        self._canvas.get_tk_widget().configure(highlightthickness=0)
        self._canvas.get_tk_widget().pack(fill=BOTH, expand=YES)

    def _render_table(self):
        if self.table:
            self.table.destroy()
        display = self.result.display_rows()
        columns = []
        for index, (heading, fmt) in enumerate(zip(self.result.columns, self.result.formats)):
            anchor = "e" if fmt in ("inr", "int") else "w"
            longest = max([len(heading)] + [len(str(row[index])) for row in display[:300]])
            width = min(230, max(70, longest * 8 + 18))   # fit the longest text
            columns.append((f"c{index}", heading, width, anchor))
        self.table = DataTable(self.table_card.body, columns, height=8)
        self.table.pack(fill=BOTH, expand=YES)
        # The first column is used as the Treeview row id, so it must be unique
        rows = [tuple(row) for row in display]
        if len({r[0] for r in rows}) != len(rows):
            rows = [(f"{i + 1}. {r[0]}",) + tuple(r[1:]) for i, r in enumerate(rows)]
        self.table.load(rows)
        self.table_card.head.winfo_children()[0].configure(text=f"Records ({len(rows)})")

    # ------------------------------------------------------------------
    def _default_name(self, extension):
        return f"Latur_Care_{safe_filename(self.result.title)}_{timestamp()}.{extension}"

    def export_csv(self):
        if not self.result:
            return
        if not self.result.rows:
            dialogs.info(self, "This report has no records to export.")
            return
        os.makedirs(config.EXPORTS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(parent=self, title="Export report as CSV", defaultextension=".csv",
                                            initialdir=config.EXPORTS_DIR, initialfile=self._default_name("csv"),
                                            filetypes=[("CSV file", "*.csv")])
        if path and run_safely(self, lambda: export_csv(path, self.result.columns, self.result.rows)):
            dialogs.success(self, f"Report exported to:\n{path}")

    def export_pdf(self):
        if not self.result:
            return
        os.makedirs(config.EXPORTS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(parent=self, title="Export report as PDF", defaultextension=".pdf",
                                            initialdir=config.EXPORTS_DIR, initialfile=self._default_name("pdf"),
                                            filetypes=[("PDF file", "*.pdf")])
        if not path:
            return
        if run_safely(self, lambda: generate_report_pdf(self.result, path, Settings().get_profile())):
            if dialogs.confirm(self, f"PDF report saved to:\n{path}\n\nOpen it now?", "Report exported"):
                run_safely(self, lambda: open_path(path))
