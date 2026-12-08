# System Architecture – Latur Care

## 1. Layered (MVC-style) design

```
┌──────────────────────────────────────────────────────────────────────┐
│  PRESENTATION  (views/)            Tkinter + ttkbootstrap screens     │
│  login_view · sidebar · header · dashboard · patient · doctor ·       │
│  appointment · billing · medicine · reports · settings                │
│  Reusable widgets: utils/ui.py (DataTable, FormDialog, StatCard...)   │
└───────────────▲──────────────────────────────────────┬───────────────┘
                │ user events                          │ calls
┌───────────────┴──────────────────────────────────────▼───────────────┐
│  CONTROLLER  (controllers/app_controller.py)                          │
│  LaturCareApp: window, login session, theme, global error handler     │
│  AppController: creates / destroys the screen shown in the content    │
└──────────────────────────────────────────────────────┬───────────────┘
                                                       │
┌──────────────────────────────────────────────────────▼───────────────┐
│  BUSINESS LOGIC  (models/)                                            │
│  User · Patient · Doctor · Appointment · Bill · Medicine · Settings · │
│  Activity · ReportService   →  validation, rules, SQL                 │
│  Helpers: utils/validators, formatters, security, pdf_generator,      │
│           charts, helpers (CSV, backup/restore)                       │
└──────────────────────────────────────────────────────┬───────────────┘
                                                       │ parameterised SQL
┌──────────────────────────────────────────────────────▼───────────────┐
│  DATA  (database/)                                                    │
│  db.py: one shared sqlite3 connection, transactions, friendly errors  │
│  migrations.py: versioned schema upgrades (PRAGMA user_version)       │
│  schema.sql: tables, keys, CHECK constraints                          │
│  seed_data.py: admin account + fictional demo data                    │
│                          ▼                                            │
│                   data/latur_care.db  (SQLite file)                   │
└──────────────────────────────────────────────────────────────────────┘
```

**Rule of thumb for the viva:** views never write SQL. They collect input and call a model.
Models validate the input, apply the business rules and talk to the database.

## 2. Start-up sequence

1. `main.py` → `check_environment()` checks the Python version, Tkinter and the 4 libraries.
   If anything is missing, a clear message box appears (no crash).
2. `Database()` opens `data/latur_care.db`, switches on foreign keys, runs
   `migrations.migrate()`, then `seed_data.ensure_initial_data()`, which creates the admin and
   demo data on the first run only.
3. `LaturCareApp` creates the window, registers the two brand themes, and shows `LoginView`.
4. After a successful login, `build_shell()` creates the Sidebar, Header and content area.
   `AppController.show("dashboard")` displays the first screen.

## 3. Typical data flow – booking an appointment

```
User clicks "Book Appointment"
  → AppointmentView._form() builds a FormDialog
     → on doctor/date change: Appointment.available_slots()  (free slots only)
  → user clicks Save → Appointment.add(data)
       ├─ validate(): required fields, active doctor, working day, working hours,
       │              not in the past, doctor clash, patient clash
       ├─ with db.transaction():  next_id() → INSERT → activity log
       └─ database unique index uq_doctor_slot = final safety net
  → dialog closes, table refreshes, success message
```

## 4. Key algorithms

| Feature | How it works | File |
|---|---|---|
| ID generation | `next number = max(highest existing, last issued) + 1`; the counter is stored in `app_settings`, so IDs are unique and never reused | `models/base.py` |
| Password hashing | PBKDF2-HMAC-SHA256, random 16-byte salt, 200,000 iterations, constant-time compare | `utils/security.py` |
| Login lock-out | 5 wrong attempts → 30-second lock (kept in memory) | `models/user.py` |
| Free time slots | Doctor's hours in 30-minute steps, minus booked slots, minus past times today, empty if not a working day | `models/appointment.py` |
| Conflict prevention | Python check + `UNIQUE INDEX (doctor_id, date, time) WHERE status <> 'Cancelled'` | `models/appointment.py`, `migrations.py` |
| Billing | subtotal = consultation + Σ(qty × price) + services; total = subtotal − discount; discount ≤ subtotal | `models/bill.py` |
| Stock safety | All changes go through `adjust_stock()`: rejects a result below 0 and expired stock-in, and writes `stock_transactions`; the DB has `CHECK (quantity >= 0)` | `models/medicine.py` |
| Transactions | `with db.transaction():` → `BEGIN IMMEDIATE` … `COMMIT`, or `ROLLBACK` on any error | `database/db.py` |
| Indian currency | Lakh/crore grouping: 1234567.5 → ₹12,34,567.50; amount in words for invoices | `utils/formatters.py`, `utils/pdf_generator.py` |
| Restore | Validate file (SQLite, integrity_check, required tables, version) → safety backup → close → copy → reconnect (+ migrate) → roll back to the safety copy on failure | `utils/helpers.py` |

## 5. User-interface design

- **Brand palette:** Deep Navy `#0F172A` (sidebar, headings), Healthcare Teal `#0D9488`
  (primary buttons, active menu), Professional Blue `#2563EB` (secondary actions),
  Light `#F1F5F9` (background), White `#FFFFFF` (cards).
- **Themes:** two custom ttkbootstrap themes (`laturcare`, `laturcare-dark`) registered in
  `utils/theme_manager.py`. The choice is saved in `data/config.json`.
- **Layout:** fixed 228 px navy sidebar + header + content. All screens are designed for
  1366 × 768 and use grid/pack weights, so they stretch on larger screens. The dashboard
  scrolls if the window is shorter.
- **Reusable components (`utils/ui.py`):** `PageHeader`, `Card`, `StatCard`, `DataTable`
  (striped, sortable, scrollable, empty-state message), `DatePicker` (entry plus calendar),
  `FormDialog` (builds a validated modal form from a list of field definitions).
- **Messages:** themed dialogs (`utils/dialogs.py`). Form errors appear inside the form in red.
  Unexpected errors are caught by a global handler, shown, and logged to `data/error_log.txt`.

## 6. Files and responsibilities

| Folder / file | Responsibility |
|---|---|
| `main.py` | Entry point, dependency check |
| `config.py` | Brand text, colours, fonts, paths (relative, PyInstaller-aware), constants |
| `controllers/app_controller.py` | Window, login/logout, navigation, theme switching |
| `views/*.py` | One screen each; no SQL |
| `models/*.py` | Validation + business rules + SQL per entity; `reports.py` builds reports |
| `database/` | Connection, schema, migrations, demo data |
| `utils/` | UI kit, validators, formatters, security, PDF, charts, backup/CSV, dialogs, theme |
| `tests/` | `test_backend.py` (40 unit tests), `gui_smoke_test.py` (18 GUI steps) |
| `tools/generate_assets.py` | Draws the original logo and icons with Pillow |

## 7. Technology choices

| Need | Choice | Reason |
|---|---|---|
| GUI | Tkinter + ttkbootstrap | Ships with Python, light, modern themes, easy to explain |
| Database | SQLite | Serverless, a single file, no installation, supports transactions and FKs |
| PDF | ReportLab | Mature, pure-Python PDF generation with tables and images |
| Charts | Matplotlib | Standard plotting library; embeds in Tkinter |
| Images | Pillow | Loads and resizes PNG logo/icons |
| Packaging | PyInstaller (optional) | Creates a Windows app that does not need Python |
