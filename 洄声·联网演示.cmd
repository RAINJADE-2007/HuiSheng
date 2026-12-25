@echo off
setlocal
cd /d "%~dp0"
set "KEY_OPTION=--configured-key"
if defined MEMORAX_API_KEY set "KEY_OPTION="
python -B -X utf8 demo_server.py --cloud %KEY_OPTION% --allow-trial
if errorlevel 1 pause
endlocal
