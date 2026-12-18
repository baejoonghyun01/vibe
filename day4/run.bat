@echo off
rem Weekly scheduled task (Mon 09:00): collect notices -> build report. Log: run_log.txt
cd /d "%~dp0"
"C:\Users\kkmg0\AppData\Local\Python\bin\python.exe" "%~dp0run_weekly.py"
exit /b %errorlevel%
