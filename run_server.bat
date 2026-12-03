@echo off
REM ==========================================================================
REM File : run_server.bat
REM What : One-click start for Recruitment Tracker on Windows.
REM        run_server.bat            -> only this PC can open it   (http://127.0.0.1:8000)
REM        run_server.bat network    -> other office PCs can open it (port 8012)
REM        (or just double-click run_server_network.bat)
REM        First run creates the virtual environment and installs the packages.
REM ==========================================================================

REM -------------- Start Code for Settings you may change -----------------
set RT_HOST=127.0.0.1
set RT_PORT=8000
if /I "%1"=="network" (
    set RT_HOST=0.0.0.0
    set RT_PORT=8012
)
REM Optional (remove the word REM to use):
REM set RT_DEBUG=0                       hides technical error pages (recommended for the HR team)
REM set RT_DATA_DIR=D:\RecruitmentData   keeps candidates and documents outside the project folder
REM -------------- End of the code ------------------------------


REM -------------- Start Code for Starting the portal -----------------
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.10 or newer from python.org
    echo and tick "Add python.exe to PATH" during the installation.
    pause
    exit /b 1
)

if not exist "venv\Scripts\activate.bat" (
    echo Creating virtual environment...
    python -m venv venv
)

call venv\Scripts\activate.bat
pip install -r requirements.txt --quiet

echo.
if "%RT_HOST%"=="0.0.0.0" (
    echo Portal is starting for the WHOLE OFFICE NETWORK on port %RT_PORT%.
    echo Other PCs open  http://THIS-PC-IP:%RT_PORT%   - this PC's address(es):
    ipconfig | findstr /C:"IPv4"
    echo There is no login yet: everyone who can reach this PC can see all candidate data and documents.
) else (
    echo Portal is starting. Open  http://127.0.0.1:%RT_PORT%  in your browser.
)
echo Press CTRL+C in this window to stop it.
echo.
python manage.py runserver %RT_HOST%:%RT_PORT%
REM -------------- End of the code ------------------------------
