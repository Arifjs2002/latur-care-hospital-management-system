# Testing Report – Latur Care v1.0.0

This report records only tests that were **actually executed**. Anything that needs a real
Windows computer is listed separately in section 5 as **not yet tested**.

## 1. Test environment

| Item | Value |
|---|---|
| Operating system | Ubuntu Linux (cloud build machine). **Not Windows** |
| Display | Xvfb virtual display, 1366 × 768, 24-bit |
| Python | 3.12.3 (Tk 8.6) |
| Libraries | ttkbootstrap 1.10.1, Pillow 13.0.0, ReportLab 5.1.3, Matplotlib 3.11.2 |
| Packaging | PyInstaller 6.22.3 (Linux build only) |
| Extra check | All `.py` files parsed without syntax errors on Python 3.11 and 3.13 |
| Test date | 08 December 2026 |

Test commands (run from the project folder):

```
python -m unittest discover -s tests -v                       # backend tests
xvfb-run -s "-screen 0 1366x768x24" python tests/gui_smoke_test.py   # GUI test
```

## 2. Automated backend tests – `tests/test_backend.py`

**Result: 41 tests run, 41 passed, 0 failed** (about 2.3 seconds). Each run uses a temporary
database.

| Group | Tests | What is verified | Result |
|---|---|---|---|
| Database initialisation | 3 | All 10 tables exist, schema v2, foreign keys ON, admin + demo data created, today has appointments, dashboard revenue equals SQL total, 6-month chart | PASS |
| Authentication | 4 | Hash is PBKDF2 and salted (no plain text), correct/incorrect/empty login, lock-out after 5 failures, change-password rules | PASS |
| Patients | 7 | CRUD + `LC-PAT-0000` format, IDs not reused after delete, 9 kinds of invalid input rejected, duplicate prevention, search + 3 filters, delete safeguard with history, photo copied to a relative path, age calculation | PASS |
| Doctors | 2 | CRUD + `Dr.` prefix, duplicate email, invalid hours/fee, Inactive status, delete blocked when linked | PASS |
| Appointments | 4 | **Conflict prevention** (app + database index), cancelled slot re-usable, re-opening a clashing cancelled appointment blocked, patient double-booking, outside hours, past date, non-working day, inactive doctor, status rules, filters, delete | PASS |
| Billing | 7 | Calculation formula, stock deduction + history, stock restored on invoice delete, discount > subtotal / qty > stock / missing payment method / empty / negative / future-date invoices rejected, **transaction rollback** (simulated failure mid-save leaves no invoice and unchanged stock), mark as paid, payment filters, invoice PDF created, ₹ Indian formatting, amount in words | PASS |
| Inventory | 3 | Stock in/out, negative stock refused (app + DB CHECK), expired batch refused, expiry ≤ manufacturing refused, negative quantity refused, stock-in on expired refused, low-stock/expired/category/search filters | PASS |
| Reports & export | 3 | All 6 reports generate from the DB, revenue report total equals collected revenue, date-filtered report, CSV export (header + row count), PDF export | PASS |
| Backup / restore / persistence | 4 | Backup created, restore brings back old data and keeps a safety copy, invalid and non-Latur-Care files rejected, data persists after closing and reopening the DB, remove demo data | PASS |
| Migrations, paths, dependencies | 4 | v1 → v2 migration keeps data, adds column, makes pre-migration backup; newer DB refused; paths relative to project, no hard-coded user paths; missing library reported by `check_environment()` | PASS |

## 3. GUI smoke test – `tests/gui_smoke_test.py`

The real application window was started under the 1366 × 768 virtual display. The test drives
it through code (it calls the same methods the buttons call) and saves a screenshot of every
step into `screenshots/`. Message boxes are recorded instead of shown.

**Result: 18 steps run, 18 passed, 0 failed.**

| # | Step | Result |
|---|---|---|
| 1 | Login screen renders | PASS |
| 2 | Wrong password shows inline error message | PASS |
| 3 | Demo credentials log in and open the dashboard | PASS |
| 4–10 | Navigate to Patients, Doctors, Appointments, Billing, Medicine Inventory, Reports, Settings | PASS |
| 11 | Add-patient form: invalid mobile shows error inside the form; valid data saves; table grows by 1 | PASS |
| 12 | Patient details window with appointment and invoice history | PASS |
| 13 | Book-appointment form lists free slots for the chosen doctor and date; booking saved | PASS |
| 14 | New invoice: patient → appointment → doctor fee auto-filled, medicine added, live total calculated, saved, PDF generated | PASS |
| 15 | Stock Out of 999,999 units refused with "Not enough stock" | PASS |
| 16 | All 6 reports render with charts and tables | PASS |
| 17 | All 5 Settings tabs open; switch to dark theme and back | PASS |
| 18 | Logout returns to the login screen | PASS |

The screenshots were also **inspected visually** at 1366 × 768. Problems found this way and
fixed before packaging: ttkbootstrap overriding sidebar/login colours, the invoice summary
panel being squeezed, dialog buttons clipped, a donut-chart legend clipped, a truncated
user name, and table headers truncated. The final screenshots show no overlapping elements.

## 4. Other checks performed

| Check | How | Result |
|---|---|---|
| Startup from a folder path containing spaces | Copied project to `/tmp/space test/My Projects/Latur Care App`, started `main.py` from a different working directory | PASS – window opened, database created inside the app folder, 40 demo patients, schema v2 |
| Missing dependency handling | Ran `main.py` with a Python that has no third-party libraries | PASS – clear message listing the 4 missing libraries, no traceback |
| PyInstaller recipe | Built `latur_care.spec` on Linux and launched the result | PASS – app started and created `data/latur_care.db` next to the executable |
| PDF quality | Rendered a sample invoice and revenue report to images and inspected them | PASS – logo, ₹ symbol, Indian grouping, watermark, footer correct |
| Seeded data realism | Counted records after first start | 40 patients, 11 doctors, 24 medicines, 192 appointments (7 today), 139 invoices, 6 months of revenue |

## 5. NOT tested (needs a real Windows 10/11 computer)

These items are expected to work, but they **have not been executed**:

| Item | Why not tested | What to check on Windows |
|---|---|---|
| `INSTALL.bat`, `RUN.bat`, `BUILD_EXE.bat` | No Windows machine available | Run INSTALL.bat once, then RUN.bat |
| Windows EXE (`dist\LaturCare\LaturCare.exe`) | Not built (PyInstaller cannot cross-compile) | Run BUILD_EXE.bat, then the EXE |
| Segoe UI font rendering | Linux used DejaVu Sans (wider). Segoe UI is narrower, so text should fit better | Visual check |
| Display scaling 125–150 % (High-DPI) | Not available in Xvfb | Visual check at 1366 × 768 |
| Opening PDFs / folders with the default program (`os.startfile`) | Linux equivalent replaced in tests | Click *View / Print PDF* |
| Native file-save / file-open dialogs | Tests call export functions directly | Click *Export CSV*, *Restore From File...*, photo *Browse* |
| Calendar pop-up of the date picker | Not clicked by the automated test | Click a calendar button |
| Real mouse and keyboard use | GUI test calls methods directly | Normal demo walk-through |

## 6. Suggested manual demo checklist (5 minutes)

1. Login with a wrong password → error. Click *Use demo credentials* → Sign in.
2. Dashboard: point out the 8 cards, charts and inventory alert.
3. Patients → *Add Patient* with mobile `123` → error, then fix → saved as `LC-PAT-0041`.
4. Appointments → *Book Appointment* → choose a doctor → only free slots are shown. Try booking
   the same doctor/date/time twice → conflict message.
5. Billing → *New Invoice* → choose patient → add a medicine → discount → *Save & Generate PDF*.
6. Medicine Inventory → stock decreased; try *Stock Out* larger than stock → refused.
7. Reports → Revenue Report → *Export PDF*.
8. Settings → *Create Backup Now*; switch theme to Dark; *About* shows the attribution.
