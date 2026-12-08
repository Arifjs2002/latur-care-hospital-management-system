"""
gui_smoke_test.py
-----------------
Automated GUI smoke test. It starts the real application window with a
TEMPORARY database, logs in, opens every screen and the main dialogs, and
saves a screenshot of each step into tests/screenshots/.

Pop-up message boxes are replaced by a recorder so the test never blocks.

    python tests/gui_smoke_test.py            (Windows: needs a desktop session)
    xvfb-run -s "-screen 0 1366x768x24" python tests/gui_smoke_test.py   (Linux)
"""

import os
import subprocess
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TEMP = tempfile.mkdtemp(prefix="latur_care_gui_")
os.environ["LATUR_CARE_DATA_DIR"] = os.path.join(TEMP, "data")
os.environ["LATUR_CARE_BACKUP_DIR"] = os.path.join(TEMP, "backups")
os.environ["LATUR_CARE_REPORTS_DIR"] = os.path.join(TEMP, "reports")
SHOTS = os.environ.get("LATUR_CARE_SHOTS", os.path.join(ROOT, "tests", "screenshots"))
os.makedirs(SHOTS, exist_ok=True)

import matplotlib  # noqa: E402
matplotlib.use("TkAgg")

from utils import dialogs  # noqa: E402

MESSAGES = []


def _record(kind):
    def recorder(_parent, message, title=""):
        MESSAGES.append((kind, title, message))
        return True
    return recorder


for _name in ("info", "success", "warning", "error", "confirm"):
    setattr(dialogs, _name, _record(_name))

import utils.helpers  # noqa: E402

# Patch BEFORE the views are imported (they import open_path directly)
utils.helpers.open_path = lambda path: MESSAGES.append(("open", "", path))

from controllers.app_controller import LaturCareApp  # noqa: E402

RESULTS = []


def capture(app, name):
    app.root.update()
    app.root.update_idletasks()
    path = os.path.join(SHOTS, f"{name}.png")
    try:
        if sys.platform.startswith("win"):
            from PIL import ImageGrab
            ImageGrab.grab().save(path)
        else:
            subprocess.run(["import", "-window", "root", path], check=True, timeout=20)
    except Exception as error:  # screenshots are optional
        print("  (screenshot skipped:", error, ")")
    return path


def step(name):
    def decorator(func):
        def wrapper(app):
            try:
                func(app)
                RESULTS.append((name, "PASS", ""))
                print(f"PASS  {name}")
            except Exception as error:
                RESULTS.append((name, "FAIL", repr(error)))
                print(f"FAIL  {name}: {error}")
                traceback.print_exc()
        wrapper.__name__ = func.__name__
        return wrapper
    return decorator


def toplevels(app):
    import tkinter as tk
    return [w for w in app.root.winfo_children() if isinstance(w, tk.Toplevel)]


def close_toplevels(app):
    for window in toplevels(app):
        window.destroy()
    app.root.update()


@step("Login screen renders")
def s_login(app):
    capture(app, "01_login")


@step("Wrong password shows inline error")
def s_bad_login(app):
    login = app.root.winfo_children()[0]
    login.username_var.set("admin")
    login.password_var.set("wrong-password")
    login.attempt_login()
    assert "Invalid username or password" in login.error_label.cget("text")
    capture(app, "02_login_error")


@step("Demo login opens dashboard")
def s_login_ok(app):
    login = app.root.winfo_children()[0]
    login.fill_demo_credentials()
    login.attempt_login()
    assert app.current_user and app.controller.current_key == "dashboard"
    app.root.update()
    capture(app, "03_dashboard")


def make_nav_step(key, index):
    @step(f"Navigate to {key}")
    def s_nav(app):
        app.navigate(key)
        app.root.update()
        assert app.controller.current_key == key
        capture(app, f"{index:02d}_{key}")
    return s_nav


@step("Add patient dialog validates and saves")
def s_add_patient(app):
    app.navigate("patients")
    view = app.controller.current_view
    before = view.table.count()
    view.add_patient()
    dialog = toplevels(app)[-1]
    dialog.set("full_name", "Test Student Patient")
    dialog.set("mobile", "12345")
    capture(app, "20_patient_form")
    dialog._submit()
    assert "10-digit" in dialog.error_label.cget("text"), dialog.error_label.cget("text")
    capture(app, "21_patient_form_error")
    dialog.set("mobile", "9000099999")
    dialog.set("address", "Test address, Latur")
    dialog._submit()
    app.root.update()
    assert not dialog.winfo_exists()
    assert view.table.count() == before + 1


@step("Patient details dialog with history")
def s_patient_details(app):
    view = app.controller.current_view
    view.table.tree.selection_set("LC-PAT-0001")
    view.view_details()
    app.root.update()
    capture(app, "22_patient_details")
    close_toplevels(app)


@step("Book appointment dialog lists free slots")
def s_appointment(app):
    app.navigate("appointments")
    view = app.controller.current_view
    view.new_appointment()
    dialog = toplevels(app)[-1]
    dialog.set("patient", dialog.widgets["patient"].cget("values")[0])
    dialog.set("doctor", dialog.widgets["doctor"].cget("values")[0])
    from datetime import date, timedelta
    dialog.set("appointment_date", (date.today() + timedelta(days=3)).isoformat())
    dialog._changed("doctor")
    dialog.set("reason", "GUI smoke test visit")
    app.root.update()
    capture(app, "23_appointment_form")
    slots = dialog.widgets["appointment_time"].cget("values")
    if slots:
        dialog._submit()
    else:
        dialog.destroy()
    app.root.update()


@step("New invoice dialog calculates totals")
def s_invoice(app):
    app.navigate("billing")
    view = app.controller.current_view
    view.new_invoice()
    dialog = toplevels(app)[-1]
    dialog.vars["patient"].set(dialog.patient_combo.cget("values")[0])
    dialog._patient_changed()
    if not dialog.vars["doctor"].get():
        dialog.vars["doctor"].set(dialog.doctor_combo.cget("values")[0])
        dialog._doctor_changed()
    dialog.vars["medicine"].set(dialog.medicine_labels[0])
    dialog.vars["quantity"].set("3")
    dialog._add_item()
    dialog.vars["service_description"].set("ECG")
    dialog.vars["service_charges"].set("300")
    dialog.vars["discount"].set("50")
    app.root.update()
    capture(app, "24_invoice_form")
    assert dialog.total_label.cget("text").startswith("₹")
    dialog._save(True)
    app.root.update()
    assert any(kind == "open" for kind, _, _ in MESSAGES), "PDF was not generated/opened"


@step("Stock out larger than stock is refused")
def s_stock(app):
    app.navigate("medicines")
    view = app.controller.current_view
    view.table.tree.selection_set("LC-MED-0001")
    view.adjust(False)
    dialog = toplevels(app)[-1]
    dialog.set("quantity", "999999")
    dialog._submit()
    assert "Not enough stock" in dialog.error_label.cget("text"), dialog.error_label.cget("text")
    capture(app, "25_stock_out_refused")
    dialog.destroy()


@step("Reports: each report renders")
def s_reports(app):
    app.navigate("reports")
    view = app.controller.current_view
    from models.reports import REPORT_TYPES
    for index, report in enumerate(REPORT_TYPES):
        view.type_var.set(report)
        view.generate()
        app.root.update()
        if index in (3, 5):
            capture(app, f"26_report_{index}")


@step("Settings tabs and theme switch")
def s_settings(app):
    app.navigate("settings")
    import ttkbootstrap as tb
    notebook = [w for w in app.controller.current_view.winfo_children() if isinstance(w, tb.Notebook)][0]
    for index in range(len(notebook.tabs())):
        notebook.select(index)
        app.root.update()
        capture(app, f"27_settings_tab{index + 1}")
    app.apply_theme("laturcare-dark")
    app.navigate("dashboard")
    app.root.update()
    capture(app, "28_dashboard_dark")
    app.apply_theme("laturcare")
    app.root.update()


@step("Logout returns to login")
def s_logout(app):
    app.logout()
    app.root.update()
    assert app.current_user is None


def main():
    app = LaturCareApp()
    app.root.geometry("1366x768+0+0")
    steps = [s_login, s_bad_login, s_login_ok]
    for index, key in enumerate(["patients", "doctors", "appointments", "billing", "medicines",
                                 "reports", "settings"], start=10):
        steps.append(make_nav_step(key, index))
    steps += [s_add_patient, s_patient_details, s_appointment, s_invoice, s_stock, s_reports, s_settings,
              s_logout]

    def run_next(i=0):
        if i >= len(steps):
            app.root.destroy()
            return
        steps[i](app)
        app.root.after(300, lambda: run_next(i + 1))

    app.root.after(800, run_next)
    app.run()
    failed = [r for r in RESULTS if r[1] == "FAIL"]
    print(f"\n{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    print("Recorded pop-ups:", len(MESSAGES))
    for kind, title, message in MESSAGES:
        print(f"  [{kind}] {title}: {str(message)[:110]!r}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
