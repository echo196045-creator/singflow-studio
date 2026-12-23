@echo off
cd /d "%~dp0"
if not exist env\Scripts\python.exe (
  py -3.13 -m venv env || python -m venv env || goto error
)
env\Scripts\python.exe -m pip install -r requirements.txt || goto error
env\Scripts\python.exe fetch_model.py || goto error
env\Scripts\python.exe -m unittest || goto error
echo Ready. Run start.cmd to open SingFlow.
exit /b 0
:error
echo Setup failed. Check Python 3.13 and your network.
pause
exit /b 1
