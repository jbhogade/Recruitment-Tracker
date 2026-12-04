@echo off
REM ==========================================================================
REM File : run_server_network.bat
REM What : Starts the portal so that other office PCs can open it (port 8012).
REM        Same as:  run_server.bat network
REM ==========================================================================

REM -------------- Start Code for Network start -----------------
call "%~dp0run_server.bat" network
REM -------------- End of the code ------------------------------
