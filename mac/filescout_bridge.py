"""Use File Scout instead of Finder on a Mac, when it is installed.

One file, copied as is into each of Srivar's Python apps (keep the copies identical;
the master is FileScout/integration/filescout_bridge.py). It needs nothing but the
standard library.

    import filescout_bridge as fsb
    fsb.reveal(path)                       # True if File Scout showed it; else show it the usual way
    r = fsb.pick("file", app="Clearflow", types=["mmd", "md"], start=folder)
    if r is not fsb.UNAVAILABLE: ...       # list of paths, or None when cancelled

File Scout is used only on a Mac, only when File Scout 0.9 or later is installed,
and only while its "Use for my other apps" switch is on. Otherwise every call
returns UNAVAILABLE (pick) or False (reveal / open_folder) and the app falls back
to Finder or the system dialog, exactly as before.
"""
from __future__ import annotations

import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BUNDLE_ID = "local.linework.filescout"
MIN_VERSION = (0, 9, 0)          # the first File Scout that opens paths and picks files
UNAVAILABLE = object()           # pick() could not use File Scout: use the system dialog

_CANDIDATES = (
    Path.home() / "Applications" / "File Scout" / "File Scout.app",
    Path("/Applications/File Scout/File Scout.app"),
    Path.home() / "Applications" / "File Scout.app",
    Path("/Applications/File Scout.app"),
)


def _version(app: Path) -> tuple:
    try:
        with open(app / "Contents" / "Info.plist", "rb") as f:
            info = plistlib.load(f)
        if info.get("CFBundleIdentifier") != BUNDLE_ID:
            return ()
        return tuple(int(x) for x in str(info.get("CFBundleShortVersionString", "0")).split(".")[:3] if x.isdigit())
    except Exception:
        return ()


def _switched_on() -> bool:
    """File Scout's Settings switch "Use for my other apps" (on unless turned off)."""
    try:
        out = subprocess.run(["/usr/bin/defaults", "read", BUNDLE_ID, "ServeOtherApps"],
                             capture_output=True, text=True, timeout=3)
        return out.returncode != 0 or out.stdout.strip() not in ("0", "false", "NO")
    except Exception:
        return True


def app_path() -> Path | None:
    """File Scout.app when it is installed, new enough and switched on; None otherwise."""
    if sys.platform != "darwin" or os.environ.get("FILESCOUT_OFF"):
        return None
    for app in _CANDIDATES:
        if app.is_dir() and _version(app) >= MIN_VERSION:
            return app if _switched_on() else None
    return None


def available() -> bool:
    return app_path() is not None


def reveal(path: str | os.PathLike) -> bool:
    """Shows a file (its folder, with it selected) or opens a folder in File Scout.
    Returns False when File Scout can't be used, so the caller uses Finder."""
    app = app_path()
    p = Path(path)
    if not app or not p.exists():
        return False
    try:
        return subprocess.run(["/usr/bin/open", "-a", str(app), str(p)], timeout=15).returncode == 0
    except Exception:
        return False


open_folder = reveal


def pick(kind: str = "file", *, app: str = "", title: str = "", start: str | os.PathLike | None = None,
         types: list[str] | tuple[str, ...] | None = None, name: str = ""):
    """Asks for files in a File Scout window and waits for the answer.

    kind: "file", "files", "folder" or "save" (start = folder, name = suggested file name).
    types: extensions allowed for file/files, e.g. ["pdf", "md"]; empty means any.
    Returns a list of paths, None when the person cancelled, or UNAVAILABLE when
    File Scout can't be used (then show the system dialog instead).
    Blocks until the window closes, like a system dialog does."""
    fs = app_path()
    if not fs:
        return UNAVAILABLE
    tmp = tempfile.mkdtemp(prefix="filescout-pick-")
    reply = os.path.join(tmp, "reply.json")
    args = ["/usr/bin/open", "-n", "-W", "-a", str(fs), "--args", "--pick", kind, "--reply", reply]
    if app:
        args += ["--from", app]
    if title:
        args += ["--title", title]
    if start:
        args += ["--start", str(start)]
    if types:
        args += ["--types", ",".join(t.lstrip(".") for t in types)]
    if name:
        args += ["--name", name]
    try:
        done = subprocess.run(args)
        if done.returncode != 0:
            return UNAVAILABLE
        if not os.path.exists(reply):
            return None                       # closed without answering: same as Cancel
        with open(reply, encoding="utf-8") as f:
            answer = json.load(f)
        paths = [p for p in answer.get("paths") or [] if isinstance(p, str)]
        return paths if answer.get("ok") and paths else None
    except Exception:
        return UNAVAILABLE
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
