@echo off
rem Runs the Softcard tests on this PC. Needs Docker Desktop, nothing else.
rem
rem   run_tests.cmd            everything (about 3 minutes)
rem   run_tests.cmd browser    only the browser tests: editor and checkout (about 1 minute)
rem   run_tests.cmd app        only the other tests
rem
rem It uses its own empty database and removes it at the end. Your local copy of
rem Softcard, its accounts and its profiles are not touched.
setlocal
cd /d "%~dp0"

set "MODULES="
if "%~1"=="" set "MODULES=test_app test_browser"
if /i "%~1"=="browser" set "MODULES=test_browser"
if /i "%~1"=="app" set "MODULES=test_app"
if not defined MODULES (
  echo Use: run_tests.cmd, run_tests.cmd browser or run_tests.cmd app
  exit /b 2
)

set "CODE=1"
docker info >nul 2>&1
if errorlevel 1 (
  echo Docker isn't running. Start Docker Desktop, wait until it is ready, then try again.
  goto end
)

echo Preparing. The first time this downloads a browser and takes a few minutes.
docker build -q -t softcard-tests -f tests/Dockerfile . >nul
if errorlevel 1 (
  echo The test image could not be built. See the message above.
  goto end
)

rem Left over if an earlier run was stopped half way.
docker rm -fv softcard-tests-run softcard-tests-db >nul 2>&1
docker network rm softcard-tests >nul 2>&1
if exist test-pictures rmdir /s /q test-pictures

docker network create softcard-tests >nul
if errorlevel 1 goto clean
docker run -d --name softcard-tests-db --network softcard-tests --tmpfs /var/lib/postgresql/data -e POSTGRES_PASSWORD=test postgres:17-alpine -c fsync=off >nul
if errorlevel 1 goto clean

docker run --rm --init --ipc=host --name softcard-tests-run --network softcard-tests -v "%CD%:/src" -w /src ^
  -e BROWSER_TESTS=1 -e BROWSER_SHOTS=/src/test-pictures ^
  -e TEST_DATABASE_URL=postgresql://postgres:test@softcard-tests-db:5432/postgres ^
  softcard-tests python tests/run_parallel.py 6 %MODULES%
set "CODE=%ERRORLEVEL%"

:clean
docker rm -fv softcard-tests-run softcard-tests-db >nul 2>&1
docker network rm softcard-tests >nul 2>&1
echo.
if "%CODE%"=="0" (
  echo ALL TESTS PASSED
) else (
  echo SOMETHING FAILED. The reason is shown above.
  if exist test-pictures echo Pictures of the pages that failed are in the folder test-pictures.
)

:end
rem Keep the window open when the file was double-clicked.
echo %CMDCMDLINE% | "%SystemRoot%\System32\find.exe" /i "run_tests.cmd"" """ >nul && pause
exit /b %CODE%
