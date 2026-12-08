<p align="center"><img src="assets/logo.png" width="380" alt="Latur Care logo"></p>

# Latur Care – Smart Hospital Management System

**Simplifying Healthcare Management** · Version 1.0.0 · Desktop application for Windows 10 / 11

Latur Care is a desktop hospital management system built with **Python, Tkinter/ttkbootstrap
and SQLite**. It manages patients, doctors, appointments, billing with PDF invoices, the
medicine inventory, and reports. A live dashboard summarises everything.

> **Academic project.** Latur Care is a fictional academic healthcare management application.
> It is not a real hospital or a government healthcare service. All sample records are fictional.

---

## Quick start (Windows)

1. Install **Python 3.12 (64-bit)** from python.org. Tick **"Add python.exe to PATH"**.
2. Extract the ZIP to a normal folder, such as Desktop or Documents.
3. Double-click **`INSTALL.bat`**. It needs internet once, for 1–5 minutes.
4. Double-click **`RUN.bat`**.
5. Log in with the demo account:

| Username | Password |
|---|---|
| `admin` | `Admin@123` |

Full step-by-step help and troubleshooting: **[INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md)**

You don't need MySQL, XAMPP, Docker, cloud hosting or API keys. After installation the app
works completely offline.

---

## Features

| Module | Highlights |
|---|---|
| **Login & security** | Salted PBKDF2-SHA256 password hashing, show/hide password, short lock-out after 5 failed attempts, change password, logout |
| **Dashboard** | 8 live statistic cards, monthly revenue chart, appointment status chart, recent appointments, recent activity, inventory alert banner. Every number comes from the database |
| **Patients** | Auto ID `LC-PAT-0001`, date of birth with automatic age, blood group, emergency contact, medical history, optional photo, search plus gender/blood/city filters, details with appointment and invoice history, safe delete, CSV export |
| **Doctors** | Auto ID `LC-DOC-0001`, specialization, qualification, working days and hours, consultation fee, Active/Inactive status, protected delete, CSV export |
| **Appointments** | Auto ID `LC-APT-00001`, only free slots are offered, conflict prevention (application check plus database unique index), Pending/Confirmed/Completed/Cancelled, filters and quick views |
| **Billing** | Auto invoice `LC-INV-00001`, consultation, medicine lines (stock deducted automatically), services, discount, live totals, Paid/Unpaid, payment method, ₹ Indian number format, branded PDF invoice with amount in words |
| **Medicine inventory** | Batch, manufacturer, supplier, manufacturing and expiry dates, Stock In/Out with history, stock can never go negative, low-stock / out-of-stock / expiring / expired alerts |
| **Reports** | Patient, Doctor, Appointment, Revenue, Billing and Inventory reports with date ranges, charts, CSV export and branded PDF export |
| **Settings** | Hospital profile (printed on PDFs), change password, light/dark theme, backup and restore, remove demo data, About with original attribution |

---

## Screenshots

| Login | Dashboard |
|---|---|
| ![Login](screenshots/01_login.png) | ![Dashboard](screenshots/03_dashboard.png) |
| **New invoice** | **Reports** |
| ![Invoice](screenshots/24_invoice_form.png) | ![Reports](screenshots/26_report_3.png) |

More screenshots of every screen are in the `screenshots/` folder (captured automatically
by the GUI test at 1366 × 768).

---

## Project structure

```
Latur_Care_HMS/
├── main.py                  Entry point (checks dependencies, opens database, starts UI)
├── config.py                Brand, colours, paths, business constants
├── controllers/             LaturCareApp (window/session) + AppController (screen switching)
├── views/                   One file per screen + sidebar, header, login
├── models/                  Business rules + SQL for each entity, reports service
├── database/                schema.sql, db.py (connection), migrations.py, seed_data.py
├── utils/                   UI widgets, validators, formatters, PDF, charts, backup, theme
├── assets/                  Original logo, icons, fonts
├── tests/                   Automated backend tests + GUI smoke test
├── tools/generate_assets.py Script that draws the logo and icons
├── screenshots/             Screenshots captured by the GUI test
├── data/  backups/  reports/  Created and used at run time
├── INSTALL.bat  RUN.bat  BUILD_EXE.bat  latur_care.spec  requirements.txt
└── Documentation (*.md), LICENSE, ORIGINAL_ATTRIBUTION.md
```

## Documentation

| File | Contents |
|---|---|
| [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) | Installing, running, building the EXE, troubleshooting |
| [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | Introduction, objectives, existing vs proposed system, modules, future scope |
| [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) | Layers, data flow, key algorithms |
| [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) | Tables, keys, relationships, constraints, migrations |
| [CUSTOMIZATION_CHANGELOG.md](CUSTOMIZATION_CHANGELOG.md) | Inherited vs. modified vs. new features, bugs fixed |
| [TESTING_REPORT.md](TESTING_REPORT.md) | What was tested, how, and the real results |
| [VIVA_QUESTIONS_AND_ANSWERS.md](VIVA_QUESTIONS_AND_ANSWERS.md) | 50 viva questions with answers |
| [ORIGINAL_ATTRIBUTION.md](ORIGINAL_ATTRIBUTION.md) | Original author, licence, third-party assets |

## Technology

Python 3.10–3.13 · Tkinter + ttkbootstrap 1.10.1 · SQLite 3 (built into Python) ·
Matplotlib (charts) · ReportLab (PDF) · Pillow (images) · PyInstaller (optional EXE)

## Credits and licence

Based on **Hospital Management System (MediCare HMS) by Anuj Jakhotiya**, MIT License
(https://github.com/anujjakhotiya/Hospital-Management-System). The original copyright notice is
kept in [LICENSE](LICENSE). Latur Care modifications are released under the same MIT terms.
See [ORIGINAL_ATTRIBUTION.md](ORIGINAL_ATTRIBUTION.md).
