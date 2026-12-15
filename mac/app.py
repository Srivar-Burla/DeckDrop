#!/usr/bin/env python3
"""DeckDrop: HTML in, PowerPoint out. A desktop app with its own window,
no browser tab and no local port.

Start:  Windows  double-click DeckDrop.exe (built by setup.bat)
        macOS    double-click DeckDrop.app (made by "Set up DeckDrop.command")
        either   <.venv python> app.py

The window is native (Edge WebView2 on Windows, WebKit on macOS) and shows the
app page, which calls Python directly through pywebview's js_api. No web
server runs and no port is opened.

Linework styles only this app's own page (static/). The slides are pictures
of your HTML exactly as Chrome draws it; no design system touches them.
"""
import io
import os
import re
import subprocess
import sys
import threading
import traceback

import filescout_bridge as fsb   # File Scout instead of Finder on a Mac, when installed

HERE = os.path.dirname(os.path.abspath(__file__))
TITLE = "DeckDrop"
VERSION = "3.6"   # also in "Set up DeckDrop.command" (mac); see RELEASING.md
REPO = "Srivar-Burla/DeckDrop"
LOG = os.path.join(HERE, "deckdrop.log")
WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"

# Started without a console (pythonw, or from the Mac app): keep output, and
# Playwright's driver stderr, in a log file.
if sys.stdout is None or sys.stderr is None or os.environ.get("DECKDROP_LOG"):
    _log = open(LOG, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log


def _message(text):
    try:
        if WIN:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)
        elif MAC:
            subprocess.run(["osascript", "-e", "on run argv", "-e",
                            'display alert "DeckDrop" message (item 1 of argv) as critical', "-e", "end run", text])
    except Exception:
        pass
    print(text, file=sys.stderr)


_lock_file = None


def _single_instance():
    """If DeckDrop is already open, bring that window forward and return False."""
    global _lock_file
    if WIN:
        import ctypes
        ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\DeckDrop.SingleInstance")
        if ctypes.windll.kernel32.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
            return True
        hwnd = ctypes.windll.user32.FindWindowW(None, TITLE)
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        return False
    try:
        import fcntl
        _lock_file = open(os.path.join(HERE, ".deckdrop.lock"), "w")
        fcntl.flock(_lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        if MAC:
            subprocess.run(["osascript", "-e", 'tell application "System Events" to set frontmost of '
                            '(first process whose name is "DeckDrop") to true'], capture_output=True)
        return False
    except ImportError:
        return True


try:
    import webview
    from html2pptx import convert
    import updater
except Exception:
    traceback.print_exc()
    setup = "setup.bat" if WIN else '"Set up DeckDrop.command"'
    _message("DeckDrop could not start because a package is missing.\n\n"
             f"Run {setup} in the app folder once, then try again.\n\n"
             f"Details: {sys.exc_info()[1]}")
    sys.exit(1)

_window = None
_busy = threading.Lock()


def _page():
    """The app page with its Linework CSS and JS inlined, so it loads with no server."""
    with open(os.path.join(HERE, "static", "index.html"), encoding="utf-8") as f:
        html = f.read()

    def read(path):
        with open(os.path.join(HERE, path.lstrip("/")), encoding="utf-8") as f:
            return f.read()

    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">',
                  lambda m: "<style>\n" + read(m.group(1)) + "\n</style>", html)
    html = re.sub(r'<script src="([^"]+)"></script>',
                  lambda m: "<script>\n" + read(m.group(1)) + "\n</script>", html)
    return html.replace("{{VERSION}}", VERSION)


def _dark_mode():
    try:
        if WIN:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                               r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        if MAC:
            r = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True)
            return r.stdout.strip() == "Dark"
    except Exception:
        pass
    return False


def _progress(done, total):
    """Move the page's progress bar (and start its assembly line)."""
    try:
        _window.evaluate_js(f"window.deckProgress && window.deckProgress({int(done)}, {int(total)})")
    except Exception:
        pass


def _first(result):
    if not result:
        return None
    return result if isinstance(result, str) else result[0]


def _update_plan(top):
    """How a downloaded release replaces this copy of DeckDrop (see updater.py)."""
    if WIN:
        new = top / "windows"
        return updater.Plan(
            items=[p.name for p in new.iterdir()] + ["DeckDrop.exe"] if new.is_dir() else ["DeckDrop.exe"],
            install=['robocopy "%NEW%\\windows" "%ROOT%" /E /NFL /NDL /NJH /NJS /NP',
                     "if errorlevel 8 goto restore",
                     'call "%APP%setup.bat"',
                     "if errorlevel 1 goto restore"],
            check="DeckDrop.exe", start='start "" "%APP%DeckDrop.exe"',
            unattended="DECKDROP_UNATTENDED", marker="windows/setup.bat")
    new = top / "mac"
    return updater.Plan(
        items=([p.name for p in new.iterdir()] if new.is_dir() else []) + ["DeckDrop.app"],
        install=['cp -Rp "$NEW/mac/." "$DIR/" || restore',
                 'chmod +x "$DIR/Set up DeckDrop.command"',
                 '/bin/bash "$DIR/Set up DeckDrop.command" </dev/null || restore'],
        check="DeckDrop.app/Contents/MacOS/DeckDrop", start='open "$DIR/DeckDrop.app"',
        unattended="DECKDROP_UNATTENDED", marker="mac/Set up DeckDrop.command")


def _can_update():
    setup = "setup.bat" if WIN else "Set up DeckDrop.command"
    if not os.path.isfile(os.path.join(HERE, setup)):
        return f"DeckDrop can only update itself from its own folder (the one with {setup}). Update by hand this time."
    if not (WIN or MAC):
        return "Updates work on Windows and macOS only."
    return None


UPDATES = updater.Updater(TITLE, REPO, VERSION, HERE, _update_plan, _can_update)


class Api:
    """Called from the page as window.pywebview.api.<name>(...)."""

    # In-app updates (updater.py does the work; static/linework/updates.js shows it).
    def update_state(self, _=None):
        return UPDATES.state()

    def update_check(self, _=None):
        return UPDATES.check()

    def update_set_auto(self, on):
        return UPDATES.set_auto(bool(on))

    def update_install(self, _=None):
        if _busy.locked():
            return {"error": "Wait for the conversion to finish, then update."}
        res = UPDATES.install()
        if res.get("ok"):
            updater.quit_soon(_window.destroy)
        return res

    def update_open_page(self, url):
        if isinstance(url, str) and url.startswith("https://github.com/"):
            import webbrowser
            webbrowser.open(url)

    def filescout(self):
        """True when files are picked and shown in File Scout instead of Finder."""
        return fsb.available()

    def pick_upload(self):
        """The Upload tab's "click to choose" through File Scout: the file's name and text."""
        r = fsb.pick("file", app="DeckDrop", types=["html", "htm"])
        if r is fsb.UNAVAILABLE:
            return {"unavailable": True}
        if not r:
            return {"cancelled": True}
        try:
            with open(r[0], encoding="utf-8", errors="replace") as f:
                return {"name": os.path.basename(r[0]), "text": f.read()}
        except OSError as e:
            return {"error": f"Could not read {os.path.basename(r[0])}: {e}"}

    def browse(self):
        r = fsb.pick("file", app="DeckDrop", types=["html", "htm"])
        if r is not fsb.UNAVAILABLE:
            return r[0] if r else None
        return _first(_window.create_file_dialog(
            webview.FileDialog.OPEN, file_types=("HTML files (*.html;*.htm)", "All files (*.*)")))

    def convert(self, req):
        if not _busy.acquire(blocking=False):
            return {"error": "A conversion is already running."}
        try:
            return self._convert(req or {})
        except Exception as e:
            traceback.print_exc()
            return {"error": f"Conversion failed: {e}"}
        finally:
            _busy.release()

    def _convert(self, req):
        html, path = req.get("html"), None
        if not html and req.get("path"):
            path = os.path.abspath(os.path.expanduser(req["path"]))
            if not os.path.isfile(path):
                return {"error": f"No file at {path}. Check the path and try again."}
            if not path.lower().endswith((".html", ".htm")):
                return {"error": "Point to an .html or .htm file, like deck.html."}
        elif not html or not html.strip():
            return {"error": "Paste some HTML first."}

        size = req.get("size") if req.get("size") in ("auto", "16:9", "4:3") else "auto"
        scale = req.get("scale") if req.get("scale") in (1, 2, 3) else 2
        name = re.sub(r'[<>:"/\\|?*]+', "", (req.get("name") or "").strip()) or "slides"
        folder = os.path.dirname(path) if path else os.path.join(os.path.expanduser("~"), "Documents")

        target = fsb.pick("save", app="DeckDrop", title="Save the PowerPoint", start=folder, name=name + ".pptx")
        if target is fsb.UNAVAILABLE:
            target = _first(_window.create_file_dialog(
                webview.FileDialog.SAVE, directory=folder, save_filename=name + ".pptx",
                file_types=("PowerPoint (*.pptx)",)))
        else:
            target = target[0] if target else None
        if not target:
            return {"cancelled": True}
        if not target.lower().endswith(".pptx"):
            target += ".pptx"

        buf, rep = io.BytesIO(), {}
        n = convert(html=None if path else html, path=path, out=buf, size=size, scale=scale,
                    editable=bool(req.get("editable")), report=rep, progress=_progress,
                    transitions=req.get("transitions", True) is not False, indicators=req.get("indicators", True) is not False)
        try:
            with open(target, "wb") as f:
                f.write(buf.getvalue())
        except PermissionError:
            return {"error": f"Could not save {os.path.basename(target)}. If it is open in PowerPoint, close it and try again."}
        return {"count": n, "path": target, "file": os.path.basename(target),
                "missing_fonts": rep.get("missing_fonts", []), "transition": rep.get("transition", "none"),
                "indicators": rep.get("indicators", [])}

    def open_file(self, path):
        if path and os.path.isfile(path):
            if WIN:
                os.startfile(path)
            else:
                subprocess.Popen(["open" if MAC else "xdg-open", path])

    def show_in_folder(self, path):
        if path and os.path.isfile(path):
            if fsb.reveal(path):
                return
            if WIN:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            elif MAC:
                subprocess.Popen(["open", "-R", path])
            else:
                subprocess.Popen(["xdg-open", os.path.dirname(path)])


def main():
    global _window
    if not _single_instance():
        return
    if WIN:
        # Own taskbar button and icon, instead of grouping with other Python apps.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Linework.DeckDrop")
        except Exception:
            pass
    if MAC:
        # Show "DeckDrop", not "Python", in the menu bar and Dock.
        try:
            from Foundation import NSBundle
            info = NSBundle.mainBundle().localizedInfoDictionary() or NSBundle.mainBundle().infoDictionary()
            info["CFBundleName"] = TITLE
        except Exception:
            pass
    _window = webview.create_window(
        TITLE, html=_page(), js_api=Api(), width=860, height=940, min_size=(560, 640),
        background_color="#0B0B0C" if _dark_mode() else "#FFFFFF")  # Linework --bg
    icon = os.path.join(HERE, "app.ico" if WIN else "app.png")
    try:
        webview.start(gui="edgechromium" if WIN else None,
                      icon=icon if os.path.isfile(icon) else None, debug="--debug" in sys.argv)
    except Exception as e:
        traceback.print_exc()
        need = ("It needs Microsoft Edge WebView2, which comes with Windows 10 and 11. If it is missing, "
                "install the WebView2 Runtime from Microsoft, then try again." if WIN else
                "Run the setup again, then try once more.")
        _message(f"DeckDrop could not open its window.\n\n{need}\n\nDetails: {e}")


if __name__ == "__main__":
    main()
