#!/usr/bin/env python3
"""LittleBigPlanet Collection: the app.

Opens the collection's panel in a window of its own (no browser): the panel's
engine, hub/collection.py, serves it on 127.0.0.1 only and this file shows it.

  Windows  LittleBigPlanetCollection.exe (this file built with PyInstaller and
           pywebview, on Edge WebView2, which Windows 10 and 11 have).
  Linux    python3 hub/app.py, on the system's WebKitGTK (CachyOS/Arch: webkit2gtk-4.1
           and python-gobject; Ubuntu: gir1.2-webkit2-4.1 and python3-gi). pywebview,
           if installed, works too.

Closing the window closes the panel. A game that's open keeps running.
"""
import os
import subprocess
import sys
import threading
from pathlib import Path

# The stdlib modules the panel and the games' scripts load at run time: named here so
# PyInstaller puts them in the .exe (they're read from disk next to it, not analysed).
import hashlib, importlib.util, json, locale, re, secrets, shutil, signal, struct, tarfile, time  # noqa: E401,F401
import urllib.parse, urllib.request, webbrowser, zipfile, http.server  # noqa: E401,F401
if os.name == "nt":
    import _winapi, winreg  # noqa: E401,F401

TITLE = "LittleBigPlanet Collection"
# A windowed .exe has no console: print() would fail without somewhere to write.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
FROZEN = getattr(sys, "frozen", False)
# The release folder: beside the .exe when frozen, else the folder above hub/.
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hub"))
import collection  # noqa: E402

ICON = ROOT / "hub" / "icon.png"
SIZE = (1180, 800)
MIN_SIZE = (900, 620)


def start_server():
    srv, url = collection.make_server()
    threading.Thread(target=srv.serve_forever, name="panel", daemon=True).start()
    return srv, url


def closing(srv):
    collection.stop_jobs()
    srv.shutdown()


# ------------------------------------------------------------- pywebview ---

def run_pywebview(url, srv):
    import webview
    win = webview.create_window(TITLE, url, width=SIZE[0], height=SIZE[1], min_size=MIN_SIZE,
                                background_color="#d9c39b", text_select=True)

    def picker(kind, title):
        if hasattr(webview, "FileDialog"):
            mode = webview.FileDialog.FOLDER if kind == "folder" else webview.FileDialog.OPEN
        else:
            mode = webview.FOLDER_DIALOG if kind == "folder" else webview.OPEN_DIALOG
        got = win.create_file_dialog(mode)
        if not got:
            return None
        return got[0] if isinstance(got, (list, tuple)) else str(got)

    collection.PICKER = picker
    win.events.closed += lambda: closing(srv)
    kw = {"icon": str(ICON)} if not FROZEN and ICON.is_file() else {}
    webview.start(private_mode=False, **kw)
    return True


# ------------------------------------------------------------ WebKitGTK ---

def run_gtk(url, srv):
    import gi
    gi.require_version("Gtk", "3.0")
    try:
        gi.require_version("WebKit2", "4.1")
    except ValueError:
        gi.require_version("WebKit2", "4.0")
    from gi.repository import GLib, Gtk, WebKit2

    GLib.set_prgname("lbpcollection")
    GLib.set_application_name(TITLE)
    win = Gtk.Window(title=TITLE)
    win.set_default_size(*SIZE)
    win.set_size_request(*MIN_SIZE)
    if ICON.is_file():
        win.set_icon_from_file(str(ICON))

    settings = WebKit2.Settings()
    settings.set_enable_developer_extras(bool(os.environ.get("LBP_DEVTOOLS")))
    settings.set_javascript_can_open_windows_automatically(False)
    view = WebKit2.WebView.new_with_settings(settings)
    view.set_background_color(_rgba("#d9c39b"))

    def outside(uri):
        return not uri.startswith(url.split("/#")[0])

    def on_policy(_view, decision, kind):
        # Links to other sites (the PlayStation firmware page...) open in the browser.
        if kind in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            uri = decision.get_navigation_action().get_request().get_uri()
            if uri and outside(uri):
                subprocess.Popen(["xdg-open", uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
                decision.ignore()
                return True
        return False

    view.connect("decide-policy", on_policy)
    win.add(view)

    def picker(kind, title):
        done = threading.Event()
        box = {}

        def ask():
            folder = kind == "folder"
            dlg = Gtk.FileChooserNative.new(title or TITLE, win,
                                            Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN,
                                            None, None)
            if not folder:
                filt = Gtk.FileFilter()
                filt.set_name("EBOOT (.elf)")
                filt.add_pattern("*.elf")
                filt.add_pattern("*.ELF")
                dlg.add_filter(filt)
            if dlg.run() == Gtk.ResponseType.ACCEPT:
                box["path"] = dlg.get_filename()
            dlg.destroy()
            done.set()
            return False

        GLib.idle_add(ask)
        done.wait()
        return box.get("path")

    collection.PICKER = picker

    def on_close(*_):
        closing(srv)
        Gtk.main_quit()

    win.connect("destroy", on_close)
    view.load_uri(url)
    win.show_all()
    Gtk.main()
    return True


def _rgba(hexcolor):
    from gi.repository import Gdk
    c = Gdk.RGBA()
    c.parse(hexcolor)
    return c


# ------------------------------------------------------------------ main ---

def say_missing():
    if os.name == "nt":
        msg = ("The collection's window needs Microsoft Edge WebView2, which Windows 10 and 11 normally have. "
               "Install it from https://developer.microsoft.com/microsoft-edge/webview2/ and open the collection again.\n\n"
               "A janela da coleção precisa do Microsoft Edge WebView2. Instale pelo link acima e abra de novo.")
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, msg, TITLE, 0x10)
        except Exception:  # noqa: BLE001
            print(msg, file=sys.stderr)
    else:
        print("A janela da coleção precisa do WebKitGTK para Python / The collection's window needs WebKitGTK for Python:\n"
              "  CachyOS/Arch: sudo pacman -S webkit2gtk-4.1 python-gobject\n"
              "  Ubuntu/Debian: sudo apt install gir1.2-webkit2-4.1 python3-gi\n"
              "  Fedora: sudo dnf install webkit2gtk4.1 python3-gobject", file=sys.stderr)


def self_check(url):
    """--check: the panel answers, and its games load (the release workflow runs it on the .exe)."""
    import urllib.request as rq
    base, token = url.split("/#")
    req = rq.Request(base + "/api/games", headers={"X-Hub-Token": token})
    with rq.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    names = [g["name"] for g in data["games"]]
    report = f"ok: {len(names)} games ({', '.join(names)}); root {ROOT}"
    print(report)
    if os.environ.get("LBP_CHECK_OUT"):
        Path(os.environ["LBP_CHECK_OUT"]).write_text(report + "\n", encoding="utf-8")
    return 0 if names else 1


def main():
    srv, url = start_server()
    if "--check" in sys.argv:
        try:
            return self_check(url)
        finally:
            srv.shutdown()
    order = [run_pywebview, run_gtk] if os.name == "nt" or FROZEN else [run_gtk, run_pywebview]
    if os.environ.get("LBP_WINDOW") == "pywebview":
        order = [run_pywebview]
    for run in order:
        try:
            if run(url, srv):
                return 0
        except Exception as e:  # noqa: BLE001 - that kind of window isn't available: try the next
            if os.environ.get("LBP_DEBUG"):
                print(f"{run.__name__}: {e}", file=sys.stderr)
            continue
    say_missing()
    srv.shutdown()
    return 1


if __name__ == "__main__":
    sys.exit(main())
