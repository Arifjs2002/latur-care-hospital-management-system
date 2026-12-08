"""
reports.py
----------
Builds every report from the live database.

Each report returns a ReportResult with:
  columns  - column headings
  formats  - how to display each column ('text', 'int', 'inr', 'date', 'time')
  rows     - raw values (numbers stay numbers, so CSV exports are clean)
  summary  - list of (label, value) shown above the table / in the PDF
  chart    - optional {'type': 'bar' | 'pie', 'title', 'labels', 'values'}
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from models.appointment import Appointment
from models.base import BaseModel
from models.bill import Bill
from models.doctor import Doctor, days_to_label
from models.medicine import Medicine, stock_status
from utils.formatters import calculate_age, format_date, format_inr, format_time

REPORT_TYPES = [
    "Patient Report",
    "Doctor Report",
    "Appointment Report",
    "Revenue Report",
    "Billing Report",
    "Medicine Inventory Report",
]


@dataclass
class ReportResult:
    title: str
    columns: list
    formats: list
    rows: list
    summary: list = field(default_factory=list)
    chart: dict = None
    period: str = ""

    def display_rows(self):
        return [[format_value(v, f) for v, f in zip(row, self.formats)] for row in self.rows]


def format_value(value, fmt):
    if value is None:
        return ""
    if fmt == "inr":
        return format_inr(value)
    if fmt == "date":
        return format_date(value)
    if fmt == "time":
        return format_time(value)
    if fmt == "int":
        return f"{int(value):,}"
    return str(value)


def period_label(date_from, date_to):
    if date_from and date_to:
        return f"{format_date(date_from)} to {format_date(date_to)}"
    if date_from:
        return f"From {format_date(date_from)}"
    if date_to:
        return f"Up to {format_date(date_to)}"
    return "All records"


class ReportService(BaseModel):
    def generate(self, report_type, date_from=None, date_to=None):
        builders = {
            "Patient Report": self.patient_report,
            "Doctor Report": self.doctor_report,
            "Appointment Report": self.appointment_report,
            "Revenue Report": self.revenue_report,
            "Billing Report": self.billing_report,
            "Medicine Inventory Report": self.inventory_report,
        }
        if report_type not in builders:
            raise ValueError(f"Unknown report: {report_type}")
        result = builders[report_type](date_from, date_to)
        if not result.period:
            result.period = period_label(date_from, date_to)
        return result

    # ------------------------------------------------------------------
    def patient_report(self, date_from, date_to):
        conditions, params = [], []
        if date_from:
            conditions.append("p.registration_date >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("p.registration_date <= ?")
            params.append(date_to)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        rows = self.db.fetch_all(
            "SELECT p.*, (SELECT COUNT(*) FROM appointments a WHERE a.patient_id = p.patient_id) AS visits "
            f"FROM patients p {where} ORDER BY p.patient_id", tuple(params))
        data = [[r["patient_id"], r["full_name"], calculate_age(r["date_of_birth"]), r["gender"],
                 r["blood_group"], r["city"], r["mobile"], r["registration_date"], r["visits"]]
                for r in rows]
        genders = Counter(r["gender"] for r in rows)
        cities = Counter(r["city"] or "Unknown" for r in rows)
        top_cities = cities.most_common(8)
        return ReportResult(
            "Patient Report",
            ["Patient ID", "Name", "Age", "Gender", "Blood Group", "City", "Mobile", "Registered", "Visits"],
            ["text", "text", "int", "text", "text", "text", "text", "date", "int"],
            data,
            [("Patients", len(rows)), ("Male", genders.get("Male", 0)),
             ("Female", genders.get("Female", 0)), ("Other", genders.get("Other", 0))],
            {"type": "bar", "title": "Patients by City / Taluka",
             "labels": [c for c, _ in top_cities], "values": [n for _, n in top_cities]} if rows else None,
        )

    def doctor_report(self, date_from, date_to):
        appt_filter, bill_filter, params_a, params_b = "", "", [], []
        if date_from:
            appt_filter += " AND a.appointment_date >= ?"
            bill_filter += " AND b.invoice_date >= ?"
            params_a.append(date_from)
            params_b.append(date_from)
        if date_to:
            appt_filter += " AND a.appointment_date <= ?"
            bill_filter += " AND b.invoice_date <= ?"
            params_a.append(date_to)
            params_b.append(date_to)
        doctors = Doctor().get_all()
        data = []
        for d in doctors:
            total = self.db.scalar(
                f"SELECT COUNT(*) FROM appointments a WHERE a.doctor_id = ?{appt_filter}",
                (d["doctor_id"], *params_a))
            completed = self.db.scalar(
                f"SELECT COUNT(*) FROM appointments a WHERE a.doctor_id = ? AND a.status = 'Completed'"
                f"{appt_filter}", (d["doctor_id"], *params_a))
            revenue = self.db.scalar(
                f"SELECT SUM(total_amount) FROM bills b WHERE b.doctor_id = ? AND b.payment_status = 'Paid'"
                f"{bill_filter}", (d["doctor_id"], *params_b), default=0.0)
            data.append([d["doctor_id"], d["full_name"], d["specialization"], d["qualification"],
                         days_to_label(d["available_days"]), d["consultation_fee"], d["status"],
                         total, completed, revenue])
        active = sum(1 for d in doctors if d["status"] == "Active")
        return ReportResult(
            "Doctor Report",
            ["Doctor ID", "Name", "Specialization", "Qualification", "Availability", "Fee",
             "Status", "Appointments", "Completed", "Revenue"],
            ["text", "text", "text", "text", "text", "inr", "text", "int", "int", "inr"],
            data,
            [("Doctors", len(doctors)), ("Active", active), ("Inactive", len(doctors) - active),
             ("Appointments", sum(r[7] for r in data))],
            {"type": "bar", "title": "Appointments per Doctor",
             "labels": [r[1].replace("Dr. ", "") for r in data], "values": [r[7] for r in data]}
            if data else None,
        )

    def appointment_report(self, date_from, date_to):
        rows = Appointment().search(date_from=date_from, date_to=date_to)
        data = [[r["appointment_id"], r["appointment_date"], r["appointment_time"], r["patient_name"],
                 r["doctor_name"], r["reason"], r["status"]] for r in rows]
        statuses = Counter(r["status"] for r in rows)
        order = ["Pending", "Confirmed", "Completed", "Cancelled"]
        return ReportResult(
            "Appointment Report",
            ["Appointment ID", "Date", "Time", "Patient", "Doctor", "Reason", "Status"],
            ["text", "date", "time", "text", "text", "text", "text"],
            data,
            [("Total", len(rows))] + [(s, statuses.get(s, 0)) for s in order],
            {"type": "pie", "title": "Appointments by Status",
             "labels": [s for s in order if statuses.get(s)],
             "values": [statuses[s] for s in order if statuses.get(s)]} if rows else None,
        )

    def revenue_report(self, date_from, date_to):
        conditions, params = [], []
        if date_from:
            conditions.append("invoice_date >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("invoice_date <= ?")
            params.append(date_to)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        rows = self.db.fetch_all(
            "SELECT strftime('%Y-%m', invoice_date) AS ym, COUNT(*) AS invoices, "
            "SUM(total_amount) AS billed, "
            "SUM(CASE WHEN payment_status = 'Paid' THEN total_amount ELSE 0 END) AS collected, "
            "SUM(CASE WHEN payment_status = 'Unpaid' THEN total_amount ELSE 0 END) AS outstanding, "
            "SUM(discount) AS discount "
            f"FROM bills {where} GROUP BY ym ORDER BY ym", tuple(params))
        data = []
        for r in rows:
            year, month = map(int, r["ym"].split("-"))
            data.append([date(year, month, 1).strftime("%B %Y"), r["invoices"], round(r["billed"], 2),
                         round(r["collected"], 2), round(r["outstanding"], 2), round(r["discount"], 2)])
        bill = Bill()
        return ReportResult(
            "Revenue Report",
            ["Month", "Invoices", "Billed", "Collected", "Outstanding", "Discount Given"],
            ["text", "int", "inr", "inr", "inr", "inr"],
            data,
            [("Collected", format_inr(bill.total_revenue(date_from, date_to))),
             ("Outstanding", format_inr(bill.outstanding(date_from, date_to))),
             ("Invoices", sum(r[1] for r in data))],
            {"type": "bar", "title": "Revenue Collected per Month (₹)",
             "labels": [r[0][:3] + " " + r[0][-2:] for r in data], "values": [r[3] for r in data]}
            if data else None,
        )

    def billing_report(self, date_from, date_to):
        rows = Bill().search(date_from=date_from, date_to=date_to)
        data = [[r["invoice_no"], r["invoice_date"], r["patient_name"], r["doctor_name"] or "-",
                 r["consultation_charges"], r["medicine_charges"], r["service_charges"], r["discount"],
                 r["total_amount"], r["payment_status"], r["payment_method"] or "-"] for r in rows]
        methods = Counter(r["payment_method"] for r in rows if r["payment_status"] == "Paid")
        billed = sum(r["total_amount"] for r in rows)
        paid = sum(r["total_amount"] for r in rows if r["payment_status"] == "Paid")
        return ReportResult(
            "Billing Report",
            ["Invoice No", "Date", "Patient", "Doctor", "Consultation", "Medicines", "Services",
             "Discount", "Total", "Status", "Method"],
            ["text", "date", "text", "text", "inr", "inr", "inr", "inr", "inr", "text", "text"],
            data,
            [("Invoices", len(rows)), ("Billed", format_inr(billed)), ("Collected", format_inr(paid)),
             ("Outstanding", format_inr(billed - paid))],
            {"type": "pie", "title": "Paid Invoices by Payment Method",
             "labels": list(methods.keys()), "values": list(methods.values())} if methods else None,
        )

    def inventory_report(self, date_from=None, date_to=None):
        medicine = Medicine()
        rows = medicine.get_all()
        today = date.today()
        data = []
        for r in rows:
            data.append([r["medicine_id"], r["name"], r["category"], r["batch_number"], r["quantity"],
                         r["reorder_level"], r["unit_price"], round(r["quantity"] * r["unit_price"], 2),
                         r["expiry_date"], r["supplier_name"], stock_status(r, today)])
        statuses = Counter(row[-1] for row in data)
        order = ["In Stock", "Low Stock", "Out of Stock", "Expiring Soon", "Expired"]
        return ReportResult(
            "Medicine Inventory Report",
            ["Medicine ID", "Name", "Category", "Batch", "Quantity", "Re-order", "Unit Price",
             "Stock Value", "Expiry", "Supplier", "Status"],
            ["text", "text", "text", "text", "int", "int", "inr", "inr", "date", "text", "text"],
            data,
            [("Batches", len(rows)), ("Usable value", format_inr(medicine.inventory_value())),
             ("Low stock", len(medicine.get_low_stock())), ("Expired", len(medicine.get_expired()))],
            {"type": "bar", "title": "Medicine Batches by Stock Status",
             "labels": [s for s in order if statuses.get(s)],
             "values": [statuses[s] for s in order if statuses.get(s)]} if data else None,
            period=f"Stock position as on {format_date(today.isoformat())} (date filter not applicable)",
        )

