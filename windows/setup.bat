@echo off
REM ---------------------------------------------------------------
REM  DeckDrop - one-time setup for Windows
REM  1. Creates a private Python environment in .venv (nothing is
REM     installed system-wide) and installs the packages into it.
REM  2. Builds "DeckDrop.exe" with the C# compiler that ships
REM     inside Windows (.NET Framework 4).
REM  NOTE: this script is a best guess. It was tested on one PC
REM  (Windows 11, Python 3.14, Chrome installed). If a step fails,
REM  follow the manual steps in README.md instead.
REM  DECKDROP_UNATTENDED=1 (set when DeckDrop updates itself) skips the pauses.
REM ---------------------------------------------------------------
setlocal
cd /d "%~dp0"
set "FROMAPP="
if /i "%~1"=="/fromapp" set "FROMAPP=1"

echo.
echo === DeckDrop setup ===
echo.

REM Find Python: prefer the "py" launcher, fall back to "python".
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo [!] Python was not found.
  echo     Install Python 3.10 or newer from https://www.python.org/downloads/
  echo     and tick "Add python.exe to PATH" during install. Then run this again.
  goto :fail
)
%PY% --version

if not exist ".venv\Scripts\python.exe" (
  echo Creating .venv ...
  %PY% -m venv .venv || goto :fail
)

echo Installing packages (python-pptx, playwright, pillow, pywebview) ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :fail

REM The app uses Google Chrome to capture slides. If Chrome is missing,
REM download Playwright's own Chromium instead (about 150 MB, per user).
set "CHROME="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME=1"
if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "CHROME=1"
if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "CHROME=1"
if defined CHROME (
  echo Google Chrome found. Skipping the Chromium download.
) else (
  echo Google Chrome not found. Downloading Playwright Chromium ...
  ".venv\Scripts\python.exe" -m playwright install chromium || goto :fail
)

REM When the exe itself started setup, it is running and can't be rebuilt.
if defined FROMAPP goto :done

set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
  echo [!] The .NET Framework 4 C# compiler was not found, so the exe was not built.
  echo     You can still start the app with: .venv\Scripts\pythonw.exe app.py
  goto :fail
)
echo Building "DeckDrop.exe" ...
"%CSC%" /nologo /target:winexe /optimize+ /platform:anycpu /out:"DeckDrop.exe" ^
  /win32icon:app.ico /r:System.dll /r:System.Windows.Forms.dll src\Launcher.cs || goto :fail

:done
echo.
echo Setup finished. Double-click "DeckDrop.exe" to start the app.
echo.
if not defined FROMAPP if not defined DECKDROP_UNATTENDED pause
exit /b 0

:fail
echo.
echo [!] Setup failed. See the message above, or follow README.md by hand.
if not defined DECKDROP_UNATTENDED pause
exit /b 1
