"""
appointment_view.py
-------------------
Appointment scheduling. The time drop-down only offers FREE slots for the
selected doctor and date (working days, working hours and existing bookings
are respected), and the model re-checks for conflicts before saving.
"""

import tkinter as tk
from datetime import date, timedelta

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, YES

import config
from models.appointment import Appointment
from models.doctor import Doctor, days_to_label
from models.patient import Patient
from utils import dialogs
from utils.formatters import format_date, format_inr, format_time
from utils.ui import Card, DataTable, DatePicker, FormDialog, PageHeader, run_safely
from utils.validators import validate_date

STATUS_COLORS = {"Pending": "#D97706", "Confirmed": config.BLUE, "Completed": config.TEAL,
                 "Cancelled": config.DANGER}


def _id_of(choice):
    return choice.split("|")[0].strip() if choice else ""


class AppointmentView(tb.Frame):
    def __init__(self, master, app, open_new=False, **_options):
        super().__init__(master)
        self.app = app
        self.model = Appointment()
        self.doctor_model = Doctor()
        self.patient_model = Patient()
        self._build()
        self.refresh()
        if open_new:
            self.after(150, self.new_appointment)

    def _build(self):
        PageHeader(self, "Appointment Management", "Book, reschedule and track patient appointments",
                   [("Book Appointment", "primary", self.new_appointment, "plus")]).pack(fill=X, pady=(0, 12))

        filters = Card(self, padding=(14, 10))
        filters.pack(fill=X, pady=(0, 10))
        bar = filters.body
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="All")
        self.doctor_var = tk.StringVar(value="All")
        doctors = self.doctor_model.list_for_selection(active_only=False)
        self.doctor_choices = ["All"] + [label for _, label in doctors]

        tb.Label(bar, text="Search", style="CardSmall.TLabel").grid(row=0, column=0, sticky="w")
        search = tb.Entry(bar, textvariable=self.search_var, width=16)
        search.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        search.bind("<KeyRelease>", lambda _e: self.refresh())
        tb.Label(bar, text="Status", style="CardSmall.TLabel").grid(row=0, column=1, sticky="w")
        status = tb.Combobox(bar, textvariable=self.status_var, values=["All"] + config.APPOINTMENT_STATUSES,
                             state="readonly", width=11)
        status.grid(row=1, column=1, padx=(0, 10))
        status.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        tb.Label(bar, text="Doctor", style="CardSmall.TLabel").grid(row=0, column=2, sticky="w")
        doctor = tb.Combobox(bar, textvariable=self.doctor_var, values=self.doctor_choices, state="readonly",
                             width=22)
        doctor.grid(row=1, column=2, padx=(0, 10))
        doctor.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        tb.Label(bar, text="From date", style="CardSmall.TLabel").grid(row=0, column=3, sticky="w")
        self.from_picker = DatePicker(bar, allow_empty=True, width=11, on_change=self.refresh,
                                      style_name="Card.TFrame")
        self.from_picker.grid(row=1, column=3, padx=(0, 10))
        tb.Label(bar, text="To date", style="CardSmall.TLabel").grid(row=0, column=4, sticky="w")
        self.to_picker = DatePicker(bar, allow_empty=True, width=11, on_change=self.refresh,
                                    style_name="Card.TFrame")
        self.to_picker.grid(row=1, column=4, padx=(0, 10))
        quick = tb.Frame(bar, style="Card.TFrame")
        quick.grid(row=1, column=5, sticky="w")
        tb.Button(quick, text="Today", bootstyle="secondary-outline", command=self.show_today).pack(side=LEFT)
        tb.Button(quick, text="Upcoming", bootstyle="secondary-outline", command=self.show_upcoming).pack(
            side=LEFT, padx=4)
        tb.Button(quick, text="Clear", bootstyle="link", command=self.clear_filters).pack(side=LEFT)
        bar.columnconfigure(0, weight=1)

        table_card = Card(self, padding=(14, 10))
        table_card.pack(fill=BOTH, expand=YES)
        toolbar = tb.Frame(table_card.body, style="Card.TFrame")
        toolbar.pack(fill=X, pady=(0, 8))
        self.count_label = tb.Label(toolbar, text="", style="CardBold.TLabel")
        self.count_label.pack(side=LEFT)
        for text, style, command in [("Delete", "danger-outline", self.delete),
                                     ("Cancel", "warning-outline", lambda: self.change_status("Cancelled")),
                                     ("Complete", "success-outline", lambda: self.change_status("Completed")),
                                     ("Confirm", "info-outline", lambda: self.change_status("Confirmed")),
                                     ("Edit", "primary-outline", self.edit)]:
            tb.Button(toolbar, text=text, bootstyle=style, command=command).pack(side=RIGHT, padx=(6, 0))

        self.table = DataTable(table_card.body, [
            ("id", "Appointment ID", 122, "w"), ("date", "Date", 95, "w"), ("time", "Time", 75, "w"),
            ("patient", "Patient", 150, "w"), ("doctor", "Doctor", 150, "w"), ("spec", "Department", 120, "w"),
            ("reason", "Reason for Visit", 180, "w"), ("status", "Status", 85, "w")],
            on_double_click=self.edit, tag_colors=STATUS_COLORS)
        self.table.pack(fill=BOTH, expand=YES)

    # ------------------------------------------------------------------
    def show_today(self):
        today = date.today().isoformat()
        self.from_picker.set(today)
        self.to_picker.set(today)
        self.refresh()

    def show_upcoming(self):
        self.from_picker.set(date.today().isoformat())
        self.to_picker.set((date.today() + timedelta(days=30)).isoformat())
        self.status_var.set("All")
        self.refresh()

    def clear_filters(self):
        self.search_var.set("")
        self.status_var.set("All")
        self.doctor_var.set("All")
        self.from_picker.set("")
        self.to_picker.set("")
        self.refresh()

    def refresh(self):
        date_from, date_to = self.from_picker.get() or None, self.to_picker.get() or None
        for value in (date_from, date_to):
            if value and not validate_date(value)[0]:
                dialogs.warning(self, "Dates must be in YYYY-MM-DD format.")
                return
        doctor_id = "All" if self.doctor_var.get() == "All" else _id_of(self.doctor_var.get())
        rows = self.model.search(self.search_var.get(), self.status_var.get(), doctor_id, date_from, date_to)
        self.table.load([(r["appointment_id"], format_date(r["appointment_date"]),
                          format_time(r["appointment_time"]), r["patient_name"], r["doctor_name"],
                          r["specialization"], r["reason"], r["status"]) for r in rows],
                        [r["status"] for r in rows])
        pending = sum(1 for r in rows if r["status"] == "Pending")
        self.count_label.configure(text=f"{len(rows)} appointment(s)  \u2022  {pending} pending")

    def _selected(self):
        appointment_id = self.table.selected_id()
        if not appointment_id:
            dialogs.info(self, "Please select an appointment in the table first.", "No appointment selected")
        return appointment_id

    # ------------------------------------------------------------------
    def _form(self, title, values, appointment_id=None):
        patients = self.patient_model.list_for_selection()
        doctors = self.doctor_model.list_for_selection(active_only=True)
        if not patients or not doctors:
            dialogs.warning(self, "Please add at least one patient and one active doctor first.")
            return
        patient_labels = [label for _, label in patients]
        doctor_labels = [label for _, label in doctors]
        if appointment_id:
            current = self.model.get_by_id(appointment_id)
            current_doctor = next((label for label in self.doctor_model.list_for_selection(False)
                                   if label[0] == current["doctor_id"]), None)
            if current_doctor and current_doctor[1] not in doctor_labels:
                doctor_labels.append(current_doctor[1])
        statuses = config.APPOINTMENT_STATUSES if appointment_id else ["Pending", "Confirmed"]
        fields = [
            {"key": "patient", "label": "Patient", "type": "readonly_combo", "options": patient_labels,
             "required": True, "span": 2},
            {"key": "doctor", "label": "Doctor", "type": "readonly_combo", "options": doctor_labels,
             "required": True, "span": 2},
            {"key": "doctor_info", "label": "", "type": "info", "span": 2},
            {"key": "appointment_date", "label": "Appointment date", "type": "date", "required": True},
            {"key": "appointment_time", "label": "Time slot (24-hour)", "type": "readonly_combo",
             "options": [], "required": True},
            {"key": "reason", "label": "Reason for visit", "required": True, "span": 2},
            {"key": "status", "label": "Status", "type": "readonly_combo", "options": statuses, "required": True},
            {"key": "notes", "label": "Notes", "type": "text", "height": 2, "span": 2},
        ]

        def update_slots(_key, dialog):
            doctor_id = _id_of(dialog.get("doctor"))
            day = dialog.get("appointment_date")
            doctor = self.doctor_model.get_by_id(doctor_id) if doctor_id else None
            if not doctor:
                dialog.set("doctor_info", "Select a doctor to see available time slots.")
                return
            if not validate_date(day)[0]:
                dialog.set("doctor_info", "Enter a valid date (YYYY-MM-DD).")
                dialog.set_options("appointment_time", [])
                return
            slots = self.model.available_slots(doctor_id, day, appointment_id)
            dialog.set_options("appointment_time", slots)
            if dialog.get("appointment_time") not in slots:
                dialog.set("appointment_time", slots[0] if slots else "")
            availability = (f"{doctor['specialization']}  •  {days_to_label(doctor['available_days'])}, "
                            f"{format_time(doctor['available_from'])} - {format_time(doctor['available_to'])}  "
                            f"•  Fee {format_inr(doctor['consultation_fee'], 0)}")
            if slots:
                dialog.set("doctor_info", f"{availability}\n{len(slots)} free slot(s) on {format_date(day)}.")
            else:
                dialog.set("doctor_info", f"{availability}\nNo free slots on {format_date(day)} - "
                                          "the doctor is fully booked, not working that day, or the time has passed.")

        def submit(form_values):
            data = {"patient_id": _id_of(form_values["patient"]), "doctor_id": _id_of(form_values["doctor"]),
                    "appointment_date": form_values["appointment_date"],
                    "appointment_time": form_values["appointment_time"], "reason": form_values["reason"],
                    "status": form_values["status"], "notes": form_values["notes"]}
            if appointment_id:
                self.model.update(appointment_id, data)
            else:
                new_id = self.model.add(data)
                self.after(50, lambda: dialogs.success(
                    self, f"Appointment {new_id} booked for {format_date(data['appointment_date'])} at "
                          f"{format_time(data['appointment_time'])}."))
            self.refresh()

        dialog = FormDialog(self, title, fields, values, on_submit=submit, on_change=update_slots,
                            submit_text="Save", width=660,
                            subtitle="Only free time slots of the selected doctor are listed.")
        update_slots(None, dialog)
        if values.get("appointment_time"):
            current_options = list(dialog.widgets["appointment_time"].cget("values"))
            if values["appointment_time"] not in current_options:
                dialog.set_options("appointment_time", sorted(current_options + [values["appointment_time"]]))
            dialog.set("appointment_time", values["appointment_time"])

    def new_appointment(self):
        self._form("Book Appointment", {"appointment_date": date.today().isoformat(), "status": "Pending"})

    def edit(self):
        appointment_id = self._selected()
        if not appointment_id:
            return
        a = self.model.get_by_id(appointment_id)
        patients = dict(self.patient_model.list_for_selection())
        doctors = dict(self.doctor_model.list_for_selection(active_only=False))
        self._form(f"Edit Appointment - {appointment_id}", {
            "patient": patients.get(a["patient_id"], ""), "doctor": doctors.get(a["doctor_id"], ""),
            "appointment_date": a["appointment_date"], "appointment_time": a["appointment_time"],
            "reason": a["reason"], "status": a["status"], "notes": a["notes"] or ""}, appointment_id)

    def change_status(self, status):
        appointment_id = self._selected()
        if not appointment_id:
            return
        a = self.model.get_by_id(appointment_id)
        if a["status"] == status:
            dialogs.info(self, f"This appointment is already {status}.")
            return
        if status == "Cancelled" and not dialogs.confirm(
                self, f"Cancel appointment {appointment_id} for {a['patient_name']} on "
                      f"{format_date(a['appointment_date'])} at {format_time(a['appointment_time'])}?"):
            return
        if run_safely(self, lambda: self.model.set_status(appointment_id, status)):
            self.refresh()

    def delete(self):
        appointment_id = self._selected()
        if not appointment_id:
            return
        if dialogs.confirm(self, f"Permanently delete appointment {appointment_id}?\n\n"
                                 "Tip: use 'Cancel' to keep the record in the appointment history."):
            if run_safely(self, lambda: self.model.delete(appointment_id), "Appointment deleted."):
                self.refresh()
