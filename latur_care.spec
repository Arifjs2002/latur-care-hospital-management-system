# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build recipe for Latur Care (used by BUILD_EXE.bat).
#   pyinstaller latur_care.spec --noconfirm --clean
# Output: dist\LaturCare\LaturCare.exe  (one-folder build: faster start-up
# and more reliable than a single-file EXE). The database, backups and
# reports are created next to LaturCare.exe on first launch.

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("assets", "assets"),
    ("database/schema.sql", "database"),
    ("LICENSE", "."),
    ("ORIGINAL_ATTRIBUTION.md", "."),
]
datas += collect_data_files("ttkbootstrap")

hiddenimports = [
    "PIL._tkinter_finder",
    "matplotlib.backends.backend_tkagg",
    "matplotlib.backends.backend_agg",
] + collect_submodules("ttkbootstrap")

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pytest", "IPython", "notebook", "PyQt5", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="LaturCare",
    icon="assets/latur_care.ico",
    console=False,
    debug=False,
    strip=False,
    upx=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="LaturCare",
)
