@echo off
cd /d "%~dp0"
py -3 serve.py --offline
if errorlevel 1 pause
