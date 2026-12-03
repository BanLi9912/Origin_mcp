@echo off
"%~dp0.venv\Scripts\python.exe" "%~dp0diagnose.py" %*
exit /b %errorlevel%
