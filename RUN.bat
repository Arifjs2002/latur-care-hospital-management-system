@echo off
REM ======================================================================
REM  Latur Care - Smart Hospital Management System  |  Start the application
REM  Run INSTALL.bat once before using this file.
REM ======================================================================
setlocal EnableExtensions
cd /d "%~dp0"

REM Preferred: the private environment created by INSTALL.bat (no console window)
if exist ".venv\Scripts\pythonw.exe" (
    start "Latur Care" ".venv\Scripts\pythonw.exe" "%~dp0main.py"
    exit /b 0
)

REM Fallback: system Python (main.py explains any missing library)
echo  The .venv folder was not found - trying the system Python...
echo  ^(If the application does not open, run INSTALL.bat first.^)
py -3 --version >nul 2>&1
if not errorlevel 1 (
    py -3 "%~dp0main.py"
    goto :end
)
python --version >nul 2>&1
if not errorlevel 1 (
    python "%~dp0main.py"
    goto :end
)
echo.
echo  [ERROR] Python was not found. Please run INSTALL.bat first.

:end
if errorlevel 1 pause
