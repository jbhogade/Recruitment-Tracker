-- ==========================================================================
-- File : database/RecruitmentTracker-v1-0.sql
-- What : Creates the empty database used by the Recruitment Tracker.
-- Use  : run once as a SQL Server administrator (SSMS, or on the server):
--            sqlcmd -S .\SQLEXPRESS -E -i database\RecruitmentTracker-v1-0.sql
--        Then, in the project folder:
--            python manage.py migrate
--            python manage.py initdb
-- Note : This script only creates the database. All tables are made by
--        "python manage.py migrate", so they always match the program.
-- ==========================================================================

-- -------------- Start Code for Create the database -----------------
IF DB_ID(N'RecruitmentTracker-v1-0') IS NULL
BEGIN
    CREATE DATABASE [RecruitmentTracker-v1-0];
    PRINT 'Database RecruitmentTracker-v1-0 created.';
END
ELSE
BEGIN
    PRINT 'Database RecruitmentTracker-v1-0 already exists.';
END
GO
-- -------------- End of the code ------------------------------
