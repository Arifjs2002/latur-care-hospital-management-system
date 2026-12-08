"""
theme_manager.py
----------------
Registers the Latur Care brand themes (light + dark) with ttkbootstrap,
applies extra widget styles, and remembers the user's choice in
data/config.json (feature kept from the original project, re-designed).
"""

import json
import os

from ttkbootstrap.style import ThemeDefinition

import config

LIGHT_THEME = "laturcare"
DARK_THEME = "laturcare-dark"

THEMES = {
    LIGHT_THEME: {
        "type": "light",
        "colors": {
            "primary": config.TEAL, "secondary": config.SLATE_500, "success": config.SUCCESS,
            "info": config.BLUE, "warning": config.WARNING, "danger": config.DANGER,
            "light": config.LIGHT_BG, "dark": config.NAVY, "bg": config.LIGHT_BG, "fg": config.NAVY,
            "selectbg": config.TEAL, "selectfg": config.WHITE, "border": config.SLATE_300,
            "inputfg": config.NAVY, "inputbg": config.WHITE, "active": config.SLATE_200,
        },
        "card": config.WHITE, "muted": config.SLATE_500, "heading_bg": "#E8EEF5", "stripe": "#F8FAFC",
    },
    DARK_THEME: {
        "type": "dark",
        "colors": {
            "primary": config.TEAL, "secondary": "#475569", "success": "#22C55E",
            "info": "#3B82F6", "warning": config.WARNING, "danger": "#EF4444",
            "light": config.NAVY_LIGHT, "dark": "#020617", "bg": config.NAVY, "fg": "#E2E8F0",
            "selectbg": config.TEAL, "selectfg": config.WHITE, "border": "#334155",
            "inputfg": "#E2E8F0", "inputbg": config.NAVY_LIGHT, "active": "#334155",
        },
        "card": config.NAVY_LIGHT, "muted": config.SLATE_400, "heading_bg": "#273449", "stripe": "#172033",
    },
}


class ThemeManager:
    current = LIGHT_THEME

    # -------------------- saved preference --------------------
    @staticmethod
    def _read_config():
        try:
            with open(config.CONFIG_PATH, "r", encoding="utf-8") as config_file:
                return json.load(config_file)
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _write_config(data):
        os.makedirs(os.path.dirname(config.CONFIG_PATH), exist_ok=True)
        with open(config.CONFIG_PATH, "w", encoding="utf-8") as config_file:
            json.dump(data, config_file, indent=2)

    @classmethod
    def get_saved_theme(cls):
        theme = cls._read_config().get("theme", LIGHT_THEME)
        return theme if theme in THEMES else LIGHT_THEME

    @classmethod
    def save_theme(cls, theme_name):
        data = cls._read_config()
        data["theme"] = theme_name
        cls._write_config(data)

    @classmethod
    def is_dark(cls):
        return cls.current == DARK_THEME

    @classmethod
    def palette(cls):
        """Extra colours (card background, muted text...) for the active theme."""
        return THEMES[cls.current]

    # -------------------- applying themes --------------------
    @classmethod
    def register_themes(cls, style):
        for name, spec in THEMES.items():
            if name not in style.theme_names():
                style.register_theme(ThemeDefinition(name, spec["colors"], spec["type"]))

    @classmethod
    def apply(cls, style, theme_name):
        cls.register_themes(style)
        cls.current = theme_name if theme_name in THEMES else LIGHT_THEME
        style.theme_use(cls.current)
        cls._configure_custom_styles(style)

    @classmethod
    def _configure_custom_styles(cls, style):
        spec = THEMES[cls.current]
        colors = spec["colors"]
        card, muted, fg, bg = spec["card"], spec["muted"], colors["fg"], colors["bg"]
        family = config.FONT_FAMILY

        style.configure(".", font=(family, 10))
        style.configure("Card.TFrame", background=card)
        style.configure("Card.TLabel", background=card, foreground=fg, font=(family, 10))
        style.configure("CardMuted.TLabel", background=card, foreground=muted, font=(family, 9))
        style.configure("CardTitle.TLabel", background=card, foreground=fg, font=(family, 11, "bold"))
        style.configure("CardValue.TLabel", background=card, foreground=fg, font=(family, 19, "bold"))
        style.configure("CardSmall.TLabel", background=card, foreground=muted, font=(family, 8))
        style.configure("CardBold.TLabel", background=card, foreground=fg, font=(family, 10, "bold"))
        style.configure("PageTitle.TLabel", background=bg, foreground=fg, font=(family, 17, "bold"))
        style.configure("PageSub.TLabel", background=bg, foreground=muted, font=(family, 9))
        style.configure("Muted.TLabel", foreground=muted, font=(family, 9))
        style.configure("FieldLabel.TLabel", background=card, foreground=fg, font=(family, 9, "bold"))
        style.configure("Error.TLabel", background=card, foreground=colors["danger"], font=(family, 9, "bold"))

        style.configure("Treeview", rowheight=30, font=(family, 9), background=card,
                        fieldbackground=card, foreground=fg, borderwidth=0)
        style.configure("Treeview.Heading", font=(family, 9, "bold"), background=spec["heading_bg"],
                        foreground=fg, relief="flat", padding=(6, 6))
        style.map("Treeview.Heading", background=[("active", colors["active"])])
        style.map("Treeview", background=[("selected", colors["selectbg"])],
                  foreground=[("selected", colors["selectfg"])])
        style.configure("TNotebook.Tab", padding=(14, 6), font=(family, 9, "bold"))
        style.configure("TButton", font=(family, 9, "bold"), padding=(12, 6))
        style.configure("TEntry", padding=6)
        style.configure("TCombobox", padding=5)
