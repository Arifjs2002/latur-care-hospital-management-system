# Installation Guide – Latur Care v1.0.0

This guide is for the person who will install and demonstrate Latur Care on a Windows laptop.

## 1. Requirements

| Item | Requirement |
|---|---|
| Operating system | Windows 10 or Windows 11 (64-bit) |
| Python | **3.10 – 3.13, 64-bit** (3.12 recommended; the project was tested with 3.12) |
| Screen | 1366 × 768 or larger |
| Disk space | About 400 MB (Python libraries) |
| Internet | Only while `INSTALL.bat` runs |
| Database software | **None.** SQLite is built into Python |

## 2. Install Python (one time)

1. Open https://www.python.org/downloads/ and download **Python 3.12 (Windows installer 64-bit)**.
2. Run the installer. On the first screen, **tick "Add python.exe to PATH"**.
3. Click **Install Now**. The default options include *tcl/tk and IDLE*, which Tkinter needs.
4. When it finishes, close the installer.

Optional check: open *Command Prompt* and type `py --version`. It should print `Python 3.12.x`.

## 3. Install Latur Care

1. Right-click `Latur_Care_Hospital_Management_System_v1.0.zip` and choose **Extract All…**.
   Extract to **Desktop** or **Documents**.
   - Do **not** run the files from inside the ZIP window.
   - Avoid `C:\Program Files` (it is read-only) and folder names containing `&`, `!` or `%`.
2. Open the extracted `Latur_Care_HMS` folder.
3. Double-click **`INSTALL.bat`**. The installer:
   - finds Python and checks the version and Tkinter,
   - creates a private environment in a `.venv` folder,
   - installs `ttkbootstrap`, `Pillow`, `reportlab` and `matplotlib`,
   - checks that everything loads.
4. Wait for **INSTALLATION COMPLETE**, then press any key.

If Windows SmartScreen shows "Windows protected your PC", click **More info → Run anyway**.
This appears for any downloaded `.bat` file.

## 4. Run

Double-click **`RUN.bat`**. On the first launch Latur Care automatically:

- creates `data\latur_care.db` (the SQLite database),
- creates all tables and applies migrations,
- creates the administrator account,
- loads **fictional demonstration data**: 40 patients, 11 doctors, 24 medicine batches,
  about 190 appointments and about 140 invoices. The dates are relative to the first-launch
  day, so the dashboard has "today" data during the demo.

### Demonstration login

| Username | Password |
|---|---|
| `admin` | `Admin@123` |

You can also click **"Use demo credentials →"** on the login screen. To change the password,
go to **Settings → Security**.

## 5. Where files are saved

| Folder | Contents |
|---|---|
| `data\` | `latur_care.db` database, `config.json` (theme), patient photos, `error_log.txt` |
| `backups\` | Backups made from **Settings → Data Management** |
| `reports\invoices\` | PDF invoices |
| `reports\exports\` | CSV and PDF report exports (default save location) |

To start again with fresh demo data, close the app, delete `data\latur_care.db`, and run `RUN.bat`.

## 6. Optional: build a standalone EXE

1. Run `INSTALL.bat` first.
2. Double-click **`BUILD_EXE.bat`**. It installs PyInstaller and builds for 2–5 minutes.
3. The result is `dist\LaturCare\LaturCare.exe`. Copy the **whole** `dist\LaturCare` folder
   (the EXE needs the `_internal` folder next to it). The EXE does not need Python.

> **Honest note:** the PyInstaller recipe (`latur_care.spec`) was checked by building and
> launching a Linux version of the app. A Windows EXE has **not** been built or tested,
> because the development environment had no Windows computer. `RUN.bat` is the main,
> recommended way to run the project.

## 7. Running the automated tests (optional)

```
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python tests\gui_smoke_test.py
```

The tests use a temporary database, so your data is never touched.

## 8. Troubleshooting

| Problem | Solution |
|---|---|
| `Python was not found` | Install Python from python.org with "Add python.exe to PATH" ticked. If typing `python` opens the Microsoft Store, go to *Settings → Apps → Advanced app settings → App execution aliases* and turn off the two Python entries. |
| `Library installation failed` | Check the internet connection. College networks sometimes block pip; try a mobile hotspot. Then run `INSTALL.bat` again. It is safe to run more than once. |
| `Tkinter is missing` | Run the Python installer again → *Modify* → tick *tcl/tk and IDLE*. |
| "Latur Care cannot start because: Missing library…" | Run `INSTALL.bat`. |
| "The database could not be opened" | The folder is read-only or still inside the ZIP. Extract it to Desktop/Documents. |
| Window too large or small | Latur Care opens maximised. It is designed for 1366 × 768 and larger. With 150 % display scaling on a small screen, set *Display → Scale* to 125 % or 100 %. |
| Need a clean start | Delete `data\latur_care.db`. Fresh demo data is created on the next start. |
| Something unexpected happens | The error is shown in a dialog and saved to `data\error_log.txt`. |
