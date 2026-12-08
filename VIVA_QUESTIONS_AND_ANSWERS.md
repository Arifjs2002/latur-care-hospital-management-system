# Viva Questions and Answers – Latur Care

All answers describe the actual Latur Care v1.0.0 code. File names are given so you can open
the code during the viva.

---

## A. Introduction, objectives and scope

**1. What is Latur Care?**
A desktop hospital management system for a small clinic. It manages patients, doctors,
appointments, billing with PDF invoices, medicine inventory and reports, with a live dashboard.
It is written in Python with a Tkinter/ttkbootstrap interface and an SQLite database. It is a
fictional academic project, not a real hospital.

**2. What are the main objectives of the project?**
To replace manual registers with one digital record, to prevent common mistakes (double
booking, duplicate patients, negative stock, billing expired medicines), to calculate bills
automatically, to warn about low or expired stock, to give live reports, and to keep data safe
with hashing, transactions and backups.

**3. What problems does the existing (manual) system have?**
Paper registers are slow to search, records get duplicated or lost, a doctor can be
double-booked, bills are calculated by hand, stock books do not warn about expiry, and monthly
reports take hours.

**4. How is the proposed system better?**
It enforces rules automatically, both in Python and in the database. It calculates totals,
deducts stock when an invoice is saved, shows only free appointment slots, gives a real-time
dashboard and exports reports to CSV/PDF.

**5. Who are the users of the system?**
One role: the Administrator (front desk / clinic manager). The `users` table has a `role`
column, so more roles can be added in future.

**6. Why did you choose a desktop application instead of a website?**
A small clinic often has one front-desk computer and unreliable internet. A desktop app with
SQLite needs no server, no hosting and no internet after installation. It is also easy to
install and demonstrate.

## B. Technology and architecture

**7. Which technologies are used?**
Python 3, Tkinter with ttkbootstrap (GUI), SQLite 3 (database), Matplotlib (charts),
ReportLab (PDF), Pillow (images) and optionally PyInstaller (EXE).

**8. Why SQLite?**
It is serverless: the whole database is one file (`data/latur_care.db`) and it is built into
Python. It still supports SQL, primary/foreign keys, CHECK constraints, indexes and
transactions.

**9. What is ttkbootstrap and why use it?**
A library on top of Tkinter's themed (ttk) widgets that adds modern, Bootstrap-style themes.
We registered two custom brand themes (`laturcare` and `laturcare-dark`) in
`utils/theme_manager.py` using the brand colours.

**10. Explain the architecture of the project.**
It follows a layered, MVC-style design. **Views** (`views/`) build screens and collect input.
The **controller** (`controllers/app_controller.py`) handles login, navigation and theme.
**Models** (`models/`) validate data, apply business rules and run SQL. The **database layer**
(`database/`) manages the connection, schema, migrations and demo data. Views never write SQL.

**11. What happens when the application starts?**
`main.py` checks the Python version, Tkinter and the four libraries. Then `Database()` opens
the database, runs migrations and creates the admin and demo data on the first run. Finally
`LaturCareApp` shows the login screen. After login it builds the sidebar, header and dashboard.

**12. How does navigation between screens work?**
`AppController.show(key)` destroys the current screen and creates the new view class from the
`VIEWS` dictionary (for example `"patients" → PatientView`). The sidebar calls
`app.navigate(key)`, which also highlights the menu item and updates the header title.

**13. What is the difference between frontend and backend in this project?**
The frontend is the Tkinter GUI in `views/` and `utils/ui.py`. The backend is the business
logic in `models/` plus the SQLite database in `database/`. Both run on the same computer in
the same program.

**14. What reusable UI components did you create?**
In `utils/ui.py`: `PageHeader`, `Card`, `StatCard` (dashboard tiles), `DataTable` (striped,
sortable, scrollable table), `DatePicker` (entry + calendar) and `FormDialog`, which builds a
complete validated form from a list of field definitions. This keeps every screen short and
consistent.

## C. Database connectivity and design

**15. How does Python connect to the database?**
Through the built-in `sqlite3` module in `database/db.py`. A singleton `Database` class opens
one connection, sets `row_factory = sqlite3.Row` (so columns can be read by name) and runs
`PRAGMA foreign_keys = ON`.

**16. What is a singleton and why is it used here?**
A class that allows only one object. `Database.__new__` always returns the same instance, so
the whole app shares one connection. This avoids locking problems and makes transactions
consistent.

**17. Name the main tables.**
`users`, `app_settings`, `patients`, `doctors`, `appointments`, `medicines`,
`stock_transactions`, `bills`, `bill_items` and `activity_log`.

**18. What is the primary key of the patients table, and how is it generated?**
`patient_id`, a text ID such as `LC-PAT-0001`. `BaseModel.next_id()` takes the larger of the
highest number in the table and the last number ever issued (stored in `app_settings`), then
adds 1. So IDs are unique and never reused.

**19. What was wrong with ID generation in the original project?**
It used `COUNT(*) + 1`. If a record was deleted, the count went down and the next ID already
existed, so the insert failed with a primary-key error.

**20. Explain the relationships between the tables.**
A patient has many appointments and many bills. A doctor has many appointments and bills. A
bill can link to one appointment. A bill has many `bill_items`, and each item can point to a
medicine. A medicine has many `stock_transactions`. These are enforced with foreign keys.

**21. What do ON DELETE RESTRICT, CASCADE and SET NULL mean? Where are they used?**
RESTRICT blocks deleting a parent that still has children (patients/doctors used by
appointments or bills). CASCADE deletes the children too (deleting a bill deletes its
`bill_items`). SET NULL keeps the child but clears the link (deleting an appointment keeps its
invoice with `appointment_id = NULL`).

**22. Why are foreign keys "switched on" in code?**
SQLite does not enforce foreign keys by default for backward compatibility. Each connection
must run `PRAGMA foreign_keys = ON`, which `db.py` does.

**23. What are CHECK constraints? Give examples.**
Rules the database itself enforces: `quantity >= 0` (no negative stock),
`discount <= subtotal`, `status IN ('Pending','Confirmed','Completed','Cancelled')` and
`expiry_date > manufacturing_date`. They protect the data even if the Python code had a bug.

**24. What is a database migration and how did you implement it?**
A controlled, versioned change to the schema. `database/migrations.py` reads SQLite's
`PRAGMA user_version`. It applies each missing migration (v1 = create tables, v2 = indexes,
unique indexes and the `last_login` column) inside a transaction and saves a backup before
upgrading an existing database.

**25. What is a transaction? Give an example from your project.**
A group of statements that succeed or fail together (atomicity). Creating an invoice inserts
the bill, its medicine lines and the stock deductions inside one `with db.transaction():`
block. If any step fails, `ROLLBACK` undoes everything, so stock never changes without an
invoice. A test (`test_transaction_rolls_back_everything`) simulates a failure to prove this.

**26. How do you prevent SQL injection?**
Every query uses `?` placeholders with a parameter tuple, for example
`execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))`. User input is never
joined into SQL text.

## D. CRUD operations and modules

**27. What are CRUD operations? Show one example.**
Create, Read, Update, Delete. For patients: `Patient.add()` (INSERT), `search()` /
`get_by_id()` (SELECT), `update()` (UPDATE) and `delete()` (DELETE), all in
`models/patient.py`.

**28. How do search and filters work?**
The model builds a list of WHERE conditions and a parameter list only for the filters the
user chose. For example `Patient.search(keyword, gender, blood_group, city)` adds
`full_name LIKE ?` for the keyword and `gender = ?` when a gender is selected. Then it runs one
parameterised query.

**29. What safeguards exist when deleting a patient?**
If the patient has appointments or invoices, the delete is refused with a message. The user
must confirm a second, clear warning. Then the invoices, appointments and patient are deleted
together in one transaction. Doctors with history cannot be deleted at all; they are marked
*Inactive* instead.

**30. How does appointment conflict prevention work?**
On two levels. (1) `Appointment._check_conflicts()` looks for another non-cancelled appointment
for the same doctor (or patient) at the same date and time and shows a clear message.
(2) A database unique partial index, `uq_doctor_slot (doctor_id, date, time) WHERE status <>
'Cancelled'`, makes a double booking impossible to store.

**31. How are the free time slots calculated?**
`available_slots()` generates 30-minute slots between the doctor's `available_from` and
`available_to`. It returns nothing if the date is not one of the doctor's working days. It
removes already-booked slots and, for today, removes times that have passed.

**32. What rules apply to appointment status?**
New appointments are Pending or Confirmed. A completed appointment cannot be cancelled. A
future appointment cannot be marked Completed. Re-opening a cancelled appointment checks again
for conflicts.

**33. How is medicine stock kept correct?**
Stock is only changed through `Medicine.adjust_stock()`. It refuses any change that would make
the quantity negative and refuses adding stock to an expired batch. It also writes a row to
`stock_transactions`. Saving an invoice deducts stock; deleting an invoice returns it.

**34. How are low-stock and expiry alerts produced?**
Each medicine has a `reorder_level`. Low stock means `quantity <= reorder_level`. Expired
means `expiry_date <= today`. Expiring soon means expiry within 30 days. The dashboard and
the inventory screen show these counts, and the inventory tiles filter the table when clicked.

## E. Authentication and validation

**35. How are passwords stored?**
Never as plain text. `utils/security.py` uses PBKDF2-HMAC-SHA256 with a random 16-byte salt and
200,000 iterations, stored as `pbkdf2_sha256$iterations$salt$hash`. Login recalculates the hash
and compares it with `hmac.compare_digest()`.

**36. Why is a salt used?**
So two users with the same password get different hashes, and pre-computed "rainbow tables"
are useless. The original project used plain SHA-256 without a salt.

**37. What happens after repeated wrong passwords?**
After 5 failed attempts, that username is locked for 30 seconds (`models/user.py`). The
message also shows how many attempts remain.

**38. What are the rules for changing the password?**
The current password must be correct. The new password must be at least 8 characters with a
letter and a number, must match the confirmation, and must differ from the old one.

**39. How is input validated?**
`utils/validators.py` has small functions that each return `(is_valid, message)`, such as
`validate_phone` (10 digits, starting 6–9), `validate_email`, `validate_date_of_birth` and
`validate_medicine_dates`. Each model's `validate()` runs them. The first error is shown in
red inside the form, so nothing invalid reaches the database.

**40. How are errors handled so the app does not crash?**
Models raise `ValidationError` with a friendly message. Database integrity errors are turned
into readable `DatabaseError` messages. `run_safely()` shows them in dialogs. A global Tk
handler catches anything unexpected, shows it and logs it to `data/error_log.txt`.

## F. Billing and reports

**41. Explain the billing calculation.**
Medicine charges = sum of (quantity × unit price) of all medicine lines. Subtotal =
consultation + medicine charges + service charges. Total = subtotal − discount. The discount
cannot exceed the subtotal (checked in Python and by a CHECK constraint). The function is
`calculate_totals()` in `models/bill.py`.

**42. How is the PDF invoice generated?**
`utils/pdf_generator.py` uses ReportLab's `SimpleDocTemplate`. It contains the Latur Care logo,
hospital profile, patient and doctor blocks, an item table, totals, the amount in words (Indian
system: lakh, crore), a PAID/UNPAID label, an "ACADEMIC DEMO" watermark and a fictional-data
disclaimer. The bundled DejaVu Sans font prints the ₹ symbol.

**43. How do you format Indian currency?**
`format_inr()` groups the last three digits, then pairs of two (lakh/crore system). For
example 1234567.5 becomes ₹12,34,567.50.

**44. Which reports are available and how are they made?**
Patient, Doctor, Appointment, Revenue, Billing and Medicine Inventory reports.
`ReportService` in `models/reports.py` runs SQL with optional date filters and returns
columns, rows, summary values and a chart description. The same result is shown on screen,
exported to CSV, or exported to PDF.

**45. Are dashboard numbers hard-coded?**
No. Every card and chart is calculated with SQL when the dashboard opens or Refresh is clicked:
COUNT for patients/doctors/appointments, SUM of paid invoices for revenue, GROUP BY month for
the chart. A test checks that dashboard revenue equals the SQL total.

**46. How do backup and restore work?**
Backup uses SQLite's online backup API (`connection.backup()`), which is safe while the app is
open. Restore first validates the file (SQLite, integrity check, required tables, version).
It saves a safety copy of the current data, closes the connection, copies the file and
reconnects. If anything fails, it puts the safety copy back.

## G. Testing, original source and future scope

**47. How did you test the project?**
With 41 automated backend tests (`tests/test_backend.py`, Python `unittest`) on a temporary
database, and an 18-step GUI smoke test (`tests/gui_smoke_test.py`) that opens every screen and
the main dialogs at 1366 × 768 and saves screenshots. All passed. Windows-specific items such
as the `.bat` files and the EXE still need to be tried on a Windows PC (see TESTING_REPORT.md).

**48. What is the difference between unit testing and the GUI smoke test?**
Unit tests check individual functions and rules (for example the billing formula or conflict
prevention) without a window. The smoke test starts the real window and checks that each
screen and workflow runs without errors from start to finish.

**49. What did you take from the original source code, and what is new?**
Inherited: the idea, the MVC folder structure, the module list, the theme setting, CSV export,
backup/restore and demo data on first run (MediCare HMS by Anuj Jakhotiya, MIT License). New or
rewritten: branding and logo, the redesigned UI, the new schema with migrations and
constraints, secure hashing, conflict prevention, stock-linked billing, discount and payment
status, the reports module, tests, installer scripts and documentation. Details are in
`CUSTOMIZATION_CHANGELOG.md`.

**50. What are the limitations and future scope?**
Limitations: single computer, single user role, no direct printing, email or SMS, and not
certified for real medical use. Future scope: role-based logins, a multi-user network or web
version, SMS reminders, prescriptions and lab reports, ward/bed management, GST invoices and
insurance claims, barcode scanning, and automatic cloud backups.
