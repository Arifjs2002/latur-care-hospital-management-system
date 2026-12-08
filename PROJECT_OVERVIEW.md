# Project Overview – Latur Care

## 1. Introduction

**Latur Care – Smart Hospital Management System** is a desktop application that helps a small
or medium clinic manage its daily work from one place. It covers patient registration, doctor
records, appointment booking, billing, the pharmacy stock, and reports.

It is written in **Python** with a **Tkinter/ttkbootstrap** interface and a local **SQLite**
database. It installs with one batch file and runs fully offline on Windows 10/11.

Latur Care is a fictional academic project. The name refers to the Latur district of Maharashtra
(Latur, Ausa, Nilanga, Udgir, Ahmedpur, Renapur, Chakur), which is used only in the fictional
demonstration data.

## 2. Objectives

1. Replace paper registers with one consistent digital record for patients, doctors and visits.
2. Prevent common front-desk mistakes: double-booked doctors, duplicate patients, negative stock,
   and billing expired medicines.
3. Calculate bills automatically and print professional PDF invoices in Indian Rupees.
4. Warn staff about low and expired stock before it causes problems.
5. Give management live statistics, charts and exportable reports.
6. Keep data safe with password hashing, transactions, backups and validated restore.
7. Stay easy to install, demonstrate and explain: one installer, no server, readable code.

## 3. Existing system (problems)

| Area | Typical manual / basic-software process | Problem |
|---|---|---|
| Patient records | Paper registers or Excel files | Duplicates, lost history, slow search |
| Appointments | Diary or phone notes | Double booking, no view of free slots |
| Billing | Hand-written receipts | Calculation errors, no payment tracking |
| Pharmacy | Separate stock book | Stock goes "negative", expired medicine missed |
| Reports | Counted by hand at month end | Slow and error-prone |

The **original open-source project** that Latur Care is based on (MediCare HMS) had already
digitised these modules. However, it had several limitations, listed in
`CUSTOMIZATION_CHANGELOG.md`: IDs that crash after a delete, unsalted SHA-256 passwords,
cascade deletes that silently erased bills, no conflict check, no discount or payment status,
and no reports module.

## 4. Proposed system (Latur Care)

- A **single desktop application** with a modern sidebar interface and a live dashboard.
- **Business rules enforced twice**: in Python (friendly messages) and in the database
  (constraints, unique indexes, foreign keys).
- **Transactions** for every multi-step operation, such as an invoice plus its stock deductions.
- **Reports module** with date filters, charts, and CSV/PDF export.
- **Safe maintenance**: versioned migrations, backups, validated restore with a safety copy.
- **Fictional demo data** that is generated relative to the current date, so every demo looks alive.

## 5. Modules

| # | Module | Main functions |
|---|---|---|
| 1 | Authentication | Login, hashed passwords, lock-out, logout, change password |
| 2 | Dashboard | 8 statistic cards, revenue chart, status chart, recent appointments and activity, alerts |
| 3 | Patient Management | Add/edit/delete/search/filter, details and history, photo, CSV export |
| 4 | Doctor Management | Add/edit/delete/search, availability, fee, Active/Inactive |
| 5 | Appointment Management | Free-slot booking, conflict prevention, status workflow, filters |
| 6 | Billing & Invoices | Charges, medicine lines, discount, Paid/Unpaid, PDF invoice, CSV export |
| 7 | Medicine Inventory | Batches, Stock In/Out, history, low-stock and expiry alerts |
| 8 | Reports & Analytics | 6 reports, date ranges, charts, CSV/PDF export |
| 9 | Settings | Hospital profile, password, theme, backup/restore, demo data, About |

## 6. Users

A single role, **Administrator** (front desk / clinic manager). The `users` table already has a
`role` column so more roles can be added later.

## 7. Hardware and software requirements

- **Hardware:** any laptop that runs Windows 10/11, 4 GB RAM, about 400 MB of free disk, and a 1366 × 768 screen.
- **Software:** Python 3.10–3.13, ttkbootstrap, Pillow, ReportLab, Matplotlib (installed by `INSTALL.bat`).

## 8. Limitations

- Single-computer, single-user application (SQLite file, no network server).
- One user role (Administrator).
- PDF and CSV only; no direct printing dialog, email or SMS.
- Not intended for real medical use: no regulatory or medical-records compliance.

## 9. Future scope

1. Role-based access for doctors, receptionists and pharmacists.
2. Multi-user network version (client–server with MySQL/PostgreSQL or a web front-end).
3. SMS / WhatsApp appointment reminders.
4. Prescriptions and lab results linked to appointments.
5. Bed and ward management, admissions and discharge summaries.
6. GST-compliant tax invoices and insurance claim tracking.
7. Barcode scanning for medicine batches.
8. Patient portal / mobile app.
9. Automatic scheduled backups to cloud storage.
10. Analytics such as patient-visit forecasting and medicine demand prediction.
