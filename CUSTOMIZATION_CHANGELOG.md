# Customization Changelog – from MediCare HMS to Latur Care v1.0.0

**Original:** *Hospital Management System (MediCare HMS)* by Anuj Jakhotiya, MIT License
(about 2,500 lines of Python in 26 files).
**Latur Care v1.0.0:** about 6,550 lines of application code plus 1,140 lines of tests and tools.

Legend: **Inherited** = idea or behaviour kept from the original · **Modified** = kept but
rewritten or improved · **New** = did not exist in the original.

## 1. Source-code audit findings (original project)

| # | Finding in the original | Type | Fixed in Latur Care |
|---|---|---|---|
| 1 | IDs generated as `COUNT(*) + 1`. After deleting any record the next ID already existed, so the insert crashed (primary-key error) | Bug | IDs use the highest number ever issued (`models/base.py`) and are never reused |
| 2 | Passwords hashed with plain, unsalted SHA-256 | Security | Salted PBKDF2-SHA256, 200,000 iterations, constant-time compare |
| 3 | `ON DELETE CASCADE` from patients/doctors to bills: deleting a patient silently erased financial records | Data-safety | `RESTRICT` foreign keys, explicit two-step confirmation, doctors can be deactivated instead |
| 4 | No appointment conflict check; the same doctor could be double-booked | Missing rule | Python check + database unique partial index |
| 5 | Database restore copied a file over the open database connection | Bug / risk | Validate → safety copy → close → copy → reconnect, with automatic roll-back |
| 6 | Demo data had fixed July 2026 dates, so "Today's appointments" was always 0 | Demo issue | Demo data generated relative to the first-launch date |
| 7 | Bills had no discount, payment status, payment method or service charges | Missing feature | Added, with validation and DB CHECK constraints |
| 8 | Medicine stock could be edited directly; billing did not reduce stock | Logic gap | Stock changes only via `adjust_stock()` with history; invoices deduct stock in a transaction |
| 9 | Revenue chart used "last 6 months that have data" (months without bills disappeared) | Bug | Last 6 calendar months, zero-filled |
| 10 | No transactions: multi-step operations could half-complete | Data-safety | `db.transaction()` context manager used everywhere |
| 11 | No database migrations; changing the schema would break old databases | Maintainability | Versioned migrations via `PRAGMA user_version` with a pre-migration backup |
| 12 | Emoji icons (render inconsistently on Windows Tk) and default theme colours | UI | Original drawn icon set + custom brand themes |
| 13 | No reports module (only CSV export of 3 tables) | Missing feature | Reports & Analytics module (6 reports, charts, CSV + PDF) |
| 14 | Unexpected exceptions in buttons were only printed to the console | Robustness | Global handler: friendly dialog + `data/error_log.txt` |

## 2. Feature-by-feature comparison

| Area | Inherited | Modified | New in Latur Care |
|---|---|---|---|
| **Branding** | – | App name, window titles, all screens, PDFs and docs changed to Latur Care | Original logo + icon set (`tools/generate_assets.py`), tagline, version, fictional disclaimer |
| **Architecture** | models / views / controllers / utils / database folders | Controller now owns window, session, theme and navigation | `config.py`, reusable UI kit `utils/ui.py`, global error handler |
| **Database** | SQLite, schema.sql, auto-creation on first run | Every table redesigned (see DATABASE_SCHEMA.md) | Migrations, `app_settings`, `stock_transactions`, `bill_items`, `activity_log`, CHECK constraints, indexes, transactions |
| **Login** | Admin login, show/hide password, logout | Split-screen professional design, inline errors | PBKDF2 hashing, lock-out after 5 failures, "use demo credentials" helper, login/logout logging |
| **Dashboard** | Stat cards, revenue chart, recent activity | All values from the database, redesigned cards | Pending/completed/low-stock/available-medicine cards, appointment status chart, recent appointments table, inventory alert banner, clickable cards, greeting |
| **Patients** | Add/edit/delete/search, photo upload, auto ID | ID format `LC-PAT-0001`, form in a dialog | Date of birth (age calculated), emergency contact, medical history, city/taluka, filters, details window with history, duplicate prevention, delete safeguards, CSV export |
| **Doctors** | Add/edit/delete/search, auto ID | ID format `LC-DOC-0001` | Qualification, email, available days and hours, fee, experience, Active/Inactive, delete protection, filters, CSV export |
| **Appointments** | Book/update/cancel/search, past-date check | ID format `LC-APT-00001`, statuses Pending/Confirmed/Completed/Cancelled | Free-slot list, working day/hour rules, doctor and patient conflict prevention, reason and notes, status workflow rules, date/doctor/status filters, Today/Upcoming views |
| **Billing** | Consultation + medicine charges, PDF bill | Invoice number `LC-INV-00001`, totally redesigned PDF | Medicine line items with stock deduction, service charges, discount, Paid/Unpaid, payment method, link to appointment, live totals panel, amount in words, ₹ Indian formatting, watermark, mark as paid, delete with stock restore, date filters, CSV export |
| **Inventory** | Add/update/delete/search, low-stock warning | ID format `LC-MED-0001` | Category, manufacturer, batch, manufacturing/expiry dates, supplier, re-order level, Stock In/Out with reasons, stock history, expiry alerts, negative-stock prevention, filters, CSV export |
| **Reports** | CSV export of patients/doctors/medicines | – | Reports & Analytics: 6 reports, date ranges and quick periods, summary cards, charts, CSV and branded PDF export |
| **Settings** | Light/dark theme saved, backup/restore, CSV export | Themes rebuilt with the brand palette; restore made safe | Hospital profile (printed on PDFs), change password, backup list, restore from file, remove demo data, About with attribution |
| **Demo data** | 3 patients, 4 doctors, 4 medicines, 1 bill | – | 40 patients, 11 doctors, 24 medicines, ~190 appointments, ~140 invoices; Latur-district fictional data, `is_demo` flags, "Fictional demo data" badge |
| **Installation** | `pip install -r requirements.txt` | requirements with tested versions | `INSTALL.bat`, `RUN.bat`, `BUILD_EXE.bat`, `latur_care.spec`, dependency check with clear messages |
| **Quality** | – | – | 40 automated backend tests, 18-step GUI smoke test with screenshots |
| **Documentation** | README | README rewritten | 8 further documents incl. 50 viva Q&A |

## 3. Files

| Original file | Status in Latur Care |
|---|---|
| `main.py` | **Modified** – now only dependency check + start-up; app class moved to the controller |
| `controllers/app_controller.py` | **Modified** – `AppController` kept; `LaturCareApp` added |
| `database/db.py`, `schema.sql` | **Modified** (rewritten) |
| `models/user.py, patient.py, doctor.py, appointment.py, bill.py, medicine.py` | **Modified** (rewritten with validation and rules) |
| `views/login_view.py, sidebar.py, dashboard_view.py, patient_view.py, doctor_view.py, appointment_view.py, billing_view.py, medicine_view.py, settings_view.py` | **Modified** (redesigned) |
| `utils/validators.py, helpers.py, pdf_generator.py, theme_manager.py` | **Modified** (extended / rewritten) |
| `assets/logo.png` | **Replaced** by the original Latur Care logo |
| `screenshots/*.png` | **Replaced** by new screenshots |
| `LICENSE` | **Kept** (original notice unchanged) + modification notice appended |
| New files | `config.py`, `database/migrations.py`, `database/seed_data.py`, `models/base.py`, `models/settings.py`, `models/activity.py`, `models/reports.py`, `views/header.py`, `views/reports_view.py`, `utils/ui.py`, `utils/dialogs.py`, `utils/charts.py`, `utils/formatters.py`, `utils/security.py`, `tests/*`, `tools/generate_assets.py`, `assets/*` (logo, icons, fonts), `*.bat`, `latur_care.spec`, all `.md` documents, `ORIGINAL_ATTRIBUTION.md` |
