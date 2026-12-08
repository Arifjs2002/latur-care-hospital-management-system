"""
patient.py
----------
Patient records: validation, CRUD, search/filter and history.
IDs look like LC-PAT-0001.
"""

from models.base import BaseModel, ValidationError
from utils.formatters import today_iso
from utils.validators import (
    first_error, validate_blood_group, validate_date_of_birth, validate_gender,
    validate_name, validate_not_empty, validate_optional_phone, validate_phone,
)

ID_PREFIX = "LC-PAT-"

FIELDS = [
    "full_name", "date_of_birth", "gender", "blood_group", "mobile", "address",
    "city", "emergency_contact_name", "emergency_contact_phone", "medical_history",
    "photo_path",
]


class Patient(BaseModel):
    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def validate(self, data, patient_id=None):
        error = first_error(
            validate_name(data.get("full_name"), "Full name"),
            validate_date_of_birth(data.get("date_of_birth")),
            validate_gender(data.get("gender")),
            validate_blood_group(data.get("blood_group")),
            validate_phone(data.get("mobile")),
            validate_not_empty(data.get("address"), "Address"),
            validate_not_empty(data.get("city"), "City / Taluka"),
            validate_optional_phone(data.get("emergency_contact_phone"), "Emergency contact number"),
        )
        if error:
            raise ValidationError(error)
        if data.get("emergency_contact_phone") and \
                data["emergency_contact_phone"].strip() == data["mobile"].strip():
            raise ValidationError("Emergency contact number should be different from the patient's mobile.")

        duplicate = self.db.fetch_one(
            "SELECT patient_id FROM patients WHERE full_name = ? COLLATE NOCASE AND mobile = ? "
            "AND patient_id <> ?",
            (data["full_name"].strip(), data["mobile"].strip(), patient_id or ""),
        )
        if duplicate:
            raise ValidationError(
                f"A patient with this name and mobile number already exists ({duplicate['patient_id']}).")

    @staticmethod
    def _clean(data):
        return {key: (data.get(key) or "").strip() or None for key in FIELDS}

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def add(self, data, is_demo=0, registration_date=None):
        self.validate(data)
        values = self._clean(data)
        with self.db.transaction():
            patient_id = self.next_id("patients", "patient_id", ID_PREFIX, 4)
            self.db.execute(
                f"INSERT INTO patients (patient_id, {', '.join(FIELDS)}, registration_date, is_demo) "
                f"VALUES (?, {', '.join('?' for _ in FIELDS)}, ?, ?)",
                (patient_id, *[values[k] for k in FIELDS], registration_date or today_iso(), is_demo),
            )
            if not is_demo:
                self.log("Patients", "Patient registered", f"{patient_id} - {values['full_name']}")
        return patient_id

    def update(self, patient_id, data):
        if not self.get_by_id(patient_id):
            raise ValidationError("The selected patient no longer exists.")
        self.validate(data, patient_id)
        values = self._clean(data)
        assignments = ", ".join(f"{key} = ?" for key in FIELDS)
        with self.db.transaction():
            self.db.execute(
                f"UPDATE patients SET {assignments}, updated_at = ? WHERE patient_id = ?",
                (*[values[k] for k in FIELDS], self.now(), patient_id),
            )
            self.log("Patients", "Patient updated", f"{patient_id} - {values['full_name']}")

    def dependency_counts(self, patient_id):
        return {
            "appointments": self.db.scalar(
                "SELECT COUNT(*) FROM appointments WHERE patient_id = ?", (patient_id,)),
            "invoices": self.db.scalar(
                "SELECT COUNT(*) FROM bills WHERE patient_id = ?", (patient_id,)),
        }

    def delete(self, patient_id, include_history=False):
        """Delete a patient. If the patient has appointments/invoices the
        caller must explicitly pass include_history=True (after asking the
        user); everything is then removed in ONE transaction."""
        patient = self.get_by_id(patient_id)
        if not patient:
            raise ValidationError("The selected patient no longer exists.")
        counts = self.dependency_counts(patient_id)
        if (counts["appointments"] or counts["invoices"]) and not include_history:
            raise ValidationError(
                f"{patient['full_name']} has {counts['appointments']} appointment(s) and "
                f"{counts['invoices']} invoice(s). Delete the history as well to continue.")
        with self.db.transaction():
            # bill_items are removed automatically (ON DELETE CASCADE)
            self.db.execute("DELETE FROM bills WHERE patient_id = ?", (patient_id,))
            self.db.execute("DELETE FROM appointments WHERE patient_id = ?", (patient_id,))
            self.db.execute("DELETE FROM patients WHERE patient_id = ?", (patient_id,))
            self.log("Patients", "Patient deleted", f"{patient_id} - {patient['full_name']}")

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def get_by_id(self, patient_id):
        return self.db.fetch_one("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))

    def search(self, keyword="", gender="All", blood_group="All", city="All"):
        """Search + filters. Each filter adds a WHERE condition and a parameter."""
        conditions, params = [], []
        if keyword.strip():
            like = f"%{keyword.strip()}%"
            conditions.append("(full_name LIKE ? OR patient_id LIKE ? OR mobile LIKE ?)")
            params += [like, like, like]
        if gender != "All":
            conditions.append("gender = ?")
            params.append(gender)
        if blood_group != "All":
            conditions.append("blood_group = ?")
            params.append(blood_group)
        if city != "All":
            conditions.append("city = ?")
            params.append(city)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return self.db.fetch_all(
            f"SELECT * FROM patients {where} ORDER BY patient_id DESC", tuple(params))

    def get_all(self):
        return self.search()

    def get_cities(self):
        rows = self.db.fetch_all(
            "SELECT DISTINCT city FROM patients WHERE city IS NOT NULL ORDER BY city")
        return [row["city"] for row in rows]

    def list_for_selection(self):
        """[(patient_id, 'LC-PAT-0001 - Name')] for drop-down lists."""
        rows = self.db.fetch_all(
            "SELECT patient_id, full_name, mobile FROM patients ORDER BY full_name")
        return [(r["patient_id"], f"{r['patient_id']}  |  {r['full_name']}  |  {r['mobile']}")
                for r in rows]

    def get_history(self, patient_id):
        appointments = self.db.fetch_all(
            "SELECT a.*, d.full_name AS doctor_name, d.specialization FROM appointments a "
            "JOIN doctors d ON d.doctor_id = a.doctor_id WHERE a.patient_id = ? "
            "ORDER BY a.appointment_date DESC, a.appointment_time DESC",
            (patient_id,))
        invoices = self.db.fetch_all(
            "SELECT * FROM bills WHERE patient_id = ? ORDER BY invoice_date DESC", (patient_id,))
        return appointments, invoices

    def count(self):
        return self.db.scalar("SELECT COUNT(*) FROM patients")
