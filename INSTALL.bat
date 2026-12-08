@echo off
REM ======================================================================
REM  Latur Care - Smart Hospital Management System  |  Installer (v1.0.0)
REM  Creates a private Python environment (.venv) inside this folder and
REM  installs the libraries listed in requirements.txt.
REM  Internet is needed ONLY while this installer runs.
REM ======================================================================
setlocal EnableExtensions
title Latur Care - Installer
cd /d "%~dp0"

echo.
echo  ==========================================================
echo     LATUR CARE - Smart Hospital Management System v1.0.0
echo     Installer
echo  ==========================================================
echo.

REM ---- 1. Find Python (prefer the "py" launcher) ----------------------
set "PYTHON="
py -3 --version >nul 2>&1 && set "PYTHON=py -3"
if not defined PYTHON (
    python --version >nul 2>&1 && set "PYTHON=python"
)
if not defined PYTHON goto :no_python

for /f "delims=" %%v in ('%PYTHON% --version 2^>^&1') do set "PYVER=%%v"
echo  [1/5] Found %PYVER%

%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if errorlevel 1 goto :old_python

REM ---- 2. Check Tkinter --------------------------------------------------
%PYTHON% -c "import tkinter" >nul 2>&1
if errorlevel 1 goto :no_tk
echo  [2/5] Tkinter is available

REM ---- 3. Create the private environment ------------------------------
if exist ".venv\Scripts\python.exe" (
    echo  [3/5] Using existing environment .venv
) else (
    echo  [3/5] Creating environment .venv  ^(about 30 seconds^)...
    %PYTHON% -m venv .venv
    if errorlevel 1 goto :venv_failed
)
set "VENV_PY=.venv\Scripts\python.exe"

REM ---- 4. Install libraries -------------------------------------------
echo  [4/5] Installing libraries ^(needs internet, 1-5 minutes^)...
"%VENV_PY%" -m pip install --upgrade pip --disable-pip-version-check -q >nul 2>&1
"%VENV_PY%" -m pip install -r requirements.txt --disable-pip-version-check
if errorlevel 1 goto :pip_failed

REM ---- 5. Verify ------------------------------------------------------
"%VENV_PY%" -c "import ttkbootstrap, PIL, reportlab, matplotlib, sqlite3, tkinter" >nul 2>&1
if errorlevel 1 goto :verify_failed
echo  [5/5] All libraries verified

echo.
echo  ==========================================================
echo     INSTALLATION COMPLETE
echo  ==========================================================
echo     Start the application:  double-click RUN.bat
echo.
echo     Demo login   Username: admin
echo                  Password: Admin@123
echo.
echo     The database and demo data are created automatically
echo     the first time the application starts.
echo  ==========================================================
echo.
pause
exit /b 0

:no_python
echo  [ERROR] Python was not found on this computer.
echo.
echo   1. Download Python 3.12 ^(64-bit^) from https://www.python.org/downloads/
echo   2. During setup TICK "Add python.exe to PATH" and keep "tcl/tk and IDLE" ticked.
echo   3. Close this window and run INSTALL.bat again.
echo.
echo   Note: if typing "python" opens the Microsoft Store, install Python from
echo   python.org instead, or turn off the "App execution aliases" for python.
goto :fail

:old_python
echo  [ERROR] %PYVER% is too old. Latur Care needs Python 3.9 or newer
echo          ^(3.10 - 3.13 recommended^). Install Python 3.12 from python.org.
goto :fail

:no_tk
echo  [ERROR] Python is installed without Tkinter.
echo          Re-run the Python installer, choose "Modify" and tick "tcl/tk and IDLE".
goto :fail

:venv_failed
echo  [ERROR] Could not create the .venv folder.
echo          Move the Latur Care folder to Desktop or Documents ^(not inside the ZIP,
echo          not in Program Files^) and run INSTALL.bat again.
goto :fail

:pip_failed
echo.
echo  [ERROR] Library installation failed.
echo          - Check the internet connection ^(college Wi-Fi may block pip; try a mobile hotspot^).
echo          - Then run INSTALL.bat again. It is safe to run it more than once.
goto :fail

:verify_failed
echo  [ERROR] Libraries were installed but could not be loaded.
echo          Delete the .venv folder and run INSTALL.bat again.
goto :fail

:fail
echo.
pause
exit /b 1
