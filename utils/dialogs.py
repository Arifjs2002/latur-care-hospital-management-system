"""
dialogs.py
----------
One place for all pop-up messages so they look the same everywhere.
Uses ttkbootstrap's themed message boxes (match the brand theme).
"""

from ttkbootstrap.dialogs import Messagebox

import config


def _title(text):
    return f"{text} - {config.APP_NAME}"


def info(parent, message, title="Information"):
    Messagebox.show_info(message, _title(title), parent=parent)


def success(parent, message, title="Success"):
    Messagebox.show_info(message, _title(title), parent=parent)


def warning(parent, message, title="Please check"):
    Messagebox.show_warning(message, _title(title), parent=parent)


def error(parent, message, title="Something went wrong"):
    Messagebox.show_error(message, _title(title), parent=parent)


def confirm(parent, message, title="Please confirm"):
    """Return True only when the user clicks Yes."""
    answer = Messagebox.yesno(message, _title(title), parent=parent, alert=True)
    return answer in ("Yes", "&Yes", True)
