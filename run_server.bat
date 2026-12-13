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
REM set RT_DATA_DIR=D:\RecruitmentData   keeps documents and settings outside the project folder
REM set RT_DB_SERVER=.\SQLEXPRESS        SQL Server address (else data\db_server.txt / localhost)
REM set RT_DB_USER=sa                    SQL login (empty = this Windows account)
REM set RT_DB_PASSWORD=change-me         password for RT_DB_USER (never saved)
REM set RT_DB_ENGINE=none                JSON fallback, no database and no login (testing only)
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

if /I "%RT_DB_ENGINE%"=="none" goto database_ready
python manage.py migrate --check >nul 2>nul
if errorlevel 1 (
    echo.
    echo The database is not ready. Run database\Setup-RecruitmentTracker-v1-0.bat once
    echo (it creates the database, the tables and the first Admin login), then start this file again.
    pause
    exit /b 1
)
:database_ready

echo.
if "%RT_HOST%"=="0.0.0.0" (
    echo Portal is starting for the WHOLE OFFICE NETWORK on port %RT_PORT%.
    echo Other PCs open  http://THIS-PC-IP:%RT_PORT%   - this PC's address(es):
    ipconfig | findstr /C:"IPv4"
    echo Sign in with your HR account. Candidate data and documents are only shown to signed-in users.
) else (
    echo Portal is starting. Open  http://127.0.0.1:%RT_PORT%  in your browser.
    echo Sign in with the account made by database\Setup-RecruitmentTracker-v1-0.bat.
)
echo Press CTRL+C in this window to stop it.
echo.
python manage.py runserver %RT_HOST%:%RT_PORT%
REM -------------- End of the code ------------------------------
