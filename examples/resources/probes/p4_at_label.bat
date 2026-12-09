@echo off
rem Probe: exit 0 when syncing <path>@<label> would change nothing, 1 otherwise.
rem Usage: p4_at_label.bat <port> <user> <workspace> <depot path> <label>
p4 -p %1 -u %2 -c %3 sync -n "%~4@%~5" 2>&1 | findstr /C:" - updating " /C:" - added as " /C:" - deleted as " /C:" - refreshing " /C:" - replacing " >nul
if errorlevel 1 (exit /b 0) else (exit /b 1)
