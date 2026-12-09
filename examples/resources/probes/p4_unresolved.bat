@echo off
rem Probe: the exit code is how many files under <path> still need resolving.
rem Usage: p4_unresolved.bat <port> <user> <workspace> <depot path>
set COUNT=0
for /f %%N in ('p4 -p %1 -u %2 -c %3 resolve -n "%~4" 2^>nul ^| find /c " - "') do set COUNT=%%N
exit /b %COUNT%
