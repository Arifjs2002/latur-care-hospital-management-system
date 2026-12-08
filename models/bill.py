"""
bill.py
-------
Billing and invoices. Invoice numbers look like LC-INV-00001.

Billing calculation (also explained in the viva notes):

    medicine_charges = sum(quantity x unit price) of every medicine line
    subtotal         = consultation + medicine_charges + service charges
    total            = subtotal - discount          (discount <= subtotal)

Creating an invoice is ONE transaction: the invoice row, its medicine lines
and the stock deductions are saved together, or not at all.
"""

from datetime import date

from config import PAYMENT_METHODS, PAYMENT_STATUSES
from models.base import BaseModel, ValidationError
from models.medicine import Medicine
from utils.formatters import format_inr
from utils.validators import first_error, validate_choice, validate_date, validate_number

ID_PREFIX = "LC-INV-"

SELECT_JOINED = """
    SELECT b.*, p.full_name AS patient_name, p.mobile AS patient_mobile, p.gender,
           p.date_of_birth, p.address AS patient_address, p.city AS patient_city,
           d.full_name AS doctor_name, d.specialization, d.qualification
    FROM bills b
    JOIN patients p ON p.patient_id = b.patient_id
    LEFT JOIN doctors d ON d.doctor_id = b.doctor_id
"""


def calculate_totals(consultation, medicine_charges, service_charges, discount):
    """Pure calculation function (easy to unit-test)."""
    consultation = round(float(consultation or 0), 2)
    medicine_charges = round(float(medicine_charges or 0), 2)
    service_charges = round(float(service_charges or 0), 2)
    discount = round(float(discount or 0), 2)
    subtotal = round(consultation + medicine_charges + service_charges, 2)
    total = round(subtotal - discount, 2)
    return {"subtotal": subtotal, "total": total}


class Bill(BaseModel):
    def __init__(self):
        super().__init__()
        self.medicine_model = Medicine()

    # ------------------------------------------------------------------
    # Medicine lines
    # ------------------------------------------------------------------
    def build_items(self, raw_items, check_stock=True):
        """Merge duplicate medicines, look up current prices and check stock.
        raw_items: [{'medicine_id': ..., 'quantity': ...}, ...]"""
        merged = {}
        for item in raw_items or []:
            qty = int(item["quantity"])
            if qty <= 0:
                raise ValidationError("Medicine quantity must be at least 1.")
            merged[item["medicine_id"]] = merged.get(item["medicine_id"], 0) + qty
        lines = []
        for medicine_id, qty in merged.items():
            medicine = self.medicine_model.get_by_id(medicine_id)
            if not medicine:
                raise ValidationError(f"Medicine {medicine_id} was not found.")
            if check_stock:
                if medicine["expiry_date"] <= date.today().isoformat():
                    raise ValidationError(f"{medicine['name']} has expired and cannot be billed.")
                if qty > medicine["quantity"]:
                    raise ValidationError(
                        f"Only {medicine['quantity']} unit(s) of {medicine['name']} are in stock.")
            lines.append({
                "medicine_id": medicine_id,
                "description": f"{medicine['name']} (Batch {medicine['batch_number']})",
                "quantity": qty,
                "unit_price": medicine["unit_price"],
                "line_total": round(qty * medicine["unit_price"], 2),
            })
        return lines

    # ------------------------------------------------------------------
    # Create / update / delete
    # ------------------------------------------------------------------
    def validate(self, data, lines):
        error = first_error(
            validate_date(data.get("invoice_date"), "Invoice date"),
            validate_number(data.get("consultation_charges", 0), "Consultation charges", max_value=1000000),
            validate_number(data.get("service_charges", 0), "Service charges", max_value=1000000),
            validate_number(data.get("discount", 0), "Discount", max_value=1000000),
            validate_choice(data.get("payment_status"), PAYMENT_STATUSES, "Payment status"),
        )
        if error:
            raise ValidationError(error)
        if data["invoice_date"] > date.today().isoformat():
            raise ValidationError("Invoice date cannot be in the future.")
        if not self.db.fetch_one("SELECT 1 FROM patients WHERE patient_id = ?", (data.get("patient_id"),)):
            raise ValidationError("Please select a valid patient.")
        if not self.db.fetch_one("SELECT 1 FROM doctors WHERE doctor_id = ?", (data.get("doctor_id"),)):
            raise ValidationError("Please select the consulting doctor.")
        if data.get("appointment_id"):
            appointment = self.db.fetch_one(
                "SELECT patient_id FROM appointments WHERE appointment_id = ?", (data["appointment_id"],))
            if not appointment or appointment["patient_id"] != data["patient_id"]:
                raise ValidationError("The linked appointment does not belong to this patient.")
        if float(data.get("service_charges") or 0) > 0 and not (data.get("service_description") or "").strip():
            raise ValidationError("Please describe the additional services (e.g. Blood test, X-Ray).")
        if data["payment_status"] == "Paid":
            ok, msg = validate_choice(data.get("payment_method"), PAYMENT_METHODS, "Payment method")
            if not ok:
                raise ValidationError(msg)

        medicine_total = sum(line["line_total"] for line in lines)
        totals = calculate_totals(data.get("consultation_charges"), medicine_total,
                                  data.get("service_charges"), data.get("discount"))
        if totals["subtotal"] <= 0:
            raise ValidationError("The invoice is empty. Add consultation, medicine or service charges.")
        if float(data.get("discount") or 0) > totals["subtotal"]:
            raise ValidationError(
                f"Discount cannot be more than the subtotal ({format_inr(totals['subtotal'])}).")
        return medicine_total, totals

    def create(self, data, raw_items=None, is_demo=0, deduct_stock=True):
        lines = self.build_items(raw_items, check_stock=deduct_stock)
        medicine_total, totals = self.validate(data, lines)
        paid = data["payment_status"] == "Paid"
        with self.db.transaction():
            invoice_no = self.next_id("bills", "invoice_no", ID_PREFIX, 5)
            self.db.execute(
                "INSERT INTO bills (invoice_no, patient_id, doctor_id, appointment_id, invoice_date, "
                "consultation_charges, medicine_charges, service_charges, service_description, discount, "
                "subtotal, total_amount, payment_status, payment_method, notes, is_demo) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (invoice_no, data["patient_id"], data["doctor_id"], data.get("appointment_id") or None,
                 data["invoice_date"], round(float(data.get("consultation_charges") or 0), 2),
                 round(medicine_total, 2), round(float(data.get("service_charges") or 0), 2),
                 (data.get("service_description") or "").strip() or None,
                 round(float(data.get("discount") or 0), 2), totals["subtotal"], totals["total"],
                 data["payment_status"], data.get("payment_method") if paid else None,
                 (data.get("notes") or "").strip() or None, is_demo))
            for line in lines:
                self.db.execute(
                    "INSERT INTO bill_items (invoice_no, medicine_id, description, quantity, unit_price, "
                    "line_total) VALUES (?, ?, ?, ?, ?, ?)",
                    (invoice_no, line["medicine_id"], line["description"], line["quantity"],
                     line["unit_price"], line["line_total"]))
                if deduct_stock:
                    self.medicine_model.adjust_stock(
                        line["medicine_id"], -line["quantity"], "Billing", invoice_no)
            if not is_demo:
                self.log("Billing", "Invoice created",
                         f"{invoice_no} - {format_inr(totals['total'])} ({data['payment_status']})")
        return invoice_no, totals["total"]

    def mark_paid(self, invoice_no, payment_method):
        bill = self.get_by_id(invoice_no)
        if not bill:
            raise ValidationError("The selected invoice no longer exists.")
        if bill["payment_status"] == "Paid":
            raise ValidationError("This invoice is already marked as Paid.")
        ok, msg = validate_choice(payment_method, PAYMENT_METHODS, "Payment method")
        if not ok:
            raise ValidationError(msg)
        with self.db.transaction():
            self.db.execute(
                "UPDATE bills SET payment_status = 'Paid', payment_method = ? WHERE invoice_no = ?",
                (payment_method, invoice_no))
            self.log("Billing", "Payment received",
                     f"{invoice_no} - {format_inr(bill['total_amount'])} via {payment_method}")

    def set_pdf_path(self, invoice_no, pdf_path):
        self.db.execute("UPDATE bills SET pdf_path = ? WHERE invoice_no = ?", (pdf_path, invoice_no))

    def delete(self, invoice_no):
        """Delete an invoice and return its medicines to stock (one transaction)."""
        bill = self.get_by_id(invoice_no)
        if not bill:
            raise ValidationError("The selected invoice no longer exists.")
        items = self.get_items(invoice_no)
        with self.db.transaction():
            for item in items:
                if item["medicine_id"] and self.medicine_model.get_by_id(item["medicine_id"]):
                    self.db.execute("UPDATE medicines SET quantity = quantity + ? WHERE medicine_id = ?",
                                    (item["quantity"], item["medicine_id"]))
                    self.db.execute(
                        "INSERT INTO stock_transactions (medicine_id, change_qty, reason, reference) "
                        "VALUES (?, ?, 'Invoice Deleted', ?)",
                        (item["medicine_id"], item["quantity"], invoice_no))
            self.db.execute("DELETE FROM bills WHERE invoice_no = ?", (invoice_no,))
            self.log("Billing", "Invoice deleted", f"{invoice_no} (stock restored)")

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def get_by_id(self, invoice_no):
        return self.db.fetch_one(SELECT_JOINED + " WHERE b.invoice_no = ?", (invoice_no,))

    def get_items(self, invoice_no):
        return self.db.fetch_all("SELECT * FROM bill_items WHERE invoice_no = ? ORDER BY item_id",
                                 (invoice_no,))

    def search(self, keyword="", payment_status="All", date_from=None, date_to=None):
        conditions, params = [], []
        if keyword.strip():
            like = f"%{keyword.strip()}%"
            conditions.append("(b.invoice_no LIKE ? OR p.full_name LIKE ? OR b.patient_id LIKE ? "
                              "OR d.full_name LIKE ?)")
            params += [like] * 4
        if payment_status != "All":
            conditions.append("b.payment_status = ?")
            params.append(payment_status)
        if date_from:
            conditions.append("b.invoice_date >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("b.invoice_date <= ?")
            params.append(date_to)
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        return self.db.fetch_all(SELECT_JOINED + where + " ORDER BY b.invoice_date DESC, b.invoice_no DESC",
                                 tuple(params))

    def get_all(self):
        return self.search()

    def total_revenue(self, date_from=None, date_to=None):
        """Revenue = money actually collected (Paid invoices)."""
        return self._sum("Paid", date_from, date_to)

    def outstanding(self, date_from=None, date_to=None):
        return self._sum("Unpaid", date_from, date_to)

    def _sum(self, status, date_from, date_to):
        query = "SELECT SUM(total_amount) FROM bills WHERE payment_status = ?"
        params = [status]
        if date_from:
            query += " AND invoice_date >= ?"
            params.append(date_from)
        if date_to:
            query += " AND invoice_date <= ?"
            params.append(date_to)
        return round(self.db.scalar(query, tuple(params), default=0.0), 2)

    def monthly_revenue(self, months=6, reference=None):
        """[('Jul 2026', 12345.0), ...] for the last N calendar months,
        including months with zero revenue."""
        reference = reference or date.today()
        keys = []
        year, month = reference.year, reference.month
        for _ in range(months):
            keys.insert(0, (year, month))
            month -= 1
            if month == 0:
                year, month = year - 1, 12
        start = f"{keys[0][0]:04d}-{keys[0][1]:02d}-01"
        rows = self.db.fetch_all(
            "SELECT strftime('%Y-%m', invoice_date) AS ym, SUM(total_amount) AS total FROM bills "
            "WHERE payment_status = 'Paid' AND invoice_date >= ? GROUP BY ym", (start,))
        totals = {row["ym"]: row["total"] for row in rows}
        result = []
        for y, m in keys:
            label = date(y, m, 1).strftime("%b %Y")
            result.append((label, round(totals.get(f"{y:04d}-{m:02d}", 0.0), 2)))
        return result
