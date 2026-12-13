@echo off
REM ==========================================================================
REM File : database\Setup-RecruitmentTracker-v1-0.bat
REM What : One-time SQL Server setup for the Recruitment Tracker:
REM        1. installs the Python packages (mssql-django, pyodbc)
REM        2. finds the SQL Server and creates the empty database
REM        3. makes the tables (migrate) and the first Admin login (initdb)
REM        Run it once, then start the portal with run_server.bat
REM Note : The password is never saved. Use the variables below or the ones
REM        already set on the PC. Empty RT_DB_USER = Windows account.
REM ==========================================================================

REM -------------- Start Code for Settings you may change -----------------
set RT_DB_NAME=RecruitmentTracker-v1-0
REM The tool tries the usual local SQL Server addresses if this is not set:
REM set RT_DB_SERVER=.\SQLEXPRESS
REM SQL login instead of the Windows account:
REM set RT_DB_USER=sa
REM set RT_DB_PASSWORD=change-me
REM set RT_DB_DRIVER=ODBC Driver 18 for SQL Server
REM First Admin login (a random password is printed if this is not set):
REM set RT_ADMIN_USER=admin
REM set RT_ADMIN_PASSWORD=change-me-please
REM Add the 34 demo candidates as well:
REM set RT_SEED_DEMO=1
REM -------------- End of the code ------------------------------


REM -------------- Start Code for Running the setup -----------------
cd /d "%~dp0.."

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

echo Installing the Python packages (includes mssql-django and pyodbc)...
pip install -r requirements.txt --quiet
if errorlevel 1 goto failed

echo.
echo Creating the SQL Server database...
python tools\create_database.py
if errorlevel 1 goto failed

echo.
echo Creating the tables...
python manage.py migrate --noinput
if errorlevel 1 goto failed

echo.
echo Creating the first Admin login...
python manage.py initdb --noinput
if errorlevel 1 goto failed

echo.
echo Setup finished. Start the portal with run_server.bat (or run_server_network.bat).
pause
exit /b 0

:failed
echo.
echo Setup stopped because a step failed. Read the message above.
echo If SQL Server is not installed yet, install SQL Server Express and the
echo "ODBC Driver 18 for SQL Server", then run this file again.
pause
exit /b 1
REM -------------- End of the code ------------------------------
