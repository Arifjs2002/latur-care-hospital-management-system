"""
billing_view.py
---------------
Billing & invoices: invoice list with date-wise filters and totals, a
"New Invoice" screen with live total calculation and medicine lines, PDF
invoice generation, payment collection and CSV export.
"""

import os
import tkinter as tk
from datetime import date
from tkinter import filedialog

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, END, LEFT, RIGHT, X, YES

import config
from models.appointment import Appointment
from models.base import DatabaseError, ValidationError
from models.bill import Bill, calculate_totals
from models.doctor import Doctor
from models.medicine import Medicine
from models.patient import Patient
from models.settings import Settings
from utils import dialogs
from utils.formatters import format_date, format_inr
from utils.helpers import export_csv, open_path, timestamp
from utils.pdf_generator import generate_invoice_pdf
from utils.theme_manager import ThemeManager
from utils.ui import Card, DataTable, DatePicker, FormDialog, PageHeader, font, run_safely
from utils.validators import validate_date


def _id_of(choice):
    return choice.split("|")[0].strip() if choice else ""


def _number(text):
    try:
        return max(0.0, float(str(text).strip() or 0))
    except ValueError:
        return 0.0


def create_invoice_pdf(invoice_no):
    bill_model = Bill()
    bill = bill_model.get_by_id(invoice_no)
    path = generate_invoice_pdf(bill, bill_model.get_items(invoice_no), Settings().get_profile())
    bill_model.set_pdf_path(invoice_no, os.path.relpath(path, config.APP_DIR))
    return path


class BillingView(tb.Frame):
    def __init__(self, master, app, **_options):
        super().__init__(master)
        self.app = app
        self.model = Bill()
        self._build()
        self.refresh()

    def _build(self):
        PageHeader(self, "Billing & Invoices", "Create invoices, collect payments and print PDF bills",
                   [("Export CSV", "secondary-outline", self.export),
                    ("New Invoice", "primary", self.new_invoice, "plus")]).pack(fill=X, pady=(0, 12))

        summary = tb.Frame(self)
        summary.pack(fill=X, pady=(0, 10))
        self.summary_labels = {}
        for index, (key, title, color) in enumerate([("billed", "Total billed", config.BLUE),
                                                     ("collected", "Collected (Paid)", config.TEAL),
                                                     ("outstanding", "Outstanding (Unpaid)", config.DANGER),
                                                     ("count", "Invoices", config.NAVY)]):
            card = Card(summary, padding=(14, 8))
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 6, 0 if index == 3 else 6))
            summary.columnconfigure(index, weight=1, uniform="sum")
            tb.Label(card.body, text=title, style="CardSmall.TLabel").pack(anchor="w")
            label = tb.Label(card.body, text="", style="CardValue.TLabel", font=font(15, "bold"), foreground=color)
            label.pack(anchor="w")
            self.summary_labels[key] = label

        filters = Card(self, padding=(14, 10))
        filters.pack(fill=X, pady=(0, 10))
        bar = filters.body
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="All")
        tb.Label(bar, text="Search invoice / patient / doctor", style="CardSmall.TLabel").grid(row=0, column=0, sticky="w")
        search = tb.Entry(bar, textvariable=self.search_var, width=30)
        search.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        search.bind("<KeyRelease>", lambda _e: self.refresh())
        tb.Label(bar, text="Payment status", style="CardSmall.TLabel").grid(row=0, column=1, sticky="w")
        status = tb.Combobox(bar, textvariable=self.status_var, values=["All"] + config.PAYMENT_STATUSES,
                             state="readonly", width=10)
        status.grid(row=1, column=1, padx=(0, 10))
        status.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        tb.Label(bar, text="From date", style="CardSmall.TLabel").grid(row=0, column=2, sticky="w")
        self.from_picker = DatePicker(bar, allow_empty=True, width=11, on_change=self.refresh,
                                      style_name="Card.TFrame")
        self.from_picker.grid(row=1, column=2, padx=(0, 10))
        tb.Label(bar, text="To date", style="CardSmall.TLabel").grid(row=0, column=3, sticky="w")
        self.to_picker = DatePicker(bar, allow_empty=True, width=11, on_change=self.refresh,
                                    style_name="Card.TFrame")
        self.to_picker.grid(row=1, column=3, padx=(0, 10))
        quick = tb.Frame(bar, style="Card.TFrame")
        quick.grid(row=1, column=4, sticky="w")
        tb.Button(quick, text="This month", bootstyle="secondary-outline", command=self.this_month).pack(side=LEFT)
        tb.Button(quick, text="Clear", bootstyle="link", command=self.clear_filters).pack(side=LEFT, padx=4)
        bar.columnconfigure(0, weight=1)

        table_card = Card(self, padding=(14, 10))
        table_card.pack(fill=BOTH, expand=YES)
        toolbar = tb.Frame(table_card.body, style="Card.TFrame")
        toolbar.pack(fill=X, pady=(0, 8))
        self.count_label = tb.Label(toolbar, text="", style="CardBold.TLabel")
        self.count_label.pack(side=LEFT)
        for text, style, command in [("Delete", "danger-outline", self.delete),
                                     ("Mark as Paid", "success-outline", self.mark_paid),
                                     ("View / Print PDF", "primary-outline", self.open_pdf)]:
            tb.Button(toolbar, text=text, bootstyle=style, command=command).pack(side=RIGHT, padx=(6, 0))

        self.table = DataTable(table_card.body, [
            ("id", "Invoice No", 110, "w"), ("date", "Date", 95, "w"), ("patient", "Patient", 150, "w"),
            ("doctor", "Doctor", 150, "w"), ("consult", "Consultation", 95, "e"), ("med", "Medicines", 90, "e"),
            ("disc", "Discount", 80, "e"), ("total", "Total", 100, "e"), ("status", "Status", 70, "w"),
            ("method", "Method", 110, "w")], on_double_click=self.open_pdf,
            tag_colors={"Unpaid": config.DANGER})
        self.table.pack(fill=BOTH, expand=YES)

    # ------------------------------------------------------------------
    def this_month(self):
        today = date.today()
        self.from_picker.set(today.replace(day=1).isoformat())
        self.to_picker.set(today.isoformat())
        self.refresh()

    def clear_filters(self):
        self.search_var.set("")
        self.status_var.set("All")
        self.from_picker.set("")
        self.to_picker.set("")
        self.refresh()

    def current_rows(self):
        date_from, date_to = self.from_picker.get() or None, self.to_picker.get() or None
        for value in (date_from, date_to):
            if value and not validate_date(value)[0]:
                dialogs.warning(self, "Dates must be in YYYY-MM-DD format.")
                return None
        return self.model.search(self.search_var.get(), self.status_var.get(), date_from, date_to)

    def refresh(self):
        rows = self.current_rows()
        if rows is None:
            return
        self.table.load([(r["invoice_no"], format_date(r["invoice_date"]), r["patient_name"],
                          r["doctor_name"] or "-", format_inr(r["consultation_charges"]),
                          format_inr(r["medicine_charges"]), format_inr(r["discount"]),
                          format_inr(r["total_amount"]), r["payment_status"], r["payment_method"] or "-")
                         for r in rows], [r["payment_status"] for r in rows])
        billed = sum(r["total_amount"] for r in rows)
        collected = sum(r["total_amount"] for r in rows if r["payment_status"] == "Paid")
        self.summary_labels["billed"].configure(text=format_inr(billed))
        self.summary_labels["collected"].configure(text=format_inr(collected))
        self.summary_labels["outstanding"].configure(text=format_inr(billed - collected))
        self.summary_labels["count"].configure(text=f"{len(rows):,}")
        self.count_label.configure(text=f"{len(rows)} invoice(s) in the current filter")

    def _selected(self):
        invoice_no = self.table.selected_id()
        if not invoice_no:
            dialogs.info(self, "Please select an invoice in the table first.", "No invoice selected")
        return invoice_no

    # ------------------------------------------------------------------
    def new_invoice(self):
        InvoiceDialog(self, on_saved=self._invoice_saved)

    def _invoice_saved(self, invoice_no, open_pdf):
        self.refresh()
        if open_pdf:
            path = run_safely(self, lambda: create_invoice_pdf(invoice_no))
            if path:
                dialogs.success(self, f"Invoice {invoice_no} saved and PDF generated:\n{path}")
                run_safely(self, lambda: open_path(path))
        else:
            dialogs.success(self, f"Invoice {invoice_no} saved successfully.")

    def open_pdf(self):
        invoice_no = self._selected()
        if not invoice_no:
            return
        path = run_safely(self, lambda: create_invoice_pdf(invoice_no))
        if path:
            self.refresh()
            if run_safely(self, lambda: open_path(path)) is None:
                dialogs.info(self, f"PDF saved to:\n{path}")

    def mark_paid(self):
        invoice_no = self._selected()
        if not invoice_no:
            return
        bill = self.model.get_by_id(invoice_no)
        if bill["payment_status"] == "Paid":
            dialogs.info(self, "This invoice is already paid.")
            return

        def submit(values):
            self.model.mark_paid(invoice_no, values["payment_method"])
            self.refresh()
        FormDialog(self, f"Record Payment - {invoice_no}", [
            {"key": "amount", "label": "Amount due", "type": "info", "span": 2},
            {"key": "payment_method", "label": "Payment method", "type": "readonly_combo",
             "options": config.PAYMENT_METHODS, "required": True, "span": 2}],
            {"amount": f"Amount due from {bill['patient_name']}: {format_inr(bill['total_amount'])}",
             "payment_method": "Cash"}, on_submit=submit, submit_text="Mark as Paid", width=460)

    def delete(self):
        invoice_no = self._selected()
        if not invoice_no:
            return
        if dialogs.confirm(self, f"Delete invoice {invoice_no}?\n\nMedicines on this invoice will be "
                                 "returned to stock. This cannot be undone."):
            if run_safely(self, lambda: self.model.delete(invoice_no), "Invoice deleted and stock restored."):
                self.refresh()

    def export(self):
        rows = self.current_rows()
        if not rows:
            dialogs.info(self, "There are no invoices to export.")
            return
        os.makedirs(config.EXPORTS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            parent=self, title="Export invoices", defaultextension=".csv", initialdir=config.EXPORTS_DIR,
            initialfile=f"Latur_Care_Billing_{timestamp()}.csv", filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        headers = ["Invoice No", "Date", "Patient ID", "Patient", "Doctor", "Appointment", "Consultation",
                   "Medicines", "Services", "Service Description", "Discount", "Subtotal", "Total",
                   "Payment Status", "Payment Method"]
        data = [[r["invoice_no"], r["invoice_date"], r["patient_id"], r["patient_name"], r["doctor_name"],
                 r["appointment_id"], r["consultation_charges"], r["medicine_charges"], r["service_charges"],
                 r["service_description"], r["discount"], r["subtotal"], r["total_amount"],
                 r["payment_status"], r["payment_method"]] for r in rows]
        if run_safely(self, lambda: export_csv(path, headers, data)):
            dialogs.success(self, f"{len(data)} invoice(s) exported to:\n{path}")


class InvoiceDialog(tb.Toplevel):
    """New invoice form with medicine lines and a live summary panel."""

    def __init__(self, master, on_saved):
        super().__init__(master=master.winfo_toplevel(), title=f"New Invoice - {config.APP_NAME}")
        self.withdraw()
        self.on_saved = on_saved
        self.bill_model, self.medicine_model = Bill(), Medicine()
        self.appointment_model = Appointment()
        self.items = []   # [{'medicine_id', 'name', 'quantity', 'unit_price'}]

        self.patients = Patient().list_for_selection()
        self.doctors = Doctor().list_for_selection(active_only=False)
        self.medicines = {m["medicine_id"]: m for m in self.medicine_model.list_for_billing()}
        self.medicine_labels = [f"{m['medicine_id']} | {m['name']} | Batch {m['batch_number']} | "
                                f"Stock {m['quantity']} | {format_inr(m['unit_price'])}"
                                for m in self.medicines.values()]

        outer = tb.Frame(self, style="Card.TFrame", padding=20)
        outer.pack(fill=BOTH, expand=YES)
        tb.Label(outer, text="Create Invoice", style="CardTitle.TLabel", font=font(14, "bold")).pack(anchor="w")
        tb.Label(outer, text="Invoice number is generated automatically (LC-INV-xxxxx). Medicine stock is "
                             "deducted when the invoice is saved.", style="CardMuted.TLabel").pack(anchor="w")
        tb.Separator(outer).pack(fill=X, pady=10)

        body = tb.Frame(outer, style="Card.TFrame")
        body.pack(fill=BOTH, expand=YES)
        # The summary panel is packed FIRST so it keeps its fixed width.
        right = tk.Frame(body, autostyle=False, bg=ThemeManager.palette()["colors"]["light"], width=250)
        right.pack(side=RIGHT, fill="y", padx=(16, 0))
        right.pack_propagate(False)
        left = tb.Frame(body, style="Card.TFrame")
        left.pack(side=LEFT, fill=BOTH, expand=YES)

        # --- patient / appointment / doctor ---
        self.vars = {k: tk.StringVar() for k in (
            "patient", "appointment", "doctor", "consultation", "service_description", "service_charges",
            "discount", "payment_status", "payment_method", "notes", "medicine", "quantity")}
        self.vars["payment_status"].set("Paid")
        self.vars["payment_method"].set("Cash")
        self.vars["quantity"].set("1")
        for key in ("consultation", "service_charges", "discount"):
            self.vars[key].set("0")

        grid = tb.Frame(left, style="Card.TFrame")
        grid.pack(fill=X)
        for column in range(4):
            grid.columnconfigure(column, weight=1)

        def field(row, col, label, widget, span=1):
            tb.Label(grid, text=label, style="FieldLabel.TLabel").grid(row=row * 2, column=col, columnspan=span,
                                                                         sticky="w", padx=(0, 8))
            widget.grid(row=row * 2 + 1, column=col, columnspan=span, sticky="ew", padx=(0, 8), pady=(2, 8))
            return widget

        self.patient_combo = field(0, 0, "Patient *", tb.Combobox(
            grid, textvariable=self.vars["patient"], values=[l for _, l in self.patients], state="readonly"), 2)
        self.patient_combo.bind("<<ComboboxSelected>>", lambda _e: self._patient_changed())
        self.appointment_combo = field(0, 2, "Completed appointment (optional)", tb.Combobox(
            grid, textvariable=self.vars["appointment"], values=["None (walk-in)"], state="readonly"), 2)
        self.appointment_combo.bind("<<ComboboxSelected>>", lambda _e: self._appointment_changed())
        self.vars["appointment"].set("None (walk-in)")
        self.doctor_combo = field(1, 0, "Consulting doctor *", tb.Combobox(
            grid, textvariable=self.vars["doctor"], values=[l for _, l in self.doctors], state="readonly"), 2)
        self.doctor_combo.bind("<<ComboboxSelected>>", lambda _e: self._doctor_changed())
        self.date_picker = field(1, 2, "Invoice date *", DatePicker(grid, value=date.today().isoformat(),
                                                                    style_name="Card.TFrame"))
        field(1, 3, "Consultation (₹)", tb.Entry(grid, textvariable=self.vars["consultation"]))

        # --- medicines ---
        med_card = tb.Frame(left, style="Card.TFrame")
        med_card.pack(fill=BOTH, expand=YES, pady=(2, 8))
        tb.Label(med_card, text="Medicines dispensed (only in-stock, non-expired batches are listed)",
                 style="FieldLabel.TLabel").pack(anchor="w", pady=(0, 3))
        add_row = tb.Frame(med_card, style="Card.TFrame")
        add_row.pack(fill=X)
        tb.Combobox(add_row, textvariable=self.vars["medicine"], values=self.medicine_labels,
                    state="readonly").pack(side=LEFT, fill=X, expand=YES)
        tb.Spinbox(add_row, textvariable=self.vars["quantity"], from_=1, to=1000, width=6).pack(side=LEFT, padx=6)
        tb.Button(add_row, text="Add", bootstyle="primary", command=self._add_item).pack(side=LEFT)
        tb.Button(add_row, text="Remove selected", bootstyle="danger-link", command=self._remove_item).pack(side=LEFT)
        self.items_table = DataTable(med_card, [("id", "ID", 90, "w"), ("name", "Medicine", 200, "w"),
                                                ("qty", "Qty", 45, "center"), ("rate", "Rate", 75, "e"),
                                                ("amount", "Amount", 85, "e")], height=4)
        self.items_table.pack(fill=BOTH, expand=YES, pady=(8, 0))

        # --- services / discount / payment ---
        grid2 = tb.Frame(left, style="Card.TFrame")
        grid2.pack(fill=X)
        for column in range(4):
            grid2.columnconfigure(column, weight=1)

        def field2(row, col, label, widget, span=1):
            tb.Label(grid2, text=label, style="FieldLabel.TLabel").grid(row=row * 2, column=col, columnspan=span,
                                                                          sticky="w", padx=(0, 8))
            widget.grid(row=row * 2 + 1, column=col, columnspan=span, sticky="ew", padx=(0, 8), pady=(2, 8))
            return widget

        field2(0, 0, "Additional services (description)", tb.Entry(grid2, textvariable=self.vars["service_description"]), 2)
        field2(0, 2, "Service charges (₹)", tb.Entry(grid2, textvariable=self.vars["service_charges"]))
        field2(0, 3, "Discount (₹)", tb.Entry(grid2, textvariable=self.vars["discount"]))
        status = field2(1, 0, "Payment status *", tb.Combobox(grid2, textvariable=self.vars["payment_status"],
                                                             values=config.PAYMENT_STATUSES, state="readonly"))
        status.bind("<<ComboboxSelected>>", lambda _e: self._status_changed())
        self.method_combo = field2(1, 1, "Payment method", tb.Combobox(
            grid2, textvariable=self.vars["payment_method"], values=config.PAYMENT_METHODS, state="readonly"))
        field2(1, 2, "Notes", tb.Entry(grid2, textvariable=self.vars["notes"]), 2)

        # --- live summary panel ---
        bg = right.cget("bg")
        fg = ThemeManager.palette()["colors"]["fg"]
        tk.Label(right, autostyle=False, text="INVOICE SUMMARY", bg=bg, fg=config.SLATE_500, font=font(8, "bold")).pack(
            anchor="w", padx=16, pady=(16, 10))
        self.summary = {}
        for key, label in [("consultation", "Consultation"), ("medicines", "Medicines"),
                           ("services", "Services"), ("subtotal", "Subtotal"), ("discount", "Discount")]:
            row = tk.Frame(right, autostyle=False, bg=bg)
            row.pack(fill=X, padx=16, pady=3)
            tk.Label(row, autostyle=False, text=label, bg=bg, fg=config.SLATE_500, font=font(9)).pack(side=LEFT)
            value = tk.Label(row, autostyle=False, text="", bg=bg, fg=fg, font=font(10, "bold"))
            value.pack(side=RIGHT)
            self.summary[key] = value
        total_box = tk.Frame(right, autostyle=False, bg=config.TEAL)
        total_box.pack(fill=X, padx=12, pady=(14, 6))
        tk.Label(total_box, autostyle=False, text="TOTAL PAYABLE", bg=config.TEAL, fg="white", font=font(8, "bold")).pack(
            anchor="w", padx=10, pady=(8, 0))
        self.total_label = tk.Label(total_box, autostyle=False, text="", bg=config.TEAL, fg="white", font=font(18, "bold"))
        self.total_label.pack(anchor="w", padx=10, pady=(0, 8))
        self.error_label = tk.Label(right, autostyle=False, text="", bg=bg, fg=config.DANGER, font=font(9, "bold"),
                                    wraplength=220, justify="left")
        self.error_label.pack(fill=X, padx=16, pady=6)
        tb.Button(right, text="Save & Generate PDF", bootstyle="primary",
                  command=lambda: self._save(True)).pack(side="bottom", fill=X, padx=12, pady=(4, 14))
        tb.Button(right, text="Save Invoice", bootstyle="info", command=lambda: self._save(False)).pack(
            side="bottom", fill=X, padx=12, pady=4)
        tb.Button(right, text="Cancel", bootstyle="secondary-outline", command=self.destroy).pack(
            side="bottom", fill=X, padx=12, pady=4)

        for key in ("consultation", "service_charges", "discount"):
            self.vars[key].trace_add("write", lambda *_: self._update_summary())
        self._update_summary()
        self.bind("<Escape>", lambda _e: self.destroy())

        width, height = 980, 650
        parent = master.winfo_toplevel()
        screen_h = parent.winfo_screenheight()
        height = min(height, screen_h - 80)
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = max(0, parent.winfo_rooty() + (parent.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{max(0, x)}+{y}")
        self.deiconify()
        self.transient(parent)
        self.grab_set()

    # ------------------------------------------------------------------
    def _patient_changed(self):
        patient_id = _id_of(self.vars["patient"].get())
        options = ["None (walk-in)"]
        for a in self.appointment_model.list_completed_without_invoice(patient_id):
            options.append(f"{a['appointment_id']} | {format_date(a['appointment_date'])} | {a['doctor_name']}")
        self.appointment_combo.configure(values=options)
        self.vars["appointment"].set(options[1] if len(options) > 1 else options[0])
        self._appointment_changed()

    def _appointment_changed(self):
        appointment_id = _id_of(self.vars["appointment"].get())
        if appointment_id.startswith("LC-APT"):
            appointment = self.appointment_model.get_by_id(appointment_id)
            label = dict(self.doctors).get(appointment["doctor_id"])
            if label:
                self.vars["doctor"].set(label)
                self._doctor_changed()

    def _doctor_changed(self):
        doctor = Doctor().get_by_id(_id_of(self.vars["doctor"].get()))
        if doctor:
            self.vars["consultation"].set(f"{doctor['consultation_fee']:g}")

    def _status_changed(self):
        paid = self.vars["payment_status"].get() == "Paid"
        self.method_combo.configure(state="readonly" if paid else "disabled")
        self.vars["payment_method"].set("Cash" if paid else "")

    def _add_item(self):
        medicine_id = _id_of(self.vars["medicine"].get())
        if not medicine_id:
            self.error_label.configure(text="Select a medicine to add.")
            return
        try:
            quantity = int(self.vars["quantity"].get())
            if quantity <= 0:
                raise ValueError
        except ValueError:
            self.error_label.configure(text="Quantity must be a whole number greater than zero.")
            return
        medicine = self.medicines[medicine_id]
        already = sum(i["quantity"] for i in self.items if i["medicine_id"] == medicine_id)
        if already + quantity > medicine["quantity"]:
            self.error_label.configure(
                text=f"Only {medicine['quantity']} unit(s) of {medicine['name']} are in stock.")
            return
        for item in self.items:
            if item["medicine_id"] == medicine_id:
                item["quantity"] += quantity
                break
        else:
            self.items.append({"medicine_id": medicine_id, "name": medicine["name"], "quantity": quantity,
                               "unit_price": medicine["unit_price"]})
        self.error_label.configure(text="")
        self.vars["quantity"].set("1")
        self._update_summary()

    def _remove_item(self):
        medicine_id = self.items_table.selected_id()
        self.items = [i for i in self.items if i["medicine_id"] != medicine_id]
        self._update_summary()

    def _update_summary(self):
        self.items_table.load([(i["medicine_id"], i["name"], i["quantity"], format_inr(i["unit_price"]),
                                format_inr(i["quantity"] * i["unit_price"])) for i in self.items])
        medicines = sum(i["quantity"] * i["unit_price"] for i in self.items)
        consultation = _number(self.vars["consultation"].get())
        services = _number(self.vars["service_charges"].get())
        discount = _number(self.vars["discount"].get())
        totals = calculate_totals(consultation, medicines, services, discount)
        self.summary["consultation"].configure(text=format_inr(consultation))
        self.summary["medicines"].configure(text=format_inr(medicines))
        self.summary["services"].configure(text=format_inr(services))
        self.summary["subtotal"].configure(text=format_inr(totals["subtotal"]))
        self.summary["discount"].configure(text="- " + format_inr(discount))
        self.total_label.configure(text=format_inr(max(totals["total"], 0)))

    def _save(self, open_pdf):
        appointment_id = _id_of(self.vars["appointment"].get())
        data = {
            "patient_id": _id_of(self.vars["patient"].get()),
            "doctor_id": _id_of(self.vars["doctor"].get()),
            "appointment_id": appointment_id if appointment_id.startswith("LC-APT") else None,
            "invoice_date": self.date_picker.get(),
            "consultation_charges": self.vars["consultation"].get() or "0",
            "service_charges": self.vars["service_charges"].get() or "0",
            "service_description": self.vars["service_description"].get(),
            "discount": self.vars["discount"].get() or "0",
            "payment_status": self.vars["payment_status"].get(),
            "payment_method": self.vars["payment_method"].get() or None,
            "notes": self.vars["notes"].get(),
        }
        try:
            invoice_no, _total = self.bill_model.create(
                data, [{"medicine_id": i["medicine_id"], "quantity": i["quantity"]} for i in self.items])
        except (ValidationError, DatabaseError, ValueError) as error:
            self.error_label.configure(text=str(error))
            return
        self.destroy()
        self.on_saved(invoice_no, open_pdf)
