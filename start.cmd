@echo off
cd /d "%~dp0"
if not exist env\Scripts\python.exe call setup.cmd
if errorlevel 1 exit /b 1
env\Scripts\python.exe -u classroom.py --open
if errorlevel 1 pause
