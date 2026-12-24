@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
fc /b requirements.txt ".venv\ready.txt" >nul 2>nul
if not errorlevel 1 goto run
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m venv .venv
) else (
  python -m venv .venv
)
if errorlevel 1 goto nopython
echo Installing, please wait...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt ".venv\ready.txt" >nul
:run
".venv\Scripts\python.exe" -m xxt %*
pause
exit /b
:nopython
echo Python 3.10+ not found. Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
pause
exit /b 1
:failed
echo Install failed. Check the network and run start.bat again.
pause
exit /b 1
