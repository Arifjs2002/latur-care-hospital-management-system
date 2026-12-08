# Original Source Attribution

Latur Care – Smart Hospital Management System is a customised and extended
version of an existing open-source project.

| | |
|---|---|
| **Original project** | Hospital Management System (branded "MediCare HMS") |
| **Original author** | Anuj Jakhotiya (B.Tech CSE, SR University, Warangal) |
| **Original repository** | https://github.com/anujjakhotiya/Hospital-Management-System |
| **Original licence** | MIT License – Copyright (c) 2026 Anuj Jakhotiya |
| **Licence file** | `LICENSE` (original notice kept unchanged at the top) |

## What was inherited

The original project provided the overall idea and structure that Latur Care
keeps and builds on:

- Desktop app built with Python, Tkinter + ttkbootstrap and SQLite
- The model / view / controller folder layout (`models/`, `views/`,
  `controllers/`, `utils/`, `database/`)
- The module list: login, dashboard, patients, doctors, appointments,
  billing with PDF bills, medicine inventory and settings
- Light/dark theme saved between runs, CSV export, database backup/restore,
  demo data loaded on first run, and the validator helper pattern

## What changed

Most of the source code was rewritten or extended for Latur Care: new branding,
new database schema with migrations, new business rules, new screens, reports
module, tests and documentation. A detailed, file-by-file list of what was
inherited, what was modified and what is new is in
[`CUSTOMIZATION_CHANGELOG.md`](CUSTOMIZATION_CHANGELOG.md).

## Third-party assets

- **DejaVu Sans** font files in `assets/fonts/` (Bitstream Vera licence, see
  `assets/fonts/DEJAVU_FONT_LICENSE.txt`). They are used only so PDF
  invoices and reports can print the Indian Rupee symbol (₹).
- The Latur Care logo and icon set were drawn from scratch with code in
  `tools/generate_assets.py`. They do not use any existing hospital logo,
  the Red Cross emblem or any government symbol.

## Disclaimer

Latur Care is a fictional academic healthcare management application. It is
not an actual hospital or government healthcare service. All sample patients,
doctors, phone numbers and medical histories are invented.
