@echo off
"%~dp0.venv\Scripts\python.exe" "%~dp0origin_mcp_server.py"
exit /b %errorlevel%
