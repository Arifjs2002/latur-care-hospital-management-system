"""
medicine.py
-----------
Medicine inventory: batches, stock movements, low-stock and expiry alerts.
IDs look like LC-MED-0001.

Stock is never edited directly. Every change goes through adjust_stock(),
which (inside one transaction) checks the new quantity is not negative,
updates the medicine and writes a row to stock_transactions.
"""

from datetime import date, timedelta

from config import EXPIRY_WARNING_DAYS, MEDICINE_CATEGORIES
from models.base import BaseModel, ValidationError
from utils.formatters import format_date
from utils.validators import (
    first_error, parse_date, validate_choice, validate_integer, validate_medicine_dates,
    validate_not_empty, validate_number, validate_optional_phone,
)

ID_PREFIX = "LC-MED-"
STOCK_FILTERS = ["All", "In Stock", "Low Stock", "Out of Stock", "Expiring Soon", "Expired"]

EDITABLE_FIELDS = [
    "name", "category", "manufacturer", "batch_number", "unit_price",
    "manufacturing_date", "expiry_date", "supplier_name", "supplier_contact", "reorder_level",
]


def stock_status(row, today=None):
    """Human readable status used for table colours and reports."""
    today = today or date.today()
    expiry = parse_date(row["expiry_date"])
    if expiry <= today:
        return "Expired"
    if row["quantity"] == 0:
        return "Out of Stock"
    if row["quantity"] <= row["reorder_level"]:
        return "Low Stock"
    if expiry <= today + timedelta(days=EXPIRY_WARNING_DAYS):
        return "Expiring Soon"
    return "In Stock"


class Medicine(BaseModel):
    def validate(self, data, medicine_id=None, is_new=True):
        checks = [
            validate_not_empty(data.get("name"), "Medicine name"),
            validate_choice(data.get("category"), MEDICINE_CATEGORIES, "Category"),
            validate_not_empty(data.get("manufacturer"), "Manufacturer"),
            validate_not_empty(data.get("batch_number"), "Batch number"),
            validate_number(data.get("unit_price"), "Unit price", allow_zero=False, max_value=100000),
            validate_medicine_dates(data.get("manufacturing_date"), data.get("expiry_date")),
            validate_not_empty(data.get("supplier_name"), "Supplier name"),
            validate_optional_phone(data.get("supplier_contact"), "Supplier contact"),
            validate_integer(data.get("reorder_level"), "Re-order level", max_value=100000),
        ]
        if is_new:
            checks.append(validate_integer(data.get("quantity"), "Opening quantity", max_value=1000000))
        error = first_error(*checks)
        if error:
            raise ValidationError(error)
        if is_new and parse_date(data["expiry_date"]) <= date.today():
            raise ValidationError("This batch has already expired and cannot be added to stock.")
        duplicate = self.db.fetch_one(
            "SELECT medicine_id FROM medicines WHERE name = ? COLLATE NOCASE AND batch_number = ? "
            "COLLATE NOCASE AND medicine_id <> ?",
            (data["name"].strip(), data["batch_number"].strip(), medicine_id or ""))
        if duplicate:
            raise ValidationError(
                f"Batch {data['batch_number']} of {data['name']} already exists ({duplicate['medicine_id']}).")

    @staticmethod
    def _clean(data):
        values = {key: (str(data.get(key) or "")).strip() or None for key in EDITABLE_FIELDS}
        values["unit_price"] = round(float(values["unit_price"]), 2)
        values["reorder_level"] = int(values["reorder_level"])
        values["batch_number"] = values["batch_number"].upper()
        return values

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def add(self, data, is_demo=0):
        self.validate(data, is_new=True)
        values = self._clean(data)
        quantity = int(str(data["quantity"]).strip())
        with self.db.transaction():
            medicine_id = self.next_id("medicines", "medicine_id", ID_PREFIX, 4)
            self.db.execute(
                f"INSERT INTO medicines (medicine_id, {', '.join(EDITABLE_FIELDS)}, quantity, is_demo) "
                f"VALUES (?, {', '.join('?' for _ in EDITABLE_FIELDS)}, ?, ?)",
                (medicine_id, *[values[k] for k in EDITABLE_FIELDS], quantity, is_demo))
            if quantity:
                self.db.execute(
                    "INSERT INTO stock_transactions (medicine_id, change_qty, reason, reference) "
                    "VALUES (?, ?, 'Opening Stock', ?)", (medicine_id, quantity, values["batch_number"]))
            if not is_demo:
                self.log("Inventory", "Medicine added", f"{medicine_id} - {values['name']} ({quantity})")
        return medicine_id

    def update(self, medicine_id, data):
        if not self.get_by_id(medicine_id):
            raise ValidationError("The selected medicine no longer exists.")
        self.validate(data, medicine_id, is_new=False)
        values = self._clean(data)
        assignments = ", ".join(f"{key} = ?" for key in EDITABLE_FIELDS)
        with self.db.transaction():
            self.db.execute(
                f"UPDATE medicines SET {assignments}, updated_at = ? WHERE medicine_id = ?",
                (*[values[k] for k in EDITABLE_FIELDS], self.now(), medicine_id))
            self.log("Inventory", "Medicine updated", f"{medicine_id} - {values['name']}")

    def adjust_stock(self, medicine_id, change_qty, reason, reference=None):
        """Add (positive) or remove (negative) stock safely."""
        medicine = self.get_by_id(medicine_id)
        if not medicine:
            raise ValidationError("The selected medicine no longer exists.")
        change_qty = int(change_qty)
        if change_qty == 0:
            raise ValidationError("Quantity must be greater than zero.")
        if change_qty > 0 and parse_date(medicine["expiry_date"]) <= date.today():
            raise ValidationError(
                f"{medicine['name']} (batch {medicine['batch_number']}) expired on "
                f"{format_date(medicine['expiry_date'])}. Expired stock cannot be added.")
        new_quantity = medicine["quantity"] + change_qty
        if new_quantity < 0:
            raise ValidationError(
                f"Not enough stock for {medicine['name']}: only {medicine['quantity']} unit(s) available.")
        with self.db.transaction():
            self.db.execute(
                "UPDATE medicines SET quantity = ?, updated_at = ? WHERE medicine_id = ?",
                (new_quantity, self.now(), medicine_id))
            self.db.execute(
                "INSERT INTO stock_transactions (medicine_id, change_qty, reason, reference) "
                "VALUES (?, ?, ?, ?)", (medicine_id, change_qty, reason, reference))
            if reason != "Billing":
                direction = "Stock in" if change_qty > 0 else "Stock out"
                self.log("Inventory", direction,
                         f"{medicine['name']}: {change_qty:+d} ({reason}), now {new_quantity}")
        return new_quantity

    def delete(self, medicine_id):
        medicine = self.get_by_id(medicine_id)
        if not medicine:
            raise ValidationError("The selected medicine no longer exists.")
        with self.db.transaction():
            # Invoice lines keep their description; stock history is removed.
            self.db.execute("DELETE FROM medicines WHERE medicine_id = ?", (medicine_id,))
            self.log("Inventory", "Medicine deleted", f"{medicine_id} - {medicine['name']}")

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def get_by_id(self, medicine_id):
        return self.db.fetch_one("SELECT * FROM medicines WHERE medicine_id = ?", (medicine_id,))

    def search(self, keyword="", category="All", stock_filter="All"):
        conditions, params = [], []
        today = date.today().isoformat()
        soon = (date.today() + timedelta(days=EXPIRY_WARNING_DAYS)).isoformat()
        if keyword.strip():
            like = f"%{keyword.strip()}%"
            conditions.append("(name LIKE ? OR medicine_id LIKE ? OR manufacturer LIKE ? "
                              "OR batch_number LIKE ? OR supplier_name LIKE ?)")
            params += [like] * 5
        if category != "All":
            conditions.append("category = ?")
            params.append(category)
        filter_sql = {
            "In Stock": ("quantity > reorder_level AND expiry_date > ?", [today]),
            "Low Stock": ("quantity > 0 AND quantity <= reorder_level AND expiry_date > ?", [today]),
            "Out of Stock": ("quantity = 0", []),
            "Expiring Soon": ("expiry_date > ? AND expiry_date <= ?", [today, soon]),
            "Expired": ("expiry_date <= ?", [today]),
        }
        if stock_filter in filter_sql:
            sql, extra = filter_sql[stock_filter]
            conditions.append(sql)
            params += extra
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return self.db.fetch_all(f"SELECT * FROM medicines {where} ORDER BY name, expiry_date",
                                 tuple(params))

    def get_all(self):
        return self.search()

    def available_count(self):
        """Number of medicine batches that can be dispensed today."""
        return self.db.scalar(
            "SELECT COUNT(*) FROM medicines WHERE quantity > 0 AND expiry_date > ?",
            (date.today().isoformat(),))

    def total_units(self):
        return self.db.scalar(
            "SELECT SUM(quantity) FROM medicines WHERE expiry_date > ?", (date.today().isoformat(),))

    def get_low_stock(self):
        return self.db.fetch_all(
            "SELECT * FROM medicines WHERE quantity <= reorder_level AND expiry_date > ? "
            "ORDER BY quantity", (date.today().isoformat(),))

    def get_expired(self):
        return self.db.fetch_all(
            "SELECT * FROM medicines WHERE expiry_date <= ? ORDER BY expiry_date",
            (date.today().isoformat(),))

    def get_expiring_soon(self):
        today = date.today()
        return self.db.fetch_all(
            "SELECT * FROM medicines WHERE expiry_date > ? AND expiry_date <= ? ORDER BY expiry_date",
            (today.isoformat(), (today + timedelta(days=EXPIRY_WARNING_DAYS)).isoformat()))

    def list_for_billing(self):
        return self.db.fetch_all(
            "SELECT * FROM medicines WHERE quantity > 0 AND expiry_date > ? ORDER BY name",
            (date.today().isoformat(),))

    def stock_history(self, medicine_id):
        return self.db.fetch_all(
            "SELECT * FROM stock_transactions WHERE medicine_id = ? ORDER BY transaction_id DESC",
            (medicine_id,))

    def inventory_value(self):
        return self.db.scalar(
            "SELECT SUM(quantity * unit_price) FROM medicines WHERE expiry_date > ?",
            (date.today().isoformat(),))
