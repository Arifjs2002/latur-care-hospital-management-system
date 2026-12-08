"""
main.py
-------
Entry point of Latur Care - Smart Hospital Management System.

    python main.py          (or double-click RUN.bat on Windows)

Start-up sequence:
  1. Check that Python and every required library are available and show a
     clear message (instead of a crash) if something is missing.
  2. Open / create the SQLite database (tables, migrations, demo data).
  3. Show the login screen; after a successful login build the main shell
     (sidebar + header + content area).
"""

import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)

REQUIRED_PACKAGES = {
    "ttkbootstrap": "ttkbootstrap",
    "PIL": "Pillow",
    "reportlab": "reportlab",
    "matplotlib": "matplotlib",
}


def check_environment():
    """Return a list of human-readable problems (empty list = all good)."""
    problems = []
    if sys.version_info < (3, 9):
        problems.append(f"Python 3.9 or newer is required (found {sys.version.split()[0]}).")
    try:
        import tkinter  # noqa: F401
    except ImportError:
        problems.append("Tkinter is missing. Re-install Python and tick 'tcl/tk and IDLE'.")
    for module, package in REQUIRED_PACKAGES.items():
        try:
            __import__(module)
        except ImportError:
            problems.append(f"Missing library: {package}")
    return problems


def show_startup_error(message):
    print("\n[Latur Care] " + message.replace("\n", "\n             ") + "\n")
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror("Latur Care - cannot start", message)
        root.destroy()
    except Exception:
        pass


def main():
    problems = check_environment()
    if problems:
        show_startup_error(
            "Latur Care cannot start because:\n\n- " + "\n- ".join(problems) +
            "\n\nPlease run INSTALL.bat (or: python -m pip install -r requirements.txt) and try again.")
        sys.exit(1)

    # Imported only after the dependency check succeeded
    import matplotlib
    matplotlib.use("TkAgg")
    from controllers.app_controller import LaturCareApp
    from database.db import Database

    try:
        Database()   # creates / migrates / seeds the database
    except Exception as error:  # e.g. read-only folder or corrupt file
        show_startup_error(
            f"The database could not be opened.\n\n{error}\n\n"
            "Make sure the Latur Care folder is not read-only (copy it out of the ZIP file "
            "to a normal folder such as Desktop or Documents).")
        sys.exit(1)

    LaturCareApp().run()


if __name__ == "__main__":
    main()
