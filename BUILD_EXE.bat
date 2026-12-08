@echo off
REM ======================================================================
REM  Latur Care - build a standalone Windows application with PyInstaller
REM  Requirements: run INSTALL.bat first (internet needed for PyInstaller).
REM  Output:       dist\LaturCare\LaturCare.exe   (copy the WHOLE LaturCare
REM                folder - the EXE needs the _internal folder beside it)
REM ======================================================================
setlocal EnableExtensions
title Latur Care - Build EXE
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo  [ERROR] Please run INSTALL.bat first.
    pause
    exit /b 1
)
set "VENV_PY=.venv\Scripts\python.exe"

echo  [1/3] Installing PyInstaller...
"%VENV_PY%" -m pip install "pyinstaller>=6.0" --disable-pip-version-check -q
if errorlevel 1 (
    echo  [ERROR] Could not install PyInstaller. Check the internet connection.
    pause
    exit /b 1
)

echo  [2/3] Building ^(2-5 minutes^)...
"%VENV_PY%" -m PyInstaller latur_care.spec --noconfirm --clean
if errorlevel 1 (
    echo  [ERROR] Build failed. See the messages above.
    pause
    exit /b 1
)

echo  [3/3] Done.
echo.
echo  Application folder:  %~dp0dist\LaturCare
echo  Start it with:       dist\LaturCare\LaturCare.exe
echo.
echo  The EXE creates its own data, backups and reports folders next to it,
echo  with fresh demo data. Copy the whole dist\LaturCare folder to share it.
echo.
pause
