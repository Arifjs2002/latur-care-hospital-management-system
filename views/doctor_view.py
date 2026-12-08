"""
doctor_view.py
--------------
Doctor management: search & filters, add / edit, activate / deactivate,
safe delete and CSV export.
"""

import os
import tkinter as tk
from tkinter import filedialog

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, YES

import config
from models.doctor import Doctor, days_to_label
from utils import dialogs
from utils.formatters import format_inr, format_time
from utils.helpers import export_csv, timestamp
from utils.ui import Card, DataTable, FormDialog, PageHeader, run_safely

SPECIALIZATIONS = ["General Medicine", "Cardiology", "Pediatrics", "Orthopedics", "Gynecology",
                   "Dermatology", "ENT", "Ophthalmology", "Neurology", "General Surgery", "Psychiatry",
                   "Dentistry", "Physiotherapy"]


def doctor_fields(specializations):
    return [
        {"key": "full_name", "label": "Doctor name", "required": True, "hint": "\"Dr.\" is added automatically"},
        {"key": "specialization", "label": "Specialization", "type": "combo", "options": specializations,
         "required": True},
        {"key": "qualification", "label": "Qualification", "required": True, "hint": "e.g. MBBS, MD (Medicine)"},
        {"key": "experience_years", "label": "Experience (years)", "required": True},
        {"key": "mobile", "label": "Contact number", "required": True},
        {"key": "email", "label": "Email address", "required": True},
        {"key": "availability", "label": "Available days", "type": "readonly_combo",
         "options": list(config.AVAILABILITY_PRESETS), "required": True},
        {"key": "consultation_fee", "label": "Consultation fee (₹)", "required": True},
        {"key": "available_from", "label": "Available from", "type": "readonly_combo",
         "options": config.TIME_OPTIONS, "required": True},
        {"key": "available_to", "label": "Available to", "type": "readonly_combo",
         "options": config.TIME_OPTIONS, "required": True},
        {"key": "status", "label": "Status", "type": "readonly_combo", "options": config.DOCTOR_STATUSES,
         "required": True},
    ]


def _to_model(values):
    values = dict(values)
    values["available_days"] = config.AVAILABILITY_PRESETS.get(values.pop("availability", ""), "")
    return values


class DoctorView(tb.Frame):
    def __init__(self, master, app, **_options):
        super().__init__(master)
        self.app = app
        self.model = Doctor()
        self._build()
        self.refresh()

    def _build(self):
        PageHeader(self, "Doctor Management", "Maintain doctor profiles, availability and consultation fees",
                   [("Export CSV", "secondary-outline", self.export),
                    ("Add Doctor", "primary", self.add_doctor, "plus")]).pack(fill=X, pady=(0, 12))

        filters = Card(self, padding=(14, 10))
        filters.pack(fill=X, pady=(0, 10))
        bar = filters.body
        self.search_var = tk.StringVar()
        self.spec_var = tk.StringVar(value="All")
        self.status_var = tk.StringVar(value="All")
        tb.Label(bar, text="Search", style="CardSmall.TLabel").grid(row=0, column=0, sticky="w")
        search = tb.Entry(bar, textvariable=self.search_var, width=34)
        search.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        search.bind("<KeyRelease>", lambda _e: self.refresh())
        specs = sorted(set(SPECIALIZATIONS + self.model.get_specializations()))
        for col, (label, var, values, width) in enumerate([
                ("Specialization", self.spec_var, ["All"] + specs, 20),
                ("Status", self.status_var, ["All"] + config.DOCTOR_STATUSES, 12)], start=1):
            tb.Label(bar, text=label, style="CardSmall.TLabel").grid(row=0, column=col, sticky="w")
            combo = tb.Combobox(bar, textvariable=var, values=values, state="readonly", width=width)
            combo.grid(row=1, column=col, sticky="w", padx=(0, 10))
            combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        tb.Button(bar, text="Clear filters", bootstyle="link", command=self.clear_filters).grid(
            row=1, column=3, sticky="w")
        bar.columnconfigure(0, weight=1)

        table_card = Card(self, padding=(14, 10))
        table_card.pack(fill=BOTH, expand=YES)
        toolbar = tb.Frame(table_card.body, style="Card.TFrame")
        toolbar.pack(fill=X, pady=(0, 8))
        self.count_label = tb.Label(toolbar, text="", style="CardBold.TLabel")
        self.count_label.pack(side=LEFT)
        for text, style, command in [("Delete", "danger-outline", self.delete_doctor),
                                     ("Activate / Deactivate", "warning-outline", self.toggle_status),
                                     ("Edit", "info-outline", self.edit_doctor)]:
            tb.Button(toolbar, text=text, bootstyle=style, command=command).pack(side=RIGHT, padx=(6, 0))

        self.table = DataTable(table_card.body, [
            ("id", "Doctor ID", 95, "w"), ("name", "Doctor Name", 160, "w"),
            ("spec", "Specialization", 130, "w"), ("qual", "Qualification", 170, "w"),
            ("days", "Availability", 100, "w"), ("time", "Timing", 140, "w"),
            ("fee", "Fee", 80, "e"), ("contact", "Contact", 100, "w"), ("status", "Status", 75, "w")],
            on_double_click=self.edit_doctor, tag_colors={"Inactive": config.SLATE_500})
        self.table.pack(fill=BOTH, expand=YES)

    def clear_filters(self):
        self.search_var.set("")
        self.spec_var.set("All")
        self.status_var.set("All")
        self.refresh()

    def current_rows(self):
        return self.model.search(self.search_var.get(), self.spec_var.get(), self.status_var.get())

    def refresh(self):
        rows = self.current_rows()
        self.table.load([(r["doctor_id"], r["full_name"], r["specialization"], r["qualification"],
                          days_to_label(r["available_days"]),
                          f"{format_time(r['available_from'])} - {format_time(r['available_to'])}",
                          format_inr(r["consultation_fee"], 0), r["mobile"], r["status"]) for r in rows],
                        [r["status"] for r in rows])
        active = sum(1 for r in rows if r["status"] == "Active")
        self.count_label.configure(text=f"{len(rows)} doctor(s)  •  {active} active")

    def _selected(self):
        doctor_id = self.table.selected_id()
        if not doctor_id:
            dialogs.info(self, "Please select a doctor in the table first.", "No doctor selected")
        return doctor_id

    def add_doctor(self):
        def submit(values):
            doctor_id = self.model.add(_to_model(values))
            self.after(50, lambda: dialogs.success(self, f"Doctor added successfully.\n\nDoctor ID: {doctor_id}"))
            self.refresh()
        FormDialog(self, "Add New Doctor", doctor_fields(SPECIALIZATIONS),
                   {"availability": "Mon - Sat", "available_from": "09:00", "available_to": "17:00",
                    "status": "Active", "experience_years": "0", "consultation_fee": "500"},
                   on_submit=submit, submit_text="Save Doctor",
                   subtitle="Doctor ID will be generated automatically (LC-DOC-xxxx)")

    def edit_doctor(self):
        doctor_id = self._selected()
        if not doctor_id:
            return
        doctor = dict(self.model.get_by_id(doctor_id))
        doctor["full_name"] = doctor["full_name"].replace("Dr. ", "", 1)
        doctor["availability"] = days_to_label(doctor["available_days"])
        doctor["consultation_fee"] = f"{doctor['consultation_fee']:g}"
        fields = doctor_fields(SPECIALIZATIONS)
        if doctor["availability"] not in config.AVAILABILITY_PRESETS:
            # custom day list from an older record - keep it selectable
            config.AVAILABILITY_PRESETS[doctor["availability"]] = doctor["available_days"]
            fields[6]["options"] = list(config.AVAILABILITY_PRESETS)

        def submit(values):
            self.model.update(doctor_id, _to_model(values))
            self.refresh()
        FormDialog(self, f"Edit Doctor - {doctor_id}", fields, doctor, on_submit=submit,
                   submit_text="Update Doctor")

    def toggle_status(self):
        doctor_id = self._selected()
        if not doctor_id:
            return
        doctor = self.model.get_by_id(doctor_id)
        new_status = "Inactive" if doctor["status"] == "Active" else "Active"
        message = f"Mark {doctor['full_name']} as {new_status}?"
        if new_status == "Inactive":
            message += "\n\nInactive doctors cannot receive new appointments. Existing records are kept."
        if dialogs.confirm(self, message):
            if run_safely(self, lambda: self.model.set_status(doctor_id, new_status)):
                self.refresh()

    def delete_doctor(self):
        doctor_id = self._selected()
        if not doctor_id:
            return
        doctor = self.model.get_by_id(doctor_id)
        if dialogs.confirm(self, f"Delete {doctor['full_name']} ({doctor_id})?\n\nThis cannot be undone."):
            if run_safely(self, lambda: self.model.delete(doctor_id), "Doctor deleted."):
                self.refresh()

    def export(self):
        rows = self.current_rows()
        if not rows:
            dialogs.info(self, "There are no doctor records to export.")
            return
        os.makedirs(config.EXPORTS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            parent=self, title="Export doctors", defaultextension=".csv", initialdir=config.EXPORTS_DIR,
            initialfile=f"Latur_Care_Doctors_{timestamp()}.csv", filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        headers = ["Doctor ID", "Name", "Specialization", "Qualification", "Experience (years)", "Mobile",
                   "Email", "Available Days", "From", "To", "Consultation Fee", "Status"]
        data = [[r["doctor_id"], r["full_name"], r["specialization"], r["qualification"], r["experience_years"],
                 r["mobile"], r["email"], r["available_days"], r["available_from"], r["available_to"],
                 r["consultation_fee"], r["status"]] for r in rows]
        if run_safely(self, lambda: export_csv(path, headers, data)):
            dialogs.success(self, f"{len(data)} doctor record(s) exported to:\n{path}")
