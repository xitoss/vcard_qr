@echo off
rem Softcard release check: uses a throw-away copy of the app page by page and
rem writes a report with pictures. Needs Docker Desktop, nothing else.
rem
rem   release-check\run.cmd                 everything (about 10 minutes)
rem   release-check\run.cmd public,admin    only some parts (see FLOWS in check.py)
rem
rem Your local copy of Softcard and the live site are not touched. The report is
rem in release-check\reports\<date and time>\index.html
setlocal
cd /d "%~dp0"

docker info >nul 2>&1
if errorlevel 1 (
  echo Docker isn't running. Start Docker Desktop, wait until it is ready, then try again.
  exit /b 1
)

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HH-mm"') do set "REPORT_NAME=%%i"
set "ONLY=%~1"

echo Building and starting the test copy. The first time this takes a few minutes.
docker compose down -v --remove-orphans >nul 2>&1
docker compose up --build --abort-on-container-exit --exit-code-from check --attach check
set "CODE=%errorlevel%"
docker compose down -v --remove-orphans >nul 2>&1

if exist "reports\%REPORT_NAME%\index.html" (
  echo.
  echo Report: %~dp0reports\%REPORT_NAME%\index.html
  start "" "reports\%REPORT_NAME%\index.html"
) else (
  echo No report was written. See the messages above.
)
exit /b %CODE%
