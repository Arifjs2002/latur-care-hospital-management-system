"""
test_backend.py
---------------
Automated tests for the database, business rules, reports and file output.
They run against a TEMPORARY database, so the real data/ folder is never
touched.

    python -m unittest discover -s tests -v        (from the project folder)
"""

import builtins
import csv
import importlib
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TEMP = tempfile.mkdtemp(prefix="latur_care_test_")
os.environ["LATUR_CARE_DATA_DIR"] = os.path.join(TEMP, "data")
os.environ["LATUR_CARE_BACKUP_DIR"] = os.path.join(TEMP, "backups")
os.environ["LATUR_CARE_REPORTS_DIR"] = os.path.join(TEMP, "reports")

import config  # noqa: E402
from database import migrations  # noqa: E402
from database.db import Database, DatabaseError  # noqa: E402
from database.seed_data import clear_demo_data, has_demo_data  # noqa: E402
from models.appointment import WEEKDAY_NAMES, Appointment  # noqa: E402
from models.base import ValidationError  # noqa: E402
from models.bill import Bill, calculate_totals  # noqa: E402
from models.doctor import Doctor  # noqa: E402
from models.medicine import Medicine  # noqa: E402
from models.patient import Patient  # noqa: E402
from models.reports import REPORT_TYPES, ReportService  # noqa: E402
from models.settings import Settings  # noqa: E402
from models.user import User  # noqa: E402
from utils.formatters import calculate_age, format_inr  # noqa: E402
from utils.helpers import create_backup, export_csv, restore_backup  # noqa: E402
from utils.pdf_generator import amount_in_words, generate_invoice_pdf, generate_report_pdf  # noqa: E402
from utils.security import hash_password, verify_password  # noqa: E402


def patient_data(**overrides):
    data = {"full_name": "Test Patient", "date_of_birth": "1995-05-20", "gender": "Female",
            "blood_group": "O+", "mobile": "9000077001", "address": "Test Lane, Latur", "city": "Latur",
            "emergency_contact_name": "Test Contact", "emergency_contact_phone": "9000077002",
            "medical_history": "None"}
    data.update(overrides)
    return data


def doctor_data(**overrides):
    data = {"full_name": "Test Doctor", "specialization": "General Medicine", "qualification": "MBBS",
            "mobile": "9000077100", "email": "test.doctor@laturcare.example",
            "available_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun", "available_from": "09:00",
            "available_to": "17:00", "consultation_fee": "500", "experience_years": "5", "status": "Active"}
    data.update(overrides)
    return data


def medicine_data(**overrides):
    today = date.today()
    data = {"name": "Test Medicine 10 mg", "category": "Tablet", "manufacturer": "Test Labs",
            "batch_number": "TB001", "unit_price": "5", "manufacturing_date": (today - timedelta(days=30)).isoformat(),
            "expiry_date": (today + timedelta(days=365)).isoformat(), "supplier_name": "Test Supplier",
            "supplier_contact": "9000077200", "reorder_level": "10", "quantity": "50"}
    data.update(overrides)
    return data


def future_day(days_ahead=2):
    return (date.today() + timedelta(days=days_ahead)).isoformat()


class LaturCareTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = Database()

    @staticmethod
    def letters(number):
        """Names may contain only letters, so 123 -> 'Bcd'."""
        return "".join(chr(ord("a") + int(d)) for d in str(number)).capitalize()

    def make_patient(self, suffix):
        return Patient().add(patient_data(full_name=f"Test Patient {self.letters(suffix)}",
                                          mobile=f"90000{suffix:05d}"))

    def make_doctor(self, suffix, **overrides):
        return Doctor().add(doctor_data(full_name=f"Test Doctor {self.letters(suffix)}",
                                        mobile=f"91000{suffix:05d}",
                                        email=f"doctor{suffix}@laturcare.example", **overrides))


# ----------------------------------------------------------------------
class T01DatabaseInitialisation(LaturCareTestCase):
    def test_tables_version_and_foreign_keys(self):
        tables = {r[0] for r in self.db.fetch_all("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ("users", "patients", "doctors", "appointments", "medicines", "bills", "bill_items",
                      "stock_transactions", "activity_log", "app_settings"):
            self.assertIn(table, tables)
        self.assertEqual(migrations.get_version(self.db.connection), migrations.LATEST_VERSION)
        self.assertEqual(self.db.scalar("PRAGMA foreign_keys"), 1)

    def test_admin_and_demo_data_created(self):
        self.assertEqual(User().count(), 1)
        self.assertGreaterEqual(Patient().count(), 40)
        self.assertGreaterEqual(Doctor().count(), 10)
        self.assertGreater(self.db.scalar("SELECT COUNT(*) FROM appointments"), 50)
        self.assertGreater(self.db.scalar("SELECT COUNT(*) FROM bills"), 30)
        self.assertGreater(Appointment().count_on(date.today().isoformat()), 0,
                           "demo data must contain appointments for today")
        self.assertTrue(has_demo_data(self.db))

    def test_dashboard_values_come_from_database(self):
        revenue = self.db.scalar("SELECT SUM(total_amount) FROM bills WHERE payment_status='Paid'")
        self.assertAlmostEqual(Bill().total_revenue(), round(revenue, 2), places=2)
        monthly = Bill().monthly_revenue(6)
        self.assertEqual(len(monthly), 6)
        self.assertGreater(sum(v for _, v in monthly), 0)


class T02Authentication(LaturCareTestCase):
    def test_password_is_hashed_not_plain(self):
        stored = self.db.scalar("SELECT password_hash FROM users WHERE username='admin'")
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))
        self.assertNotIn(config.DEMO_PASSWORD, stored)
        self.assertNotEqual(hash_password("abc12345"), hash_password("abc12345"), "salt must differ")
        self.assertTrue(verify_password("abc12345", hash_password("abc12345")))

    def test_login_success_and_failure(self):
        user = User()
        self.assertEqual(user.authenticate("admin", config.DEMO_PASSWORD)["username"], "admin")
        with self.assertRaises(ValidationError):
            user.authenticate("admin", "wrong")
        with self.assertRaises(ValidationError):
            user.authenticate("", "")
        with self.assertRaises(ValidationError):
            user.authenticate("nobody", "whatever1")

    def test_lockout_after_five_failures(self):
        user = User()
        user.create("locktest", "Lock1234", "Lock Test")
        for _ in range(5):
            with self.assertRaises(ValidationError):
                user.authenticate("locktest", "bad")
        with self.assertRaisesRegex(ValidationError, "wait|locked"):
            user.authenticate("locktest", "Lock1234")
        User._locked_until.clear()
        self.assertTrue(user.authenticate("locktest", "Lock1234"))

    def test_change_password_rules(self):
        user = User()
        user.create("pwtest", "First123", "Password Test")
        with self.assertRaisesRegex(ValidationError, "incorrect"):
            user.change_password("pwtest", "wrong", "Second123", "Second123")
        with self.assertRaisesRegex(ValidationError, "do not match"):
            user.change_password("pwtest", "First123", "Second123", "Second124")
        with self.assertRaisesRegex(ValidationError, "at least 8"):
            user.change_password("pwtest", "First123", "abc", "abc")
        user.change_password("pwtest", "First123", "Second123", "Second123")
        self.assertTrue(user.authenticate("pwtest", "Second123"))


class T03Patients(LaturCareTestCase):
    def test_crud_and_id_format(self):
        model = Patient()
        patient_id = model.add(patient_data(full_name="Crud Patient", mobile="9000070001"))
        self.assertRegex(patient_id, r"^LC-PAT-\d{4}$")
        model.update(patient_id, patient_data(full_name="Crud Patient Updated", mobile="9000070001",
                                              city="Udgir"))
        row = model.get_by_id(patient_id)
        self.assertEqual(row["full_name"], "Crud Patient Updated")
        self.assertEqual(row["city"], "Udgir")
        model.delete(patient_id)
        self.assertIsNone(model.get_by_id(patient_id))

    def test_ids_never_reused_after_delete(self):
        model = Patient()
        first = model.add(patient_data(full_name="Reuse One", mobile="9000070011"))
        model.delete(first)
        second = model.add(patient_data(full_name="Reuse Two", mobile="9000070012"))
        self.assertNotEqual(first, second)
        self.assertGreater(int(second[-4:]), int(first[-4:]))

    def test_validation_and_duplicates(self):
        model = Patient()
        for bad in (dict(mobile="12345"), dict(full_name="A"), dict(full_name="R2D2"),
                    dict(date_of_birth="2999-01-01"), dict(date_of_birth="20-05-1995"), dict(gender="X"),
                    dict(blood_group="Z+"), dict(address=""), dict(emergency_contact_phone="123")):
            data = patient_data(full_name="Valid Person", mobile="9000070021")
            data.update(bad)
            with self.assertRaises(ValidationError, msg=str(bad)):
                model.add(data)
        model.add(patient_data(full_name="Duplicate Person", mobile="9000070031"))
        with self.assertRaisesRegex(ValidationError, "already exists"):
            model.add(patient_data(full_name="duplicate person", mobile="9000070031"))

    def test_search_and_filters(self):
        model = Patient()
        model.add(patient_data(full_name="Searchable Kumar", mobile="9000070041", gender="Male",
                               blood_group="AB-", city="Chakur"))
        self.assertTrue(any(r["full_name"] == "Searchable Kumar" for r in model.search("Searchable")))
        rows = model.search("", gender="Male", blood_group="AB-", city="Chakur")
        self.assertTrue(rows and all(r["gender"] == "Male" and r["blood_group"] == "AB-" for r in rows))
        self.assertEqual(model.search("zzz-no-such-patient"), [])

    def test_delete_safeguard_with_history(self):
        model = Patient()
        patient_id = model.add(patient_data(full_name="History Holder", mobile="9000070051"))
        doctor_id = self.make_doctor(51)
        Appointment().add({"patient_id": patient_id, "doctor_id": doctor_id, "appointment_date": future_day(3),
                           "appointment_time": "10:00", "reason": "Check-up", "status": "Pending"})
        with self.assertRaisesRegex(ValidationError, "history"):
            model.delete(patient_id)
        self.assertIsNotNone(model.get_by_id(patient_id))
        model.delete(patient_id, include_history=True)
        self.assertIsNone(model.get_by_id(patient_id))
        self.assertEqual(self.db.scalar("SELECT COUNT(*) FROM appointments WHERE patient_id=?", (patient_id,)), 0)

    def test_photo_is_copied_with_relative_path(self):
        from PIL import Image
        from views.patient_view import PatientView
        source = os.path.join(TEMP, "photo source.png")
        Image.new("RGB", (40, 40), "teal").save(source)
        values = PatientView._store_photo({"photo_path": source, "full_name": "Photo Person"})
        self.assertTrue(values["photo_path"].startswith("patient_photos/"))
        self.assertTrue(os.path.exists(os.path.join(config.DATA_DIR, values["photo_path"])))

    def test_age_calculation(self):
        self.assertEqual(calculate_age("2000-12-31", today=date(2026, 12, 30)), 25)
        self.assertEqual(calculate_age("2000-12-31", today=date(2026, 12, 31)), 26)


class T04Doctors(LaturCareTestCase):
    def test_crud_status_and_duplicate_email(self):
        model = Doctor()
        doctor_id = self.make_doctor(61)
        self.assertRegex(doctor_id, r"^LC-DOC-\d{4}$")
        self.assertTrue(model.get_by_id(doctor_id)["full_name"].startswith("Dr. "))
        with self.assertRaisesRegex(ValidationError, "email"):
            model.add(doctor_data(full_name="Other Doctor", email="doctor61@laturcare.example"))
        with self.assertRaises(ValidationError):
            model.add(doctor_data(full_name="Bad Hours", email="bad.hours@laturcare.example",
                                  available_from="17:00", available_to="09:00"))
        with self.assertRaises(ValidationError):
            model.add(doctor_data(full_name="Bad Fee", email="bad.fee@laturcare.example", consultation_fee="-5"))
        model.set_status(doctor_id, "Inactive")
        self.assertEqual(model.get_by_id(doctor_id)["status"], "Inactive")
        model.delete(doctor_id)   # no appointments -> allowed
        self.assertIsNone(model.get_by_id(doctor_id))

    def test_doctor_with_history_cannot_be_deleted(self):
        linked = self.db.scalar("SELECT doctor_id FROM appointments LIMIT 1")
        with self.assertRaisesRegex(ValidationError, "Inactive"):
            Doctor().delete(linked)


class T05Appointments(LaturCareTestCase):
    def setUp(self):
        self.patient_a = self.make_patient(80000 + self.id().__hash__() % 9000)
        self.patient_b = self.make_patient(90000 + self.id().__hash__() % 9000)
        self.doctor = self.make_doctor(70000 + self.id().__hash__() % 9000)
        self.day = future_day(4)
        self.model = Appointment()

    def booking(self, patient, time="11:00", **overrides):
        data = {"patient_id": patient, "doctor_id": self.doctor, "appointment_date": self.day,
                "appointment_time": time, "reason": "Fever", "status": "Pending"}
        data.update(overrides)
        return data

    def test_conflict_prevention(self):
        first = self.model.add(self.booking(self.patient_a))
        self.assertRegex(first, r"^LC-APT-\d{5}$")
        with self.assertRaisesRegex(ValidationError, "conflict"):
            self.model.add(self.booking(self.patient_b))
        self.assertNotIn("11:00", self.model.available_slots(self.doctor, self.day))
        # database-level protection (unique partial index)
        with self.assertRaises(DatabaseError):
            self.db.execute("INSERT INTO appointments (appointment_id, patient_id, doctor_id, appointment_date, "
                            "appointment_time, reason, status) VALUES ('LC-APT-99999', ?, ?, ?, '11:00', 'x', "
                            "'Pending')", (self.patient_b, self.doctor, self.day))
        # cancelling frees the slot
        self.model.set_status(first, "Cancelled")
        second = self.model.add(self.booking(self.patient_b))
        # re-opening the cancelled one would now clash
        with self.assertRaisesRegex(ValidationError, "conflict"):
            self.model.set_status(first, "Pending")
        self.assertTrue(second)

    def test_patient_double_booking_prevented(self):
        other_doctor = self.make_doctor(60000 + self.id().__hash__() % 9000)
        self.model.add(self.booking(self.patient_a, "12:00"))
        with self.assertRaisesRegex(ValidationError, "patient already has"):
            self.model.add(self.booking(self.patient_a, "12:00", doctor_id=other_doctor))

    def test_availability_rules(self):
        with self.assertRaisesRegex(ValidationError, "available only between"):
            self.model.add(self.booking(self.patient_a, "20:00"))
        with self.assertRaisesRegex(ValidationError, "past"):
            self.model.add(self.booking(self.patient_a, appointment_date=(date.today() - timedelta(days=1)).isoformat()))
        weekday_doctor = self.make_doctor(50000 + self.id().__hash__() % 9000, available_days="Mon,Wed,Fri")
        day = date.today() + timedelta(days=1)
        while WEEKDAY_NAMES[day.weekday()] in ("Mon", "Wed", "Fri"):
            day += timedelta(days=1)
        with self.assertRaisesRegex(ValidationError, "not available"):
            self.model.add(self.booking(self.patient_a, doctor_id=weekday_doctor, appointment_date=day.isoformat()))
        self.assertEqual(self.model.available_slots(weekday_doctor, day.isoformat()), [])
        Doctor().set_status(self.doctor, "Inactive")
        with self.assertRaisesRegex(ValidationError, "Inactive"):
            self.model.add(self.booking(self.patient_a, "13:00"))

    def test_status_rules_and_filters(self):
        appointment = self.model.add(self.booking(self.patient_a, "14:00"))
        with self.assertRaisesRegex(ValidationError, "future"):
            self.model.set_status(appointment, "Completed")
        self.model.set_status(appointment, "Confirmed")
        rows = self.model.search(status="Confirmed", doctor_id=self.doctor, date_from=self.day, date_to=self.day)
        self.assertEqual([r["appointment_id"] for r in rows], [appointment])
        self.model.delete(appointment)
        self.assertIsNone(self.model.get_by_id(appointment))


class T06Billing(LaturCareTestCase):
    def setUp(self):
        self.patient = self.make_patient(40000 + self.id().__hash__() % 9000)
        self.doctor = self.make_doctor(30000 + self.id().__hash__() % 9000)
        self.medicine = Medicine().add(medicine_data(name=f"Bill Med {self.id()[-12:]}",
                                                     batch_number=f"B{abs(hash(self.id())) % 99999}",
                                                     quantity="20", unit_price="12.50"))

    def invoice(self, **overrides):
        data = {"patient_id": self.patient, "doctor_id": self.doctor, "invoice_date": date.today().isoformat(),
                "consultation_charges": "500", "service_charges": "300", "service_description": "ECG",
                "discount": "100", "payment_status": "Paid", "payment_method": "UPI"}
        data.update(overrides)
        return data

    def test_calculation(self):
        totals = calculate_totals(500, 125, 300, 100)
        self.assertEqual(totals, {"subtotal": 925.0, "total": 825.0})
        self.assertEqual(calculate_totals("0.1", "0.2", 0, 0)["subtotal"], 0.3)

    def test_invoice_deducts_stock_and_records_history(self):
        invoice_no, total = Bill().create(self.invoice(), [{"medicine_id": self.medicine, "quantity": 4}])
        self.assertRegex(invoice_no, r"^LC-INV-\d{5}$")
        self.assertEqual(total, 500 + 4 * 12.5 + 300 - 100)
        self.assertEqual(Medicine().get_by_id(self.medicine)["quantity"], 16)
        history = Medicine().stock_history(self.medicine)
        self.assertEqual((history[0]["change_qty"], history[0]["reason"]), (-4, "Billing"))
        Bill().delete(invoice_no)
        self.assertEqual(Medicine().get_by_id(self.medicine)["quantity"], 20, "stock restored on delete")

    def test_invalid_invoices_rejected(self):
        bill = Bill()
        with self.assertRaisesRegex(ValidationError, "Discount cannot be more"):
            bill.create(self.invoice(discount="5000"))
        with self.assertRaisesRegex(ValidationError, "in stock"):
            bill.create(self.invoice(), [{"medicine_id": self.medicine, "quantity": 21}])
        with self.assertRaisesRegex(ValidationError, "payment method"):
            bill.create(self.invoice(payment_method=""))
        with self.assertRaisesRegex(ValidationError, "empty"):
            bill.create(self.invoice(consultation_charges="0", service_charges="0", discount="0"))
        with self.assertRaises(ValidationError):
            bill.create(self.invoice(consultation_charges="-1"))
        with self.assertRaisesRegex(ValidationError, "future"):
            bill.create(self.invoice(invoice_date=future_day(2)))

    def test_transaction_rolls_back_everything(self):
        bills_before = self.db.scalar("SELECT COUNT(*) FROM bills")
        second = Medicine().add(medicine_data(name=f"Rollback Med {self.id()[-10:]}", batch_number="RB1",
                                              quantity="10"))
        original = Medicine.adjust_stock
        calls = {"n": 0}

        def failing_adjust(model, medicine_id, change, reason, reference=None):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("simulated failure in the middle of saving")
            return original(model, medicine_id, change, reason, reference)

        with mock.patch.object(Medicine, "adjust_stock", failing_adjust):
            with self.assertRaises(RuntimeError):
                Bill().create(self.invoice(), [{"medicine_id": self.medicine, "quantity": 2},
                                               {"medicine_id": second, "quantity": 1}])
        self.assertEqual(self.db.scalar("SELECT COUNT(*) FROM bills"), bills_before)
        self.assertEqual(Medicine().get_by_id(self.medicine)["quantity"], 20)

    def test_mark_paid_and_filters(self):
        invoice_no, _ = Bill().create(self.invoice(payment_status="Unpaid", payment_method=None))
        self.assertIsNone(Bill().get_by_id(invoice_no)["payment_method"])
        rows = Bill().search(payment_status="Unpaid", date_from=date.today().isoformat())
        self.assertIn(invoice_no, [r["invoice_no"] for r in rows])
        Bill().mark_paid(invoice_no, "Cash")
        self.assertEqual(Bill().get_by_id(invoice_no)["payment_status"], "Paid")
        with self.assertRaises(ValidationError):
            Bill().mark_paid(invoice_no, "Cash")

    def test_invoice_pdf(self):
        invoice_no, _ = Bill().create(self.invoice(), [{"medicine_id": self.medicine, "quantity": 1}])
        bill = Bill().get_by_id(invoice_no)
        path = generate_invoice_pdf(bill, Bill().get_items(invoice_no), Settings().get_profile())
        with open(path, "rb") as pdf:
            self.assertEqual(pdf.read(5), b"%PDF-")
        self.assertGreater(os.path.getsize(path), 5000)

    def test_currency_formatting(self):
        self.assertEqual(format_inr(1234567.5), "₹12,34,567.50")
        self.assertEqual(format_inr(999), "₹999.00")
        self.assertEqual(format_inr(100000, 0), "₹1,00,000")
        self.assertEqual(amount_in_words(1250.5), "Rupees One Thousand Two Hundred Fifty and Fifty Paise Only")
        self.assertEqual(amount_in_words(2500000), "Rupees Twenty Five Lakh Only")


class T07Inventory(LaturCareTestCase):
    def test_stock_rules(self):
        model = Medicine()
        medicine_id = model.add(medicine_data(name="Stock Rule Med", batch_number="SR1", quantity="10"))
        self.assertRegex(medicine_id, r"^LC-MED-\d{4}$")
        self.assertEqual(model.adjust_stock(medicine_id, 5, "Purchase"), 15)
        with self.assertRaisesRegex(ValidationError, "Not enough stock"):
            model.adjust_stock(medicine_id, -16, "Issued")
        self.assertEqual(model.get_by_id(medicine_id)["quantity"], 15)
        with self.assertRaises(DatabaseError):   # database CHECK constraint as a second guard
            self.db.execute("UPDATE medicines SET quantity = -1 WHERE medicine_id = ?", (medicine_id,))

    def test_expiry_validation(self):
        model = Medicine()
        today = date.today()
        with self.assertRaisesRegex(ValidationError, "already expired"):
            model.add(medicine_data(name="Old Med", batch_number="OLD1",
                                    manufacturing_date=(today - timedelta(days=800)).isoformat(),
                                    expiry_date=(today - timedelta(days=1)).isoformat()))
        with self.assertRaisesRegex(ValidationError, "after the manufacturing"):
            model.add(medicine_data(name="Bad Dates", batch_number="BD1",
                                    manufacturing_date=(today - timedelta(days=10)).isoformat(),
                                    expiry_date=(today - timedelta(days=20)).isoformat()))
        with self.assertRaises(ValidationError):
            model.add(medicine_data(name="Neg Qty", batch_number="NQ1", quantity="-5"))
        expired = model.get_expired()
        self.assertTrue(expired)
        with self.assertRaisesRegex(ValidationError, "Expired stock cannot be added"):
            model.adjust_stock(expired[0]["medicine_id"], 5, "Purchase")

    def test_filters_and_alerts(self):
        model = Medicine()
        low = model.search(stock_filter="Low Stock")
        self.assertTrue(all(0 < r["quantity"] <= r["reorder_level"] for r in low))
        self.assertTrue(all(r["expiry_date"] <= date.today().isoformat() for r in model.search(stock_filter="Expired")))
        self.assertTrue(model.search("Paracetamol"))
        self.assertTrue(all(r["category"] == "Syrup" for r in model.search(category="Syrup")))
        self.assertGreater(len(model.get_low_stock()), 0)
        self.assertGreater(len(model.get_expiring_soon()), 0)


class T08ReportsAndExport(LaturCareTestCase):
    def test_every_report_generates_from_database(self):
        service = ReportService()
        for report in REPORT_TYPES:
            result = service.generate(report)
            self.assertTrue(result.rows, report)
            self.assertEqual(len(result.columns), len(result.rows[0]), report)
        revenue = service.generate("Revenue Report")
        self.assertAlmostEqual(sum(r[3] for r in revenue.rows), Bill().total_revenue(), places=1)

    def test_date_filtered_report(self):
        start = (date.today() - timedelta(days=30)).isoformat()
        result = ReportService().generate("Appointment Report", start, date.today().isoformat())
        self.assertTrue(all(start <= r[1] <= date.today().isoformat() for r in result.rows))

    def test_csv_and_pdf_export(self):
        result = ReportService().generate("Billing Report")
        csv_path = os.path.join(TEMP, "reports", "billing.csv")
        export_csv(csv_path, result.columns, result.rows)
        with open(csv_path, encoding="utf-8-sig") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], result.columns)
        self.assertEqual(len(rows) - 1, len(result.rows))
        pdf_path = generate_report_pdf(result, os.path.join(TEMP, "reports", "billing.pdf"),
                                       Settings().get_profile())
        with open(pdf_path, "rb") as pdf:
            self.assertEqual(pdf.read(5), b"%PDF-")


class T09BackupRestorePersistence(LaturCareTestCase):
    def test_backup_and_restore(self):
        backup = create_backup()
        self.assertTrue(os.path.exists(backup))
        before = Patient().count()
        Patient().add(patient_data(full_name="After Backup Person", mobile="9000071001"))
        self.assertEqual(Patient().count(), before + 1)
        safety = restore_backup(backup)
        self.assertTrue(os.path.exists(safety))
        self.assertEqual(Patient().count(), before, "restore must bring back the backed-up data")

    def test_restore_rejects_invalid_file(self):
        bad = os.path.join(TEMP, "not_a_db.db")
        with open(bad, "w") as handle:
            handle.write("hello")
        with self.assertRaises(ValueError):
            restore_backup(bad)
        other = os.path.join(TEMP, "other.db")
        sqlite3.connect(other).execute("CREATE TABLE x (y)").connection.close()
        with self.assertRaisesRegex(ValueError, "not a Latur Care"):
            restore_backup(other)

    def test_data_persists_after_reopen(self):
        patient_id = Patient().add(patient_data(full_name="Persistent Person", mobile="9000071101"))
        Database.reset_instance()
        Database()
        self.assertIsNotNone(Patient().get_by_id(patient_id))

    def test_clear_demo_data(self):
        backup = create_backup()
        counts = clear_demo_data(Database())
        self.assertGreater(counts["patients"], 0)
        self.assertFalse(has_demo_data(Database()))
        self.assertEqual(Database().scalar("SELECT COUNT(*) FROM patients WHERE is_demo=1"), 0)
        restore_backup(backup)
        self.assertTrue(has_demo_data(Database()))


class T10MigrationsPathsDependencies(unittest.TestCase):
    def test_migration_from_version_1_keeps_data(self):
        path = os.path.join(TEMP, "old_v1.db")
        connection = sqlite3.connect(path, isolation_level=None)
        connection.execute("BEGIN")
        migrations._migration_1(connection)
        connection.execute("PRAGMA user_version = 1")
        connection.execute("COMMIT")
        connection.execute("INSERT INTO users (username, password_hash, full_name) VALUES ('old', 'x', 'Old')")
        self.assertEqual(migrations.migrate(connection, path), 2)
        columns = [r[1] for r in connection.execute("PRAGMA table_info(users)")]
        self.assertIn("last_login", columns)
        self.assertEqual(connection.execute("SELECT full_name FROM users").fetchone()[0], "Old")
        self.assertTrue(any(name.startswith("pre_migration_v1") for name in os.listdir(config.BACKUP_DIR)))
        connection.close()

    def test_newer_database_is_refused(self):
        connection = sqlite3.connect(":memory:", isolation_level=None)
        connection.execute("PRAGMA user_version = 99")
        with self.assertRaises(RuntimeError):
            migrations.migrate(connection)

    def test_paths_are_relative_to_project(self):
        self.assertTrue(config.SCHEMA_PATH.startswith(ROOT))
        self.assertTrue(config.ASSETS_DIR.startswith(ROOT))
        for logo in (config.LOGO_FULL, config.LOGO_MARK, config.LOGO_WHITE, config.LOGO_ICO):
            self.assertTrue(os.path.exists(logo), logo)
        for folder in ("models", "views", "utils", "database", "controllers"):
            for name in os.listdir(os.path.join(ROOT, folder)):
                if name.endswith(".py"):
                    with open(os.path.join(ROOT, folder, name), encoding="utf-8") as handle:
                        text = handle.read()
                    self.assertNotRegex(text, r"[A-Z]:\\\\Users|/home/|/Users/", name)

    def test_missing_dependency_is_reported(self):
        main = importlib.import_module("main")
        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "reportlab":
                raise ImportError("simulated")
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", fake_import):
            problems = main.check_environment()
        self.assertIn("Missing library: reportlab", problems)
        self.assertEqual(main.check_environment(), [])


def tearDownModule():
    Database.reset_instance()
    shutil.rmtree(TEMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
