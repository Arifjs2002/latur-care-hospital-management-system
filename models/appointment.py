"""
appointment.py
--------------
Appointment scheduling with conflict prevention.

Conflict prevention works on TWO levels:
1. Application level - before saving, we check whether the doctor (or the
   patient) already has a non-cancelled appointment in that slot and show a
   clear message.
2. Database level - a UNIQUE partial index (see migrations.py) makes it
   impossible to store two active appointments for one doctor in one slot,
   even if the application check were bypassed.
"""

from datetime import date, datetime, timedelta

from config import APPOINTMENT_STATUSES, SLOT_MINUTES
from models.base import BaseModel, ValidationError
from utils.formatters import format_date, format_time
from utils.validators import (
    first_error, parse_date, validate_choice, validate_date, validate_not_empty, validate_time,
)

ID_PREFIX = "LC-APT-"
ACTIVE_STATUSES = ("Pending", "Confirmed")
WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

SELECT_JOINED = """
    SELECT a.*, p.full_name AS patient_name, p.mobile AS patient_mobile,
           d.full_name AS doctor_name, d.specialization
    FROM appointments a
    JOIN patients p ON p.patient_id = a.patient_id
    JOIN doctors d  ON d.doctor_id  = a.doctor_id
"""


class Appointment(BaseModel):
    # ------------------------------------------------------------------
    # Slots and validation
    # ------------------------------------------------------------------
    @staticmethod
    def _time_range(start, end):
        current = datetime.strptime(start, "%H:%M")
        finish = datetime.strptime(end, "%H:%M")
        while current < finish:
            yield current.strftime("%H:%M")
            current += timedelta(minutes=SLOT_MINUTES)

    def available_slots(self, doctor_id, appointment_date, exclude_id=None):
        """Free time slots for a doctor on a date (respecting working days,
        working hours, existing bookings and - for today - the current time)."""
        doctor = self.db.fetch_one("SELECT * FROM doctors WHERE doctor_id = ?", (doctor_id,))
        if not doctor or validate_date(appointment_date)[0] is False:
            return []
        day = parse_date(appointment_date)
        if WEEKDAY_NAMES[day.weekday()] not in doctor["available_days"].split(","):
            return []
        booked = {row["appointment_time"] for row in self.db.fetch_all(
            "SELECT appointment_time FROM appointments WHERE doctor_id = ? AND appointment_date = ? "
            "AND status <> 'Cancelled' AND appointment_id <> ?",
            (doctor_id, appointment_date, exclude_id or ""))}
        now_hhmm = datetime.now().strftime("%H:%M")
        slots = []
        for slot in self._time_range(doctor["available_from"], doctor["available_to"]):
            if slot in booked:
                continue
            if day == date.today() and slot <= now_hhmm:
                continue
            slots.append(slot)
        return slots

    def validate(self, data, appointment_id=None, allow_past=False):
        error = first_error(
            validate_not_empty(data.get("patient_id"), "Patient"),
            validate_not_empty(data.get("doctor_id"), "Doctor"),
            validate_date(data.get("appointment_date"), "Appointment date"),
            validate_time(data.get("appointment_time"), "Appointment time"),
            validate_not_empty(data.get("reason"), "Reason for visit"),
            validate_choice(data.get("status"), APPOINTMENT_STATUSES, "Status"),
        )
        if error:
            raise ValidationError(error)

        patient = self.db.fetch_one("SELECT full_name FROM patients WHERE patient_id = ?",
                                    (data["patient_id"],))
        doctor = self.db.fetch_one("SELECT * FROM doctors WHERE doctor_id = ?", (data["doctor_id"],))
        if not patient:
            raise ValidationError("Please select a valid patient.")
        if not doctor:
            raise ValidationError("Please select a valid doctor.")

        appt_date = parse_date(data["appointment_date"])
        appt_time = data["appointment_time"]
        is_active = data["status"] in ACTIVE_STATUSES

        if is_active:
            if doctor["status"] != "Active":
                raise ValidationError(f"{doctor['full_name']} is currently Inactive.")
            if not allow_past:
                if appt_date < date.today():
                    raise ValidationError("Pending/Confirmed appointments cannot be in the past.")
                if appt_date == date.today() and appt_time <= datetime.now().strftime("%H:%M"):
                    raise ValidationError("The selected time has already passed today.")
            weekday = WEEKDAY_NAMES[appt_date.weekday()]
            if weekday not in doctor["available_days"].split(","):
                raise ValidationError(
                    f"{doctor['full_name']} is not available on {weekday}days "
                    f"(works: {doctor['available_days'].replace(',', ', ')}).")
            if not (doctor["available_from"] <= appt_time < doctor["available_to"]):
                raise ValidationError(
                    f"{doctor['full_name']} is available only between "
                    f"{format_time(doctor['available_from'])} and {format_time(doctor['available_to'])}.")

        if data["status"] != "Cancelled":
            self._check_conflicts(data, appointment_id)

    def _check_conflicts(self, data, appointment_id=None):
        doctor_clash = self.db.fetch_one(
            SELECT_JOINED + " WHERE a.doctor_id = ? AND a.appointment_date = ? "
            "AND a.appointment_time = ? AND a.status <> 'Cancelled' AND a.appointment_id <> ?",
            (data["doctor_id"], data["appointment_date"], data["appointment_time"],
             appointment_id or ""))
        if doctor_clash:
            raise ValidationError(
                f"Appointment conflict: {doctor_clash['doctor_name']} already has appointment "
                f"{doctor_clash['appointment_id']} with {doctor_clash['patient_name']} on "
                f"{format_date(data['appointment_date'])} at {format_time(data['appointment_time'])}. "
                "Please choose another time slot.")
        patient_clash = self.db.fetch_one(
            SELECT_JOINED + " WHERE a.patient_id = ? AND a.appointment_date = ? "
            "AND a.appointment_time = ? AND a.status <> 'Cancelled' AND a.appointment_id <> ?",
            (data["patient_id"], data["appointment_date"], data["appointment_time"],
             appointment_id or ""))
        if patient_clash:
            raise ValidationError(
                f"The patient already has appointment {patient_clash['appointment_id']} with "
                f"{patient_clash['doctor_name']} at the same date and time.")

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def add(self, data, is_demo=0, allow_past=False):
        self.validate(data, allow_past=allow_past)
        with self.db.transaction():
            appointment_id = self.next_id("appointments", "appointment_id", ID_PREFIX, 5)
            self.db.execute(
                "INSERT INTO appointments (appointment_id, patient_id, doctor_id, appointment_date, "
                "appointment_time, reason, status, notes, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (appointment_id, data["patient_id"], data["doctor_id"], data["appointment_date"],
                 data["appointment_time"], data["reason"].strip(), data["status"],
                 (data.get("notes") or "").strip() or None, is_demo))
            if not is_demo:
                self.log("Appointments", "Appointment booked",
                         f"{appointment_id} on {format_date(data['appointment_date'])} "
                         f"{format_time(data['appointment_time'])}")
        return appointment_id

    def update(self, appointment_id, data):
        existing = self.get_by_id(appointment_id)
        if not existing:
            raise ValidationError("The selected appointment no longer exists.")
        # Past appointments may still be edited (e.g. to add notes / mark completed)
        unchanged_slot = (existing["appointment_date"] == data.get("appointment_date") and
                          existing["appointment_time"] == data.get("appointment_time"))
        self.validate(data, appointment_id, allow_past=unchanged_slot)
        with self.db.transaction():
            self.db.execute(
                "UPDATE appointments SET patient_id = ?, doctor_id = ?, appointment_date = ?, "
                "appointment_time = ?, reason = ?, status = ?, notes = ?, updated_at = ? "
                "WHERE appointment_id = ?",
                (data["patient_id"], data["doctor_id"], data["appointment_date"],
                 data["appointment_time"], data["reason"].strip(), data["status"],
                 (data.get("notes") or "").strip() or None, self.now(), appointment_id))
            self.log("Appointments", "Appointment updated", f"{appointment_id} ({data['status']})")

    def set_status(self, appointment_id, new_status):
        appointment = self.get_by_id(appointment_id)
        if not appointment:
            raise ValidationError("The selected appointment no longer exists.")
        if new_status not in APPOINTMENT_STATUSES:
            raise ValidationError("Invalid appointment status.")
        old_status = appointment["status"]
        if old_status == new_status:
            return
        if old_status == "Completed" and new_status == "Cancelled":
            raise ValidationError("A completed appointment cannot be cancelled.")
        if new_status == "Completed" and parse_date(appointment["appointment_date"]) > date.today():
            raise ValidationError("A future appointment cannot be marked as Completed.")
        if old_status == "Cancelled":
            # Re-opening: the slot may have been given to someone else.
            self._check_conflicts(dict(appointment), appointment_id)
        with self.db.transaction():
            self.db.execute(
                "UPDATE appointments SET status = ?, updated_at = ? WHERE appointment_id = ?",
                (new_status, self.now(), appointment_id))
            self.log("Appointments", f"Appointment {new_status.lower()}",
                     f"{appointment_id} - {appointment['patient_id']}")

    def delete(self, appointment_id):
        if not self.get_by_id(appointment_id):
            raise ValidationError("The selected appointment no longer exists.")
        with self.db.transaction():
            # Invoices keep their data; their appointment link becomes NULL.
            self.db.execute("DELETE FROM appointments WHERE appointment_id = ?", (appointment_id,))
            self.log("Appointments", "Appointment deleted", appointment_id)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def get_by_id(self, appointment_id):
        return self.db.fetch_one(SELECT_JOINED + " WHERE a.appointment_id = ?", (appointment_id,))

    def search(self, keyword="", status="All", doctor_id="All", date_from=None, date_to=None):
        conditions, params = [], []
        if keyword.strip():
            like = f"%{keyword.strip()}%"
            conditions.append("(p.full_name LIKE ? OR d.full_name LIKE ? OR a.appointment_id LIKE ? "
                              "OR a.patient_id LIKE ? OR a.reason LIKE ?)")
            params += [like] * 5
        if status != "All":
            conditions.append("a.status = ?")
            params.append(status)
        if doctor_id != "All":
            conditions.append("a.doctor_id = ?")
            params.append(doctor_id)
        if date_from:
            conditions.append("a.appointment_date >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("a.appointment_date <= ?")
            params.append(date_to)
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        return self.db.fetch_all(
            SELECT_JOINED + where + " ORDER BY a.appointment_date DESC, a.appointment_time DESC",
            tuple(params))

    def get_all(self):
        return self.search()

    def list_completed_without_invoice(self, patient_id):
        rows = self.db.fetch_all(
            SELECT_JOINED + " WHERE a.patient_id = ? AND a.status = 'Completed' AND NOT EXISTS "
            "(SELECT 1 FROM bills b WHERE b.appointment_id = a.appointment_id) "
            "ORDER BY a.appointment_date DESC", (patient_id,))
        return rows

    def count_on(self, day_iso):
        return self.db.scalar(
            "SELECT COUNT(*) FROM appointments WHERE appointment_date = ? AND status <> 'Cancelled'",
            (day_iso,))

    def count_by_status(self, status, date_from=None, date_to=None):
        query = "SELECT COUNT(*) FROM appointments WHERE status = ?"
        params = [status]
        if date_from:
            query += " AND appointment_date >= ?"
            params.append(date_from)
        if date_to:
            query += " AND appointment_date <= ?"
            params.append(date_to)
        return self.db.scalar(query, tuple(params))

    def status_breakdown(self, date_from=None, date_to=None):
        return {status: self.count_by_status(status, date_from, date_to)
                for status in APPOINTMENT_STATUSES}

    def get_recent(self, limit=8):
        """Most recent appointments up to today plus the next 7 days."""
        upper = (date.today() + timedelta(days=7)).isoformat()
        return self.db.fetch_all(
            SELECT_JOINED + " WHERE a.appointment_date <= ? "
            "ORDER BY a.appointment_date DESC, a.appointment_time DESC LIMIT ?", (upper, limit))
