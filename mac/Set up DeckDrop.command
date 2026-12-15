#!/bin/bash
# ---------------------------------------------------------------
#  DeckDrop - one-time setup for macOS
#  1. Creates a private Python environment in .venv (nothing is
#     installed system-wide) and installs the packages into it.
#  2. Makes DeckDrop.app in this folder. Double-click it to start.
#  NOTE: written on Windows and NOT yet tested on a Mac. If a step
#  fails, follow the manual steps in README.md instead.
#  DECKDROP_UNATTENDED=1 (set when DeckDrop updates itself) skips the prompts.
# ---------------------------------------------------------------
cd "$(dirname "$0")" || exit 1
DIR="$(pwd)"

pause() { [ -n "$DECKDROP_UNATTENDED" ] || read -n 1 -s -r -p "$1"; }
fail() { echo; echo "[!] $1"; echo "    See README.md for the manual steps."; pause "Press any key to close."; exit 1; }

echo
echo "=== DeckDrop setup ==="
echo

# Find Python 3.10 or newer (python.org or Homebrew; Apple's python3 is often too old).
PY=""
for c in python3.14 python3.13 python3.12 python3.11 python3.10 python3 \
         /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
         /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    PY="$(command -v "$c")"; break
  fi
done
[ -n "$PY" ] || fail "Python 3.10 or newer was not found. Install it from https://www.python.org/downloads/macos/ and run this again."
"$PY" --version

if [ ! -x .venv/bin/python ]; then
  echo "Creating .venv ..."
  "$PY" -m venv .venv || fail "Could not create .venv."
fi

echo "Installing packages (python-pptx, playwright, pillow, pywebview) ..."
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt || fail "Package install failed."

# Slides are captured with Google Chrome. Without it, download Playwright's Chromium (about 150 MB).
if [ -d "/Applications/Google Chrome.app" ] || [ -d "$HOME/Applications/Google Chrome.app" ]; then
  echo "Google Chrome found. Skipping the Chromium download."
else
  echo "Google Chrome not found. Downloading Playwright Chromium ..."
  .venv/bin/python -m playwright install chromium || fail "Chromium download failed."
fi

echo "Making DeckDrop.app ..."
APP="$DIR/DeckDrop.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp AppIcon.icns "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>DeckDrop</string>
  <key>CFBundleDisplayName</key><string>DeckDrop</string>
  <key>CFBundleIdentifier</key><string>local.linework.deckdrop</string>
  <key>CFBundleVersion</key><string>3.7</string>
  <key>CFBundleShortVersionString</key><string>3.7</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>DeckDrop</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
# The app runs app.py from the folder it sits in, with the Python in .venv.
cat > "$APP/Contents/MacOS/DeckDrop" <<'SH'
#!/bin/bash
DIR="$(cd "$(dirname "$0")/../../.." && pwd)"
if [ ! -x "$DIR/.venv/bin/python" ]; then
  osascript -e 'display alert "DeckDrop" message "Run \"Set up DeckDrop.command\" in the DeckDrop folder first." as critical'
  exit 1
fi
cd "$DIR" && DECKDROP_LOG=1 exec "$DIR/.venv/bin/python" "$DIR/app.py"
SH
chmod +x "$APP/Contents/MacOS/DeckDrop"
# Files from a downloaded zip are quarantined; clear that for this folder only.
xattr -dr com.apple.quarantine "$DIR" 2>/dev/null
touch "$APP"

echo
echo "Setup finished. Double-click DeckDrop.app to start the app."
echo "To keep it handy, drag DeckDrop.app to the Dock (leave it in this folder)."
echo
pause "Press any key to close."
echo
