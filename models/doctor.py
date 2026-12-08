"""
doctor.py
---------
Doctor records: validation, CRUD, active/inactive status and availability.
IDs look like LC-DOC-0001.
"""

from config import AVAILABILITY_PRESETS, DOCTOR_STATUSES
from models.base import BaseModel, ValidationError
from utils.validators import (
    first_error, validate_choice, validate_email, validate_integer, validate_name,
    validate_not_empty, validate_number, validate_phone, validate_time,
)

ID_PREFIX = "LC-DOC-"

FIELDS = [
    "full_name", "specialization", "qualification", "mobile", "email",
    "available_days", "available_from", "available_to", "consultation_fee",
    "experience_years", "status",
]


def days_to_label(days_csv):
    """'Mon,Tue,Wed,Thu,Fri,Sat' -> 'Mon - Sat' (or the raw list)."""
    for label, value in AVAILABILITY_PRESETS.items():
        if value == days_csv:
            return label
    return (days_csv or "").replace(",", ", ")


class Doctor(BaseModel):
    def validate(self, data, doctor_id=None):
        name = (data.get("full_name") or "").strip()
        if name.lower().startswith("dr."):
            name = name[3:].strip()
        error = first_error(
            validate_name(name, "Doctor name"),
            validate_not_empty(data.get("specialization"), "Specialization"),
            validate_not_empty(data.get("qualification"), "Qualification"),
            validate_phone(data.get("mobile")),
            validate_email(data.get("email")),
            validate_time(data.get("available_from"), "Available from"),
            validate_time(data.get("available_to"), "Available to"),
            validate_number(data.get("consultation_fee"), "Consultation fee", max_value=100000),
            validate_integer(data.get("experience_years"), "Experience (years)", max_value=60),
            validate_choice(data.get("status"), DOCTOR_STATUSES, "Status"),
        )
        if error:
            raise ValidationError(error)
        if data["available_from"] >= data["available_to"]:
            raise ValidationError("'Available to' time must be later than 'Available from' time.")
        if not data.get("available_days"):
            raise ValidationError("Please select the doctor's available days.")
        duplicate = self.db.fetch_one(
            "SELECT doctor_id FROM doctors WHERE email = ? COLLATE NOCASE AND doctor_id <> ?",
            (data["email"].strip(), doctor_id or ""))
        if duplicate:
            raise ValidationError(f"This email is already used by {duplicate['doctor_id']}.")

    @staticmethod
    def _clean(data):
        values = {key: str(data.get(key, "")).strip() for key in FIELDS}
        if not values["full_name"].lower().startswith("dr."):
            values["full_name"] = "Dr. " + values["full_name"]
        values["consultation_fee"] = round(float(values["consultation_fee"]), 2)
        values["experience_years"] = int(values["experience_years"])
        values["email"] = values["email"].lower()
        return values

    def add(self, data, is_demo=0):
        self.validate(data)
        values = self._clean(data)
        with self.db.transaction():
            doctor_id = self.next_id("doctors", "doctor_id", ID_PREFIX, 4)
            self.db.execute(
                f"INSERT INTO doctors (doctor_id, {', '.join(FIELDS)}, is_demo) "
                f"VALUES (?, {', '.join('?' for _ in FIELDS)}, ?)",
                (doctor_id, *[values[k] for k in FIELDS], is_demo))
            if not is_demo:
                self.log("Doctors", "Doctor added", f"{doctor_id} - {values['full_name']}")
        return doctor_id

    def update(self, doctor_id, data):
        if not self.get_by_id(doctor_id):
            raise ValidationError("The selected doctor no longer exists.")
        self.validate(data, doctor_id)
        values = self._clean(data)
        assignments = ", ".join(f"{key} = ?" for key in FIELDS)
        with self.db.transaction():
            self.db.execute(
                f"UPDATE doctors SET {assignments}, updated_at = ? WHERE doctor_id = ?",
                (*[values[k] for k in FIELDS], self.now(), doctor_id))
            self.log("Doctors", "Doctor updated", f"{doctor_id} - {values['full_name']}")

    def set_status(self, doctor_id, status):
        if status not in DOCTOR_STATUSES:
            raise ValidationError("Invalid status.")
        self.db.execute("UPDATE doctors SET status = ?, updated_at = ? WHERE doctor_id = ?",
                        (status, self.now(), doctor_id))
        self.log("Doctors", f"Doctor marked {status}", doctor_id)

    def delete(self, doctor_id):
        """Doctors with appointments or invoices are never deleted (their
        history must stay correct). The user is advised to mark them
        Inactive instead."""
        doctor = self.get_by_id(doctor_id)
        if not doctor:
            raise ValidationError("The selected doctor no longer exists.")
        linked = self.db.scalar(
            "SELECT (SELECT COUNT(*) FROM appointments WHERE doctor_id = ?) + "
            "(SELECT COUNT(*) FROM bills WHERE doctor_id = ?)", (doctor_id, doctor_id))
        if linked:
            raise ValidationError(
                f"{doctor['full_name']} is linked to {linked} appointment/invoice record(s) and "
                "cannot be deleted. Mark the doctor as 'Inactive' instead.")
        with self.db.transaction():
            self.db.execute("DELETE FROM doctors WHERE doctor_id = ?", (doctor_id,))
            self.log("Doctors", "Doctor deleted", f"{doctor_id} - {doctor['full_name']}")

    # ------------------------------------------------------------------
    def get_by_id(self, doctor_id):
        return self.db.fetch_one("SELECT * FROM doctors WHERE doctor_id = ?", (doctor_id,))

    def search(self, keyword="", specialization="All", status="All"):
        conditions, params = [], []
        if keyword.strip():
            like = f"%{keyword.strip()}%"
            conditions.append("(full_name LIKE ? OR doctor_id LIKE ? OR specialization LIKE ? "
                              "OR email LIKE ?)")
            params += [like, like, like, like]
        if specialization != "All":
            conditions.append("specialization = ?")
            params.append(specialization)
        if status != "All":
            conditions.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return self.db.fetch_all(f"SELECT * FROM doctors {where} ORDER BY doctor_id", tuple(params))

    def get_all(self):
        return self.search()

    def get_specializations(self):
        return [r["specialization"] for r in self.db.fetch_all(
            "SELECT DISTINCT specialization FROM doctors ORDER BY specialization")]

    def list_for_selection(self, active_only=True):
        query = "SELECT doctor_id, full_name, specialization, consultation_fee FROM doctors"
        if active_only:
            query += " WHERE status = 'Active'"
        rows = self.db.fetch_all(query + " ORDER BY full_name")
        return [(r["doctor_id"], f"{r['doctor_id']}  |  {r['full_name']}  |  {r['specialization']}")
                for r in rows]

    def count(self, active_only=False):
        query = "SELECT COUNT(*) FROM doctors"
        if active_only:
            query += " WHERE status = 'Active'"
        return self.db.scalar(query)
