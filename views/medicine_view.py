"""
medicine_view.py
----------------
Medicine inventory: alerts for low stock / expired / expiring batches,
search & filters, add / edit, stock in / stock out (never negative),
stock movement history, delete and CSV export.
"""

import os
import tkinter as tk
from tkinter import filedialog

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, YES

import config
from models.medicine import STOCK_FILTERS, Medicine, stock_status
from utils import dialogs
from utils.formatters import format_date, format_inr
from utils.helpers import export_csv, timestamp
from utils.ui import Card, DataTable, FormDialog, PageHeader, font, run_safely

STATUS_COLORS = {"Low Stock": "#D97706", "Out of Stock": config.SLATE_500, "Expired": config.DANGER,
                 "Expiring Soon": "#7C3AED"}
STOCK_IN_REASONS = ["Purchase from supplier", "Returned by patient", "Stock correction"]
STOCK_OUT_REASONS = ["Issued to ward", "Damaged / broken", "Expired - disposed", "Returned to supplier",
                     "Stock correction"]


def medicine_fields(include_quantity):
    fields = [
        {"key": "name", "label": "Medicine name", "required": True, "span": 2,
         "hint": "Include strength, e.g. Paracetamol 500 mg"},
        {"key": "category", "label": "Category", "type": "readonly_combo", "options": config.MEDICINE_CATEGORIES,
         "required": True},
        {"key": "manufacturer", "label": "Manufacturer", "required": True},
        {"key": "batch_number", "label": "Batch number", "required": True},
        {"key": "unit_price", "label": "Unit price (₹)", "required": True},
        {"key": "manufacturing_date", "label": "Manufacturing date", "type": "date", "required": True},
        {"key": "expiry_date", "label": "Expiry date", "type": "date", "required": True},
        {"key": "supplier_name", "label": "Supplier name", "required": True},
        {"key": "supplier_contact", "label": "Supplier contact number"},
        {"key": "reorder_level", "label": "Re-order level (low-stock alert)", "required": True},
    ]
    if include_quantity:
        fields.append({"key": "quantity", "label": "Opening quantity", "required": True})
    return fields


class MedicineView(tb.Frame):
    def __init__(self, master, app, **_options):
        super().__init__(master)
        self.app = app
        self.model = Medicine()
        self._build()
        self.refresh()

    def _build(self):
        PageHeader(self, "Medicine Inventory", "Track stock, batches, suppliers and expiry dates",
                   [("Export CSV", "secondary-outline", self.export),
                    ("Add Medicine", "primary", self.add_medicine, "plus")]).pack(fill=X, pady=(0, 12))

        alerts = tb.Frame(self)
        alerts.pack(fill=X, pady=(0, 10))
        self.alert_labels = {}
        for index, (key, title, color, bg) in enumerate([
                ("Low Stock", "Low stock", "#B45309", "#FEF3C7"),
                ("Out of Stock", "Out of stock", "#334155", "#E2E8F0"),
                ("Expiring Soon", f"Expiring in {config.EXPIRY_WARNING_DAYS} days", "#6D28D9", "#EDE9FE"),
                ("Expired", "Expired batches", "#B91C1C", "#FEE2E2")]):
            box = tk.Frame(alerts, autostyle=False, bg=bg, cursor="hand2")
            box.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 6, 0 if index == 3 else 6))
            alerts.columnconfigure(index, weight=1, uniform="alerts")
            value = tk.Label(box, autostyle=False, text="0", bg=bg, fg=color, font=font(17, "bold"))
            value.pack(anchor="w", padx=12, pady=(6, 0))
            caption = tk.Label(box, autostyle=False, text=f"{title}  → view", bg=bg, fg=color, font=font(9, "bold"))
            caption.pack(anchor="w", padx=12, pady=(0, 8))
            for widget in (box, value, caption):
                widget.bind("<Button-1>", lambda _e, k=key: self.quick_filter(k))
            self.alert_labels[key] = value

        filters = Card(self, padding=(14, 10))
        filters.pack(fill=X, pady=(0, 10))
        bar = filters.body
        self.search_var = tk.StringVar()
        self.category_var = tk.StringVar(value="All")
        self.stock_var = tk.StringVar(value="All")
        tb.Label(bar, text="Search name / ID / batch / supplier", style="CardSmall.TLabel").grid(row=0, column=0, sticky="w")
        search = tb.Entry(bar, textvariable=self.search_var, width=34)
        search.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        search.bind("<KeyRelease>", lambda _e: self.refresh())
        for col, (label, var, values) in enumerate([("Category", self.category_var, ["All"] + config.MEDICINE_CATEGORIES),
                                                    ("Stock status", self.stock_var, STOCK_FILTERS)], start=1):
            tb.Label(bar, text=label, style="CardSmall.TLabel").grid(row=0, column=col, sticky="w")
            combo = tb.Combobox(bar, textvariable=var, values=values, state="readonly", width=15)
            combo.grid(row=1, column=col, padx=(0, 10))
            combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        tb.Button(bar, text="Clear filters", bootstyle="link", command=self.clear_filters).grid(row=1, column=3)
        bar.columnconfigure(0, weight=1)

        table_card = Card(self, padding=(14, 10))
        table_card.pack(fill=BOTH, expand=YES)
        toolbar = tb.Frame(table_card.body, style="Card.TFrame")
        toolbar.pack(fill=X, pady=(0, 8))
        self.count_label = tb.Label(toolbar, text="", style="CardBold.TLabel")
        self.count_label.pack(side=LEFT)
        for text, style, command in [("Delete", "danger-outline", self.delete),
                                     ("Stock History", "secondary-outline", self.history),
                                     ("Stock Out", "warning-outline", lambda: self.adjust(False)),
                                     ("Stock In", "success-outline", lambda: self.adjust(True)),
                                     ("Edit", "info-outline", self.edit)]:
            tb.Button(toolbar, text=text, bootstyle=style, command=command).pack(side=RIGHT, padx=(6, 0))

        self.table = DataTable(table_card.body, [
            ("id", "Medicine ID", 95, "w"), ("name", "Medicine", 200, "w"), ("cat", "Category", 80, "w"),
            ("maker", "Manufacturer", 140, "w"), ("batch", "Batch", 85, "w"), ("qty", "Qty", 60, "e"),
            ("reorder", "Re-order", 78, "e"), ("price", "Unit Price", 80, "e"), ("expiry", "Expiry", 95, "w"),
            ("status", "Status", 100, "w")], on_double_click=self.edit, tag_colors=STATUS_COLORS)
        self.table.pack(fill=BOTH, expand=YES)

    # ------------------------------------------------------------------
    def quick_filter(self, status):
        self.search_var.set("")
        self.category_var.set("All")
        self.stock_var.set(status)
        self.refresh()

    def clear_filters(self):
        self.quick_filter("All")

    def current_rows(self):
        return self.model.search(self.search_var.get(), self.category_var.get(), self.stock_var.get())

    def refresh(self):
        # Each alert tile uses exactly the same query as its filter, so the
        # number on the tile always equals the rows shown when it is clicked.
        for key, label in self.alert_labels.items():
            label.configure(text=str(len(self.model.search(stock_filter=key))))

        rows = self.current_rows()
        statuses = [stock_status(r) for r in rows]
        self.table.load([(r["medicine_id"], r["name"], r["category"], r["manufacturer"], r["batch_number"],
                          r["quantity"], r["reorder_level"], format_inr(r["unit_price"]),
                          format_date(r["expiry_date"]), status) for r, status in zip(rows, statuses)], statuses)
        value = sum(r["quantity"] * r["unit_price"] for r, s in zip(rows, statuses) if s != "Expired")
        self.count_label.configure(text=f"{len(rows)} batch(es)  •  usable stock value {format_inr(value)}")

    def _selected(self):
        medicine_id = self.table.selected_id()
        if not medicine_id:
            dialogs.info(self, "Please select a medicine in the table first.", "No medicine selected")
        return medicine_id

    # ------------------------------------------------------------------
    def add_medicine(self):
        from datetime import date, timedelta

        def submit(values):
            medicine_id = self.model.add(values)
            self.after(50, lambda: dialogs.success(self, f"Medicine added.\n\nMedicine ID: {medicine_id}"))
            self.refresh()
        FormDialog(self, "Add Medicine Batch", medicine_fields(True), {
            "category": "Tablet", "reorder_level": str(config.LOW_STOCK_DEFAULT), "quantity": "0",
            "manufacturing_date": (date.today() - timedelta(days=30)).isoformat(),
            "expiry_date": (date.today() + timedelta(days=730)).isoformat()},
            on_submit=submit, submit_text="Save Medicine",
            subtitle="Medicine ID is generated automatically (LC-MED-xxxx)")

    def edit(self):
        medicine_id = self._selected()
        if not medicine_id:
            return
        medicine = dict(self.model.get_by_id(medicine_id))
        for key in ("unit_price", "reorder_level"):
            medicine[key] = f"{medicine[key]:g}"

        def submit(values):
            self.model.update(medicine_id, values)
            self.refresh()
        FormDialog(self, f"Edit Medicine - {medicine_id}", medicine_fields(False), medicine, on_submit=submit,
                   submit_text="Update Medicine",
                   subtitle=f"Current stock: {medicine['quantity']} unit(s). Use Stock In / Stock Out to change quantity.")

    def adjust(self, stock_in):
        medicine_id = self._selected()
        if not medicine_id:
            return
        medicine = self.model.get_by_id(medicine_id)
        reasons = STOCK_IN_REASONS if stock_in else STOCK_OUT_REASONS

        def submit(values):
            text = values["quantity"].strip()
            if not text.isdigit() or int(text) <= 0:
                from models.base import ValidationError
                raise ValidationError("Quantity must be a whole number greater than zero.")
            change = int(text) if stock_in else -int(text)
            new_qty = self.model.adjust_stock(medicine_id, change, values["reason"], values["reference"] or None)
            self.after(50, lambda: dialogs.success(self, f"Stock updated. {medicine['name']} now has {new_qty} unit(s)."))
            self.refresh()
        FormDialog(self, ("Stock In" if stock_in else "Stock Out") + f" - {medicine['name']}", [
            {"key": "info", "label": "", "type": "info", "span": 2},
            {"key": "quantity", "label": "Quantity", "required": True},
            {"key": "reason", "label": "Reason", "type": "readonly_combo", "options": reasons, "required": True},
            {"key": "reference", "label": "Reference (bill / note no.)", "span": 2}],
            {"info": f"Batch {medicine['batch_number']}  •  Current stock {medicine['quantity']}  •  "
                     f"Expiry {format_date(medicine['expiry_date'])}", "reason": reasons[0], "quantity": ""},
            on_submit=submit, submit_text="Update Stock", width=520)

    def history(self):
        medicine_id = self._selected()
        if not medicine_id:
            return
        medicine = self.model.get_by_id(medicine_id)
        window = tb.Toplevel(master=self.winfo_toplevel(), title=f"Stock History - {config.APP_NAME}")
        window.geometry("640x420")
        frame = Card(window, f"Stock movements - {medicine['name']} (Batch {medicine['batch_number']})")
        frame.pack(fill=BOTH, expand=YES)
        table = DataTable(frame.body, [("id", "#", 50, "center"), ("when", "Date & time", 150, "w"),
                                       ("change", "Change", 70, "e"), ("reason", "Reason", 170, "w"),
                                       ("ref", "Reference", 130, "w")], height=10,
                          tag_colors={"out": config.DANGER, "in": config.SUCCESS})
        table.pack(fill=BOTH, expand=YES)
        rows = self.model.stock_history(medicine_id)
        table.load([(r["transaction_id"], r["created_at"], f"{r['change_qty']:+d}", r["reason"], r["reference"] or "-")
                    for r in rows], ["in" if r["change_qty"] > 0 else "out" for r in rows])
        tb.Button(frame.body, text="Close", bootstyle="secondary", command=window.destroy).pack(anchor="e", pady=(8, 0))
        window.transient(self.winfo_toplevel())
        window.grab_set()

    def delete(self):
        medicine_id = self._selected()
        if not medicine_id:
            return
        medicine = self.model.get_by_id(medicine_id)
        if dialogs.confirm(self, f"Delete {medicine['name']} (batch {medicine['batch_number']})?\n\n"
                                 "Its stock history will be removed. Existing invoices keep the medicine name."):
            if run_safely(self, lambda: self.model.delete(medicine_id), "Medicine deleted."):
                self.refresh()

    def export(self):
        rows = self.current_rows()
        if not rows:
            dialogs.info(self, "There are no medicines to export.")
            return
        os.makedirs(config.EXPORTS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            parent=self, title="Export inventory", defaultextension=".csv", initialdir=config.EXPORTS_DIR,
            initialfile=f"Latur_Care_Inventory_{timestamp()}.csv", filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        headers = ["Medicine ID", "Name", "Category", "Manufacturer", "Batch", "Quantity", "Re-order Level",
                   "Unit Price", "Manufacturing Date", "Expiry Date", "Supplier", "Supplier Contact", "Status"]
        data = [[r["medicine_id"], r["name"], r["category"], r["manufacturer"], r["batch_number"], r["quantity"],
                 r["reorder_level"], r["unit_price"], r["manufacturing_date"], r["expiry_date"], r["supplier_name"],
                 r["supplier_contact"], stock_status(r)] for r in rows]
        if run_safely(self, lambda: export_csv(path, headers, data)):
            dialogs.success(self, f"{len(data)} medicine record(s) exported to:\n{path}")
