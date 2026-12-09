@echo off
rem Probe: exit 0 when the file or folder exists, 1 otherwise.
rem Usage: file_exists.bat <path>
if exist "%~1" (exit /b 0) else (exit /b 1)
