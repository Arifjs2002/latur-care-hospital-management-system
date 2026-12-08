"""
patient_view.py
---------------
Patient management: list with search + filters, add / edit in a form
dialog, full details with appointment & invoice history, safe delete,
and CSV export.
"""

import os
import shutil
import tkinter as tk
from tkinter import filedialog

import ttkbootstrap as tb
from PIL import Image, ImageTk
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, YES

import config
from models.base import ValidationError
from models.patient import Patient
from utils import dialogs
from utils.formatters import calculate_age, format_date, format_inr, format_time
from utils.helpers import export_csv, safe_filename, timestamp
from utils.ui import Card, DataTable, FormDialog, PageHeader, run_safely

PHOTO_TYPES = [("Images", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")]


def patient_fields():
    return [
        {"key": "full_name", "label": "Full name", "required": True},
        {"key": "date_of_birth", "label": "Date of birth", "type": "date", "required": True,
         "hint": "Age is calculated automatically"},
        {"key": "gender", "label": "Gender", "type": "readonly_combo", "options": config.GENDERS,
         "required": True},
        {"key": "blood_group", "label": "Blood group", "type": "readonly_combo",
         "options": config.BLOOD_GROUPS, "required": True},
        {"key": "mobile", "label": "Mobile number", "required": True, "hint": "10 digits, e.g. 9876543210"},
        {"key": "city", "label": "City / Taluka", "type": "combo", "options": config.CITIES,
         "required": True},
        {"key": "address", "label": "Address", "required": True, "span": 2},
        {"key": "emergency_contact_name", "label": "Emergency contact name"},
        {"key": "emergency_contact_phone", "label": "Emergency contact number"},
        {"key": "medical_history", "label": "Medical history / allergies", "type": "text", "span": 2},
        {"key": "photo_path", "label": "Patient photo (optional)", "type": "file", "span": 2,
         "filetypes": PHOTO_TYPES},
    ]


class PatientView(tb.Frame):
    def __init__(self, master, app, **_options):
        super().__init__(master)
        self.app = app
        self.model = Patient()
        self._build()
        self.refresh()

    def _build(self):
        PageHeader(self, "Patient Management", "Register patients and maintain their medical records",
                   [("Export CSV", "secondary-outline", self.export),
                    ("Add Patient", "primary", self.add_patient, "plus")]).pack(fill=X, pady=(0, 12))

        filters = Card(self, padding=(14, 10))
        filters.pack(fill=X, pady=(0, 10))
        bar = filters.body
        self.search_var = tk.StringVar()
        self.gender_var = tk.StringVar(value="All")
        self.blood_var = tk.StringVar(value="All")
        self.city_var = tk.StringVar(value="All")
        tb.Label(bar, text="Search", style="CardSmall.TLabel").grid(row=0, column=0, sticky="w")
        search = tb.Entry(bar, textvariable=self.search_var, width=34)
        search.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        search.bind("<KeyRelease>", lambda _e: self.refresh())
        for col, (label, var, values) in enumerate([
                ("Gender", self.gender_var, ["All"] + config.GENDERS),
                ("Blood group", self.blood_var, ["All"] + config.BLOOD_GROUPS),
                ("City / Taluka", self.city_var, ["All"] + sorted(set(config.CITIES + self.model.get_cities())))],
                start=1):
            tb.Label(bar, text=label, style="CardSmall.TLabel").grid(row=0, column=col, sticky="w")
            combo = tb.Combobox(bar, textvariable=var, values=values, state="readonly", width=13)
            combo.grid(row=1, column=col, sticky="w", padx=(0, 10))
            combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        tb.Button(bar, text="Clear filters", bootstyle="link", command=self.clear_filters).grid(
            row=1, column=4, sticky="w")
        bar.columnconfigure(0, weight=1)

        table_card = Card(self, padding=(14, 10))
        table_card.pack(fill=BOTH, expand=YES)
        toolbar = tb.Frame(table_card.body, style="Card.TFrame")
        toolbar.pack(fill=X, pady=(0, 8))
        self.count_label = tb.Label(toolbar, text="", style="CardBold.TLabel")
        self.count_label.pack(side=LEFT)
        for text, style, command in [("Delete", "danger-outline", self.delete_patient),
                                     ("Edit", "info-outline", self.edit_patient),
                                     ("View Details", "primary-outline", self.view_details)]:
            tb.Button(toolbar, text=text, bootstyle=style, command=command).pack(side=RIGHT, padx=(6, 0))

        self.table = DataTable(table_card.body, [
            ("id", "Patient ID", 100, "w"), ("name", "Full Name", 170, "w"), ("age", "Age", 50, "center"),
            ("gender", "Gender", 70, "w"), ("blood", "Blood", 55, "center"), ("mobile", "Mobile", 100, "w"),
            ("city", "City / Taluka", 100, "w"), ("emergency", "Emergency Contact", 170, "w"),
            ("registered", "Registered", 95, "w")], on_double_click=self.view_details)
        self.table.pack(fill=BOTH, expand=YES)

    # ------------------------------------------------------------------
    def clear_filters(self):
        self.search_var.set("")
        for var in (self.gender_var, self.blood_var, self.city_var):
            var.set("All")
        self.refresh()

    def current_rows(self):
        return self.model.search(self.search_var.get(), self.gender_var.get(), self.blood_var.get(),
                                 self.city_var.get())

    def refresh(self):
        rows = self.current_rows()
        self.table.load([(r["patient_id"], r["full_name"], calculate_age(r["date_of_birth"]), r["gender"],
                          r["blood_group"], r["mobile"], r["city"] or "",
                          r["emergency_contact_name"] or "-", format_date(r["registration_date"]))
                         for r in rows])
        self.count_label.configure(text=f"{len(rows)} patient(s)")

    def _selected(self):
        patient_id = self.table.selected_id()
        if not patient_id:
            dialogs.info(self, "Please select a patient in the table first.", "No patient selected")
        return patient_id

    @staticmethod
    def _store_photo(values):
        """Copy a newly chosen photo into data/patient_photos (relative path)."""
        path = values.get("photo_path")
        if not path or path.startswith("patient_photos/") or not os.path.isabs(path):
            return values
        if not os.path.isfile(path):
            raise ValidationError("The selected photo file could not be found.")
        os.makedirs(config.PHOTOS_DIR, exist_ok=True)
        extension = os.path.splitext(path)[1].lower() or ".png"
        name = f"{safe_filename(values['full_name'])}_{timestamp()}{extension}"
        shutil.copy2(path, os.path.join(config.PHOTOS_DIR, name))
        values["photo_path"] = f"patient_photos/{name}"
        return values

    def add_patient(self):
        def submit(values):
            self.model.validate(values)
            patient_id = self.model.add(self._store_photo(values))
            self.after(50, lambda: dialogs.success(self, f"Patient registered successfully.\n\nPatient ID: "
                                                         f"{patient_id}"))
            self.refresh()
        FormDialog(self, "Register New Patient", patient_fields(), {"gender": "Male", "blood_group": "O+",
                                                                    "city": "Latur", "date_of_birth": "1990-01-01"},
                   on_submit=submit, submit_text="Save Patient",
                   subtitle="Patient ID will be generated automatically (LC-PAT-xxxx)")

    def edit_patient(self):
        patient_id = self._selected()
        if not patient_id:
            return
        patient = dict(self.model.get_by_id(patient_id))

        def submit(values):
            self.model.validate(values, patient_id)
            self.model.update(patient_id, self._store_photo(values))
            self.refresh()
        FormDialog(self, f"Edit Patient - {patient_id}", patient_fields(), patient, on_submit=submit,
                   submit_text="Update Patient", subtitle=f"Registered on {format_date(patient['registration_date'])}")

    def delete_patient(self):
        patient_id = self._selected()
        if not patient_id:
            return
        patient = self.model.get_by_id(patient_id)
        counts = self.model.dependency_counts(patient_id)
        include_history = False
        if counts["appointments"] or counts["invoices"]:
            if not dialogs.confirm(
                    self, f"{patient['full_name']} ({patient_id}) has {counts['appointments']} appointment(s) "
                          f"and {counts['invoices']} invoice(s).\n\nDeleting the patient will ALSO permanently "
                          "delete this history (medicine stock is not changed).\n\nDo you want to continue?",
                    "Patient has history"):
                return
            include_history = True
        elif not dialogs.confirm(self, f"Delete patient {patient['full_name']} ({patient_id})?\n\n"
                                       "This action cannot be undone."):
            return
        if run_safely(self, lambda: self.model.delete(patient_id, include_history),
                      "Patient record deleted."):
            self.refresh()

    def export(self):
        rows = self.current_rows()
        if not rows:
            dialogs.info(self, "There are no patient records to export.")
            return
        os.makedirs(config.EXPORTS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            parent=self, title="Export patients", defaultextension=".csv", initialdir=config.EXPORTS_DIR,
            initialfile=f"Latur_Care_Patients_{timestamp()}.csv", filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        headers = ["Patient ID", "Full Name", "Date of Birth", "Age", "Gender", "Blood Group", "Mobile",
                   "Address", "City", "Emergency Contact", "Emergency Number", "Medical History",
                   "Registration Date"]
        data = [[r["patient_id"], r["full_name"], r["date_of_birth"], calculate_age(r["date_of_birth"]),
                 r["gender"], r["blood_group"], r["mobile"], r["address"], r["city"],
                 r["emergency_contact_name"], r["emergency_contact_phone"], r["medical_history"],
                 r["registration_date"]] for r in rows]
        if run_safely(self, lambda: export_csv(path, headers, data)):
            dialogs.success(self, f"{len(data)} patient record(s) exported to:\n{path}")

    def view_details(self):
        patient_id = self._selected()
        if patient_id:
            PatientDetailsDialog(self, patient_id)


class PatientDetailsDialog(tb.Toplevel):
    """Read-only patient profile with appointment and invoice history."""

    def __init__(self, master, patient_id):
        super().__init__(master=master.winfo_toplevel(), title=f"Patient Details - {config.APP_NAME}")
        self.withdraw()
        model = Patient()
        patient = model.get_by_id(patient_id)
        appointments, invoices = model.get_history(patient_id)

        outer = tb.Frame(self, style="Card.TFrame", padding=22)
        outer.pack(fill=BOTH, expand=YES)
        top = tb.Frame(outer, style="Card.TFrame")
        top.pack(fill=X)

        photo = self._load_photo(patient["photo_path"])
        if photo:
            self._photo = photo
            tk.Label(top, autostyle=False, image=photo, bd=0).pack(side=LEFT, padx=(0, 16))
        else:
            initials = "".join(p[0] for p in patient["full_name"].split()[:2]).upper()
            tk.Label(top, autostyle=False, text=initials, bg=config.TEAL, fg="white", font=(config.FONT_FAMILY, 20, "bold"),
                     width=4, height=2).pack(side=LEFT, padx=(0, 16))
        head = tb.Frame(top, style="Card.TFrame")
        head.pack(side=LEFT, fill=X, expand=YES)
        tb.Label(head, text=patient["full_name"], style="CardTitle.TLabel",
                 font=(config.FONT_FAMILY, 16, "bold")).pack(anchor="w")
        tb.Label(head, text=f"{patient['patient_id']}  •  {calculate_age(patient['date_of_birth'])} years  "
                            f"•  {patient['gender']}  •  Blood group {patient['blood_group']}",
                 style="CardMuted.TLabel").pack(anchor="w")
        if patient["is_demo"]:
            tb.Label(head, text="Fictional demonstration record", style="CardSmall.TLabel",
                     foreground="#B45309").pack(anchor="w")

        info = tb.Frame(outer, style="Card.TFrame")
        info.pack(fill=X, pady=14)
        details = [
            ("Date of birth", format_date(patient["date_of_birth"])), ("Mobile", patient["mobile"]),
            ("City / Taluka", patient["city"] or "-"), ("Registered on", format_date(patient["registration_date"])),
            ("Emergency contact", f"{patient['emergency_contact_name'] or '-'}  {patient['emergency_contact_phone'] or ''}"),
            ("Address", patient["address"] or "-"),
            ("Medical history", patient["medical_history"] or "-"),
        ]
        for index, (label, value) in enumerate(details):
            row, col = divmod(index, 2) if index < 4 else (2 + index - 4, 0)
            span = 1 if index < 4 else 2
            cell = tb.Frame(info, style="Card.TFrame")
            cell.grid(row=row, column=col, columnspan=span, sticky="w", padx=(0, 30), pady=3)
            tb.Label(cell, text=label.upper(), style="CardSmall.TLabel").pack(anchor="w")
            tb.Label(cell, text=value, style="Card.TLabel", wraplength=700, justify=LEFT).pack(anchor="w")

        notebook = tb.Notebook(outer)
        notebook.pack(fill=BOTH, expand=YES)
        tab_a = tb.Frame(notebook, style="Card.TFrame", padding=6)
        tab_b = tb.Frame(notebook, style="Card.TFrame", padding=6)
        notebook.add(tab_a, text=f"Appointment History ({len(appointments)})")
        notebook.add(tab_b, text=f"Invoices ({len(invoices)})")
        table_a = DataTable(tab_a, [("id", "Appointment", 100, "w"), ("date", "Date", 90, "w"),
                                    ("time", "Time", 75, "w"), ("doctor", "Doctor", 150, "w"),
                                    ("reason", "Reason", 170, "w"), ("status", "Status", 85, "w")], height=5)
        table_a.pack(fill=BOTH, expand=YES)
        table_a.load([(a["appointment_id"], format_date(a["appointment_date"]), format_time(a["appointment_time"]),
                       a["doctor_name"], a["reason"], a["status"]) for a in appointments])
        table_b = DataTable(tab_b, [("id", "Invoice", 110, "w"), ("date", "Date", 95, "w"),
                                    ("total", "Total", 100, "e"), ("status", "Status", 80, "w"),
                                    ("method", "Method", 120, "w")], height=5)
        table_b.pack(fill=BOTH, expand=YES)
        table_b.load([(b["invoice_no"], format_date(b["invoice_date"]), format_inr(b["total_amount"]),
                       b["payment_status"], b["payment_method"] or "-") for b in invoices])

        tb.Button(outer, text="Close", bootstyle="secondary", command=self.destroy, width=10).pack(
            anchor="e", pady=(12, 0))
        self.bind("<Escape>", lambda _e: self.destroy())
        width = 820
        parent = master.winfo_toplevel()
        self.update_idletasks()
        height = min(self.winfo_reqheight(), parent.winfo_screenheight() - 80)
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + max(10, (parent.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        self.deiconify()
        self.transient(parent)
        self.grab_set()

    @staticmethod
    def _load_photo(relative_path):
        if not relative_path:
            return None
        path = os.path.join(config.DATA_DIR, relative_path)
        if not os.path.exists(path):
            return None
        try:
            image = Image.open(path)
            image.thumbnail((84, 84))
            return ImageTk.PhotoImage(image)
        except OSError:
            return None
