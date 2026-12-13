# ==========================================================================
# File : tools/create_database.py
# What : Creates the empty SQL Server database "RecruitmentTracker-v1-0" (once)
#        and saves the working server name in data/db_server.txt, so the portal
#        can find the same SQL Server at start-up.
# Use  : python tools/create_database.py
#        Then: python manage.py migrate   and   python manage.py initdb
# Note : The password is never written to a file. Use the environment variables
#        RT_DB_SERVER / RT_DB_USER / RT_DB_PASSWORD / RT_DB_DRIVER.
#        Windows account (Trusted_Connection) is used when RT_DB_USER is empty.
# ==========================================================================

#-------------- Start Code for Imports and settings -----------------
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else PROJECT / "data"

ENGINE = os.environ.get("RT_DB_ENGINE", "sqlserver").strip().lower()
DB_NAME = os.environ.get("RT_DB_NAME", "RecruitmentTracker-v1-0").strip()
CHOSEN_SERVER = os.environ.get("RT_DB_SERVER", "").strip()
DB_USER = os.environ.get("RT_DB_USER", "").strip()
DB_PASSWORD = os.environ.get("RT_DB_PASSWORD", "")
DRIVER = os.environ.get("RT_DB_DRIVER", "ODBC Driver 18 for SQL Server").strip()
TRUST_CERT = os.environ.get("RT_DB_TRUST_CERT", "yes").strip()
TIMEOUT = os.environ.get("RT_DB_CONNECT_TIMEOUT", "15").strip()
#-------------- End of the code ------------------------------


#-------------- Start Code for Connection helpers -----------------
def connection_string(server, database="master"):
    parts = [
        f"DRIVER={{{DRIVER}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        f"TrustServerCertificate={TRUST_CERT}",
        f"Connection Timeout={TIMEOUT}",
    ]
    if DB_USER:
        parts.append(f"UID={DB_USER}")
        parts.append(f"PWD={DB_PASSWORD}")
    else:
        parts.append("Trusted_Connection=yes")
    return ";".join(parts)


def servers_to_try():
    """Try the address the person gave first, otherwise the usual local names."""
    if CHOSEN_SERVER:
        return [CHOSEN_SERVER]
    names = ["localhost", "(local)"]
    if os.name == "nt":
        names = [".\\SQLEXPRESS", "localhost\\SQLEXPRESS", "localhost", "(local)"]
    return names


def quote_name(name):
    return "[" + name.replace("]", "]]") + "]"
#-------------- End of the code ------------------------------


#-------------- Start Code for Create the database -----------------
def main():
    if ENGINE == "none":
        print("RT_DB_ENGINE=none: the portal uses the JSON files. No SQL Server database is needed.")
        return 0
    if ENGINE == "sqlite":
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        print("RT_DB_ENGINE=sqlite: the database file is created by 'python manage.py migrate'.")
        return 0

    try:
        import pyodbc
    except ImportError:
        print("pyodbc is not installed. Run: pip install -r requirements.txt")
        return 1

    last_error = None
    for server in servers_to_try():
        try:
            connection = pyodbc.connect(connection_string(server), autocommit=True)
        except pyodbc.Error as error:
            last_error = error
            print(f"  cannot open {server}: {str(error).splitlines()[0]}")
            continue

        with connection.cursor() as cursor:
            exists = cursor.execute("SELECT DB_ID(?)", DB_NAME).fetchone()[0]
            if exists is None:
                cursor.execute(f"CREATE DATABASE {quote_name(DB_NAME)}")
                print(f"Database {DB_NAME} created on {server}.")
            else:
                print(f"Database {DB_NAME} already exists on {server}.")
        connection.close()

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        (DATA_DIR / "db_server.txt").write_text(server + "\n", encoding="utf-8")
        print(f"Server saved in {DATA_DIR / 'db_server.txt'} (the portal reads it at start-up).")
        print("Next: python manage.py migrate   then   python manage.py initdb")
        return 0

    print("Could not reach any SQL Server.")
    print("Check that the SQL Server service is running, then set the address, for example:")
    print("  set RT_DB_SERVER=.\\SQLEXPRESS")
    if DB_USER:
        print("The SQL login in RT_DB_USER was refused; check RT_DB_USER / RT_DB_PASSWORD.")
    else:
        print("The Windows account was refused; check that it can open the SQL Server.")
    if last_error:
        print("Last error:", str(last_error).splitlines()[0])
    return 1
#-------------- End of the code ------------------------------


if __name__ == "__main__":
    sys.exit(main())
