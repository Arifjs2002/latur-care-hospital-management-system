"""
ui.py
-----
Reusable UI building blocks used by every screen, so each module view stays
short and consistent:

  load_icon / load_image  - cached PNG images (Tk needs a live reference)
  PageHeader              - big page title + subtitle + action buttons
  Card                    - white rounded-look panel with optional title
  StatCard                - dashboard statistic tile
  DataTable               - striped, sortable, scrollable Treeview
  DatePicker              - entry + calendar button (YYYY-MM-DD)
  FormDialog              - generic modal form built from a field list
"""

import os
import tkinter as tk
from datetime import date, datetime

import ttkbootstrap as tb
from PIL import Image, ImageTk
from ttkbootstrap.constants import BOTH, END, LEFT, RIGHT, X, Y, YES
from ttkbootstrap.dialogs import Querybox

import config
from models.base import DatabaseError, ValidationError
from utils import dialogs
from utils.theme_manager import ThemeManager

_IMAGE_CACHE = {}


def load_icon(name, color="navy", size=None):
    key = ("icon", name, color, size)
    if key not in _IMAGE_CACHE:
        path = os.path.join(config.ICONS_DIR, f"{name}_{color}.png")
        if not os.path.exists(path):
            return None
        image = Image.open(path)
        if size:
            image = image.resize((size, size), Image.LANCZOS)
        _IMAGE_CACHE[key] = ImageTk.PhotoImage(image)
    return _IMAGE_CACHE[key]


def load_image(path, height):
    key = ("image", path, height)
    if key not in _IMAGE_CACHE:
        if not os.path.exists(path):
            return None
        image = Image.open(path)
        width = int(image.width * height / image.height)
        _IMAGE_CACHE[key] = ImageTk.PhotoImage(image.resize((width, height), Image.LANCZOS))
    return _IMAGE_CACHE[key]


def icon_for_theme(name):
    return load_icon(name, "white" if ThemeManager.is_dark() else "navy")


def font(size=10, weight="normal"):
    return (config.FONT_FAMILY, size, weight)


def run_safely(parent, action, success_message=None):
    """Run a model action; show friendly errors instead of crashing.
    Returns the action's result, or None if it failed."""
    try:
        result = action()
    except (ValidationError, DatabaseError, ValueError) as error:
        dialogs.warning(parent, str(error))
        return None
    except Exception as error:  # unexpected - still never crash the app
        dialogs.error(parent, f"Unexpected error: {error}")
        return None
    if success_message:
        dialogs.success(parent, success_message)
    return result if result is not None else True


# ----------------------------------------------------------------------
class PageHeader(tb.Frame):
    def __init__(self, master, title, subtitle="", actions=None):
        super().__init__(master)
        left = tb.Frame(self)
        left.pack(side=LEFT, fill=X, expand=YES)
        tb.Label(left, text=title, style="PageTitle.TLabel").pack(anchor="w")
        if subtitle:
            self.subtitle_label = tb.Label(left, text=subtitle, style="PageSub.TLabel")
            self.subtitle_label.pack(anchor="w", pady=(1, 0))
        right = tb.Frame(self)
        right.pack(side=RIGHT)
        for spec in reversed(actions or []):
            text, bootstyle, command = spec[:3]
            icon = spec[3] if len(spec) > 3 else None
            image = load_icon(icon, "white") if icon else None
            tb.Button(right, text=f" {text}", image=image, compound=LEFT, bootstyle=bootstyle,
                      command=command).pack(side=RIGHT, padx=(8, 0))


class Card(tb.Frame):
    """A panel with the card background. Use .body for content."""

    def __init__(self, master, title=None, padding=14, subtitle=None):
        super().__init__(master, style="Card.TFrame", padding=padding)
        if title:
            head = tb.Frame(self, style="Card.TFrame")
            head.pack(fill=X, pady=(0, 8))
            tb.Label(head, text=title, style="CardTitle.TLabel").pack(side=LEFT)
            if subtitle:
                tb.Label(head, text=subtitle, style="CardSmall.TLabel").pack(side=LEFT, padx=8, pady=(3, 0))
            self.head = head
        self.body = tb.Frame(self, style="Card.TFrame")
        self.body.pack(fill=BOTH, expand=YES)


class StatCard(tb.Frame):
    """Dashboard tile: coloured icon badge, big number, title, caption."""

    def __init__(self, master, title, icon, accent=config.TEAL, command=None):
        super().__init__(master, style="Card.TFrame", padding=(14, 12))
        palette = ThemeManager.palette()
        badge = tk.Frame(self, autostyle=False, bg=accent, width=42, height=42)
        badge.pack(side=LEFT, padx=(0, 12))
        badge.pack_propagate(False)
        tk.Label(badge, autostyle=False, image=load_icon(icon, "white"), bg=accent).place(relx=0.5, rely=0.5, anchor="center")
        text = tb.Frame(self, style="Card.TFrame")
        text.pack(side=LEFT, fill=X, expand=YES)
        self.value_label = tb.Label(text, text="0", style="CardValue.TLabel")
        self.value_label.pack(anchor="w")
        tb.Label(text, text=title, style="CardBold.TLabel", font=font(9, "bold")).pack(anchor="w")
        self.caption_label = tb.Label(text, text="", style="CardSmall.TLabel")
        self.caption_label.pack(anchor="w")
        self._palette = palette
        if command:
            for widget in (self, badge, text, self.value_label):
                widget.bind("<Button-1>", lambda _e: command())
            self.configure(cursor="hand2")

    def set(self, value, caption=""):
        self.value_label.configure(text=str(value))
        self.caption_label.configure(text=caption)


# ----------------------------------------------------------------------
class DataTable(tb.Frame):
    """
    columns: list of (key, heading, width, anchor)
    Rows are loaded with load(rows) where each row is a tuple matching the
    columns. The FIRST column is used as the record id.
    """

    def __init__(self, master, columns, height=12, on_double_click=None, tag_colors=None):
        super().__init__(master, style="Card.TFrame")
        self.columns = columns
        self.keys = [c[0] for c in columns]
        self._sort_reverse = {}
        self._rows = []

        frame = tb.Frame(self, style="Card.TFrame")
        frame.pack(fill=BOTH, expand=YES)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.tree = tb.Treeview(frame, columns=self.keys, show="headings", height=height,
                                selectmode="browse")
        for key, heading, width, anchor in columns:
            self.tree.heading(key, text=heading, anchor=anchor,
                              command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, minwidth=50, anchor=anchor, stretch=True)
        y_scroll = tb.Scrollbar(frame, orient="vertical", command=self.tree.yview, bootstyle="round")
        x_scroll = tb.Scrollbar(frame, orient="horizontal", command=self.tree.xview, bootstyle="round")
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        palette = ThemeManager.palette()
        self.tree.tag_configure("odd", background=palette["stripe"])
        self.tree.tag_configure("even", background=palette["card"])
        for tag, color in (tag_colors or {}).items():
            self.tree.tag_configure(tag, foreground=color)

        self.empty_label = tb.Label(frame, text="No records found", style="CardMuted.TLabel")
        if on_double_click:
            self.tree.bind("<Double-1>", lambda _e: self.selected_id() and on_double_click())

    def load(self, rows, tags=None):
        """rows: list of tuples; tags: optional list of extra tag per row."""
        self._rows = list(rows)
        self._row_tags = list(tags) if tags else [None] * len(self._rows)
        self._render()

    def _render(self):
        self.tree.delete(*self.tree.get_children())
        for index, (row, extra) in enumerate(zip(self._rows, self._row_tags)):
            row_tags = ["odd" if index % 2 else "even"]
            if extra:
                row_tags.append(extra)
            self.tree.insert("", END, iid=str(row[0]), values=row, tags=tuple(row_tags))
        if self._rows:
            self.empty_label.place_forget()
        else:
            self.empty_label.place(relx=0.5, rely=0.5, anchor="center")

    def sort_by(self, key):
        index = self.keys.index(key)
        reverse = self._sort_reverse.get(key, False)

        def sort_value(item):
            value = item[0][index]
            text = str(value).replace("₹", "").replace(",", "")
            try:
                return (0, float(text))
            except ValueError:
                try:
                    return (0, datetime.strptime(str(value), "%d %b %Y").timestamp())
                except ValueError:
                    return (1, str(value).lower())

        paired = sorted(zip(self._rows, self._row_tags), key=sort_value, reverse=reverse)
        self._rows = [p[0] for p in paired]
        self._row_tags = [p[1] for p in paired]
        self._sort_reverse[key] = not reverse
        self._render()

    def selected_id(self):
        selection = self.tree.selection()
        return selection[0] if selection else None

    def count(self):
        return len(self._rows)


# ----------------------------------------------------------------------
class DatePicker(tb.Frame):
    """Entry (YYYY-MM-DD) with a calendar pop-up button. May be left empty
    when allow_empty=True (useful for optional 'From' / 'To' filters)."""

    def __init__(self, master, value=None, allow_empty=False, width=12, on_change=None,
                 style_name=None):
        super().__init__(master, style=style_name or "TFrame")
        self.allow_empty = allow_empty
        self.on_change = on_change
        self.variable = tk.StringVar(value=value or ("" if allow_empty else date.today().isoformat()))
        self.entry = tb.Entry(self, textvariable=self.variable, width=width)
        self.entry.pack(side=LEFT, fill=X, expand=YES)
        tb.Button(self, image=load_icon("appointments", "white", 16), bootstyle="primary",
                  command=self._pick, padding=(6, 5)).pack(side=LEFT, padx=(4, 0))
        self.entry.bind("<FocusOut>", lambda _e: self._changed())
        self.entry.bind("<Return>", lambda _e: self._changed())

    def _pick(self):
        try:
            start = datetime.strptime(self.variable.get(), "%Y-%m-%d").date()
        except ValueError:
            start = date.today()
        chosen = Querybox.get_date(parent=self.entry, title="Select date", startdate=start,
                                   bootstyle="primary")
        if chosen:
            self.variable.set(chosen.isoformat())
            self._changed()

    def _changed(self):
        if self.on_change:
            self.on_change()

    def get(self):
        return self.variable.get().strip()

    def set(self, value):
        self.variable.set(value or "")


# ----------------------------------------------------------------------
class FormDialog(tb.Toplevel):
    """
    Generic modal form.

    fields: list of dicts with keys
        key, label, type ('entry' | 'combo' | 'readonly_combo' | 'date' | 'text' |
                          'file' | 'info'), options (list), required (bool),
        span (1 or 2 columns), width
    on_submit(values) -> close on success; raise ValidationError to show the
    message inside the dialog. on_change(key, dialog) is called when a combo
    or date changes (used for dependent fields such as time slots).
    """

    def __init__(self, master, title, fields, values=None, on_submit=None, on_change=None,
                 submit_text="Save", subtitle=None, width=640):
        super().__init__(master=master.winfo_toplevel(), title=f"{title} - {config.APP_NAME}")
        self.withdraw()
        self.fields = {f["key"]: f for f in fields}
        self.widgets = {}
        self.variables = {}
        self.on_submit = on_submit
        self.on_change = on_change
        self.result = None
        values = values or {}

        outer = tb.Frame(self, style="Card.TFrame", padding=22)
        outer.pack(fill=BOTH, expand=YES)
        tb.Label(outer, text=title, style="CardTitle.TLabel", font=font(14, "bold")).pack(anchor="w")
        if subtitle:
            tb.Label(outer, text=subtitle, style="CardMuted.TLabel").pack(anchor="w", pady=(2, 0))
        tb.Separator(outer).pack(fill=X, pady=12)

        grid = tb.Frame(outer, style="Card.TFrame")
        grid.pack(fill=BOTH, expand=YES)
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")

        row, col = 0, 0
        for spec in fields:
            span = spec.get("span", 1)
            if span == 2 and col == 1:
                row, col = row + 1, 0
            cell = tb.Frame(grid, style="Card.TFrame")
            cell.grid(row=row, column=col, columnspan=span, sticky="nsew",
                      padx=(0 if col == 0 else 8, 0 if col + span >= 2 else 8), pady=5)
            self._build_field(cell, spec, values.get(spec["key"]))
            col += span
            if col >= 2:
                row, col = row + 1, 0

        self.error_label = tb.Label(outer, text="", style="Error.TLabel", wraplength=width - 60,
                                    justify=LEFT)
        self.error_label.pack(fill=X, pady=(10, 0))

        buttons = tb.Frame(outer, style="Card.TFrame")
        buttons.pack(fill=X, pady=(12, 0))
        tb.Button(buttons, text=submit_text, bootstyle="primary", command=self._submit).pack(side=RIGHT)
        tb.Button(buttons, text="Cancel", bootstyle="secondary-outline", command=self.destroy,
                  width=10).pack(side=RIGHT, padx=8)
        self.bind("<Escape>", lambda _e: self.destroy())

        self.update_idletasks()
        self.minsize(width, 0)
        self._center(width)
        self.deiconify()
        self.transient(master.winfo_toplevel())
        self.grab_set()
        first = next((w for k, w in self.widgets.items() if self.fields[k].get("type", "entry") == "entry"), None)
        if first is not None:
            first.focus_set()

    # ------------------------------------------------------------------
    def _build_field(self, cell, spec, value):
        key, kind = spec["key"], spec.get("type", "entry")
        label = spec["label"] + (" *" if spec.get("required") else "")
        if kind != "info":
            tb.Label(cell, text=label, style="FieldLabel.TLabel").pack(anchor="w", pady=(0, 3))
        if kind in ("entry", "password"):
            var = tk.StringVar(value="" if value is None else str(value))
            widget = tb.Entry(cell, textvariable=var, show="*" if kind == "password" else "")
            if spec.get("readonly"):
                widget.configure(state="readonly")
        elif kind in ("combo", "readonly_combo"):
            var = tk.StringVar(value="" if value is None else str(value))
            widget = tb.Combobox(cell, textvariable=var, values=spec.get("options", []),
                                 state="readonly" if kind == "readonly_combo" else "normal")
            widget.bind("<<ComboboxSelected>>", lambda _e, k=key: self._changed(k))
        elif kind == "date":
            widget = DatePicker(cell, value=value, allow_empty=spec.get("allow_empty", False),
                                on_change=lambda k=key: self._changed(k), style_name="Card.TFrame")
            var = widget.variable
        elif kind == "text":
            var = None
            palette = ThemeManager.palette()
            widget = tk.Text(cell, autostyle=False, height=spec.get("height", 3), wrap="word", font=font(10),
                             relief="flat", bd=0, bg=palette["colors"]["inputbg"],
                             fg=palette["colors"]["inputfg"], insertbackground=palette["colors"]["fg"],
                             highlightthickness=1, highlightbackground=palette["colors"]["border"],
                             highlightcolor=config.TEAL, padx=6, pady=4)
            if value:
                widget.insert("1.0", str(value))
        elif kind == "file":
            var = tk.StringVar(value=value or "")
            widget = tb.Frame(cell, style="Card.TFrame")
            tb.Entry(widget, textvariable=var, state="readonly").pack(side=LEFT, fill=X, expand=YES)
            tb.Button(widget, text="Browse", bootstyle="secondary-outline",
                      command=lambda v=var, s=spec: self._browse(v, s)).pack(side=LEFT, padx=(4, 0))
            tb.Button(widget, text="Clear", bootstyle="link",
                      command=lambda v=var: v.set("")).pack(side=LEFT)
        elif kind == "info":
            var = tk.StringVar(value=value or "")
            widget = tb.Label(cell, textvariable=var, style="CardMuted.TLabel", wraplength=560,
                              justify=LEFT)
        else:
            raise ValueError(f"Unknown field type {kind}")
        widget.pack(fill=X)
        if spec.get("hint"):
            tb.Label(cell, text=spec["hint"], style="CardSmall.TLabel").pack(anchor="w", pady=(2, 0))
        self.widgets[key] = widget
        self.variables[key] = var

    def _browse(self, variable, spec):
        from tkinter import filedialog
        path = filedialog.askopenfilename(parent=self, title=spec["label"],
                                          filetypes=spec.get("filetypes", [("All files", "*.*")]))
        if path:
            variable.set(path)

    def _changed(self, key):
        if self.on_change:
            self.on_change(key, self)

    def _center(self, width):
        """Position only (no fixed height) so the dialog can grow if a field
        such as the doctor-availability note gets longer."""
        self.update_idletasks()
        height = self.winfo_reqheight()
        parent = self.master
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + max(10, (parent.winfo_height() - height - 60) // 2)
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    # ------------------------------------------------------------------
    def get(self, key):
        spec = self.fields[key]
        if spec.get("type") == "text":
            return self.widgets[key].get("1.0", END).strip()
        return self.variables[key].get().strip()

    def set(self, key, value):
        if self.fields[key].get("type") == "text":
            self.widgets[key].delete("1.0", END)
            self.widgets[key].insert("1.0", value or "")
        else:
            self.variables[key].set(value or "")

    def set_options(self, key, options):
        self.widgets[key].configure(values=options)

    def values(self):
        return {key: self.get(key) for key in self.fields if self.fields[key].get("type") != "info"}

    def _submit(self):
        self.error_label.configure(text="")
        if not self.on_submit:
            self.destroy()
            return
        try:
            self.result = self.on_submit(self.values())
        except (ValidationError, DatabaseError, ValueError) as error:
            self.error_label.configure(text=str(error))
            return
        except Exception as error:
            self.error_label.configure(text=f"Unexpected error: {error}")
            return
        self.destroy()


def card_check(master, text, variable, value=None, radio=False, command=None):
    """Check/radio button drawn on the card background. Plain tk widgets are
    used because custom ttk styles for these widgets clash with ttkbootstrap
    when the theme is switched at run time."""
    palette = ThemeManager.palette()
    options = dict(text=text, variable=variable, bg=palette["card"], fg=palette["colors"]["fg"],
                   activebackground=palette["card"], activeforeground=palette["colors"]["fg"],
                   selectcolor=palette["colors"]["inputbg"], font=font(10), highlightthickness=0,
                   bd=0, command=command)
    if radio:
        return tk.Radiobutton(master, autostyle=False, value=value, **options)
    return tk.Checkbutton(master, autostyle=False, **options)


def scrollable_text(master, height=6):
    palette = ThemeManager.palette()
    text = tk.Text(master, autostyle=False, height=height, wrap="word", font=font(9), relief="flat",
                   bg=palette["card"], fg=palette["colors"]["fg"], bd=0, highlightthickness=0)
    return text


def labeled(master, text, widget_factory, style="Card.TFrame"):
    """Small helper for filter bars: label above a widget."""
    box = tb.Frame(master, style=style)
    tb.Label(box, text=text, style="CardSmall.TLabel" if style == "Card.TFrame" else "Muted.TLabel").pack(
        anchor="w")
    widget = widget_factory(box)
    widget.pack(fill=X)
    return box, widget


__all__ = ["load_icon", "load_image", "PageHeader", "Card", "StatCard", "DataTable", "DatePicker",
           "FormDialog", "run_safely", "labeled", "font", "Y"]
