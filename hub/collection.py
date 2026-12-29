#!/usr/bin/env python3
"""LittleBigPlanet Collection: the panel's engine.

The app (hub/app.py, or LittleBigPlanetCollection.exe on Windows) shows the panel
in its own window; this module serves it on 127.0.0.1 only. Every API call must
carry the session's random token (sent in a header), so nothing but the panel
can tell it to build, play or move saves. Only the fixed actions below exist:
there is no way to run an arbitrary command through it.

    python3 hub/app.py                    # the app
    python3 hub/collection.py --no-open   # just the server, prints the address
"""
import importlib.util
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
HUB = ROOT / "hub"
GAMES = ROOT / "games"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "lbpcollection" / "config.json"
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "lbpcollection"
BACKUPS = Path.home() / "LittleBigPlanetCollection" / "backups"
SHADER_CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "littlebigrecomp" / "spirv"
TOKEN = secrets.token_urlsafe(24)
WINDOWS = os.name == "nt"
# The app sets this to its native file dialog: picker(kind, title) -> path or None,
# kind "folder" or "file". Without the app there is no dialog and paths are typed.
PICKER = None


def python_cmd():
    """The Python that runs a game's script. In the Windows app (a frozen .exe)
    sys.executable is the app itself, so the system's Python is used, the same one
    lbp1.cmd and the Recomp Launcher use."""
    if not getattr(sys, "frozen", False):
        return [sys.executable]
    for cmd in (["py", "-3"], ["python3"], ["python"]):
        if shutil.which(cmd[0]):
            return cmd
    raise ApiError(tr("Falta o Python 3 (3.10 ou mais novo). Instale em https://www.python.org/downloads/ marcando \"Add python.exe to PATH\" e abra a coleção de novo.",
                      "Python 3 (3.10 or newer) is missing. Install it from https://www.python.org/downloads/ with \"Add python.exe to PATH\" ticked, then open the collection again."))


def load_game_module(gid):
    """games/<id>/<id>.py: the game's own program (setup, build, play), shared with RecompLauncher."""
    f = GAMES / gid / f"{gid}.py"
    spec = importlib.util.spec_from_file_location(f"game_{gid}", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LBP1 = load_game_module("lbp1")
_REQ = threading.local()


def ui_lang(accept=""):
    """The panel's language: what the player picked, else the browser's (Portuguese or English)."""
    picked = load_config().get("lang")
    if picked in ("pt", "en"):
        return picked
    first = (accept or "").split(",")[0].strip().lower()
    return "pt" if first.startswith("pt") else "en"


def tr(pt, en):
    return en if getattr(_REQ, "lang", "pt") == "en" else pt

LOCK = threading.Lock()
JOBS = {}      # game id -> {"name", "proc", "log", "started", "rc"}
PLAYING = {}   # game id -> {"proc", "log", "started"}


# ---------------------------------------------------------------- config ---

def load_config():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {"games": {}}


def save_config(cfg):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))
    tmp.replace(CONFIG)


def game_defs():
    out = []
    for f in sorted(GAMES.glob("*/game.json")):
        try:
            g = json.loads(f.read_text())
        except ValueError:
            continue
        g["_folder"] = f.parent
        out.append(g)
    return sorted(out, key=lambda g: (g.get("order", 99), g["name"]))


def game_def(gid):
    for g in game_defs():
        if g["id"] == gid:
            return g
    raise ApiError(tr("Jogo desconhecido.", "Unknown game."))


def game_dir(g):
    cfg = load_config()
    d = cfg.get("games", {}).get(g["id"], {}).get("dir") or g.get("default_dir", "")
    return Path(os.path.expanduser(d)) if d else None


class ApiError(Exception):
    pass


# --------------------------------------------------------------- helpers ---

read_sfo = LBP1.read_sfo


def firmware_of(gid):
    picked = load_config().get("games", {}).get(gid, {}).get("firmware")
    return LBP1.find_firmware(picked)


def open_folder(path):
    if WINDOWS:
        os.startfile(str(path))  # noqa: S606 - a folder the hub made or the player chose
    else:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([opener, str(path)], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_process(proc):
    if proc.poll() is not None:
        return
    if WINDOWS:
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        except (OSError, ValueError):
            proc.terminate()
    else:
        os.killpg(proc.pid, signal.SIGINT)


def last_progress(log):
    """The newest 'progress <0-1> <text>' line a job printed."""
    try:
        with open(log, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 65536))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        if line.startswith("progress "):
            parts = line.split(" ", 2)
            try:
                return {"value": float(parts[1]), "text": parts[2] if len(parts) > 2 else ""}
            except ValueError:
                return None
    return None


def dir_size(p):
    total = 0
    for root, _dirs, files in os.walk(p):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def disc_sfo(d):
    for cand in (d / "disc" / "PS3_GAME" / "PARAM.SFO", d / "hdd" / "PS3_GAME" / "PARAM.SFO"):
        if cand.is_file():
            return cand
    return None


def save_paths(d, title):
    return (d / "hdd" / "home" / "00000001" / "savedata" / title,
            d / "hdd" / "game" / title / "USRDIR" / "output")


def running(gid):
    p = PLAYING.get(gid)
    return bool(p and p["proc"].poll() is None)


def job_running(gid):
    j = JOBS.get(gid)
    return bool(j and j["proc"].poll() is None)


def start_logged(cmd, cwd, logname, env=None):
    STATE.mkdir(parents=True, exist_ok=True)
    log = STATE / logname
    fh = open(log, "wb")
    fh.write(("$ " + " ".join(str(c) for c in cmd) + "\n").encode())
    fh.flush()
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
    env = dict(env or os.environ, PYTHONUNBUFFERED="1", LBP_LANG=getattr(_REQ, "lang", "pt"))
    proc = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd), stdout=fh, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, env=env, **kw)
    fh.close()
    return proc, log


# ---------------------------------------------------------------- status ---

def status(g):
    gid = g["id"]
    s = {"id": gid, "name": g["name"], "status": g.get("status", "em_breve"),
         "subtitle": g.get("subtitle", "")}
    if s["status"] != "disponivel":
        return s
    d = game_dir(g)
    s["dir"] = str(d) if d else ""
    installed = bool(d and (d / "CMakeLists.txt").is_file() and (d / "ps3recomp" / "runtime").is_dir())
    s["installed"] = installed
    s["hub_patches"] = bool(installed and (d / "src" / "port" / "lbp_posix.h").is_file())
    exe = d / "build" / LBP1.EXE if d else None
    s["built"] = bool(exe and exe.is_file())
    s["built_at"] = exe.stat().st_mtime if s["built"] else None
    sfo = disc_sfo(d) if installed else None
    s["disc"] = None
    title = None
    if sfo:
        info = read_sfo(sfo)
        title = info.get("TITLE_ID")
        s["disc"] = {"title_id": title, "region": g.get("title_ids", {}).get(title, "?"),
                     "version": info.get("VERSION") or info.get("APP_VER", ""),
                     "supported": title in g.get("title_ids", {}),
                     "path": os.path.realpath(d / "disc") if (d / "disc").exists() else str(sfo.parent.parent)}
    eboot = d / "game" / "EBOOT.elf" if d else None
    s["eboot"] = bool(eboot and eboot.is_file())
    s["eboot_auto"] = False
    if installed and not s["eboot"] and sfo:
        # RPCS3's Decrypt PS3 Binaries leaves EBOOT.elf beside the disc's EBOOT.BIN: take it from there
        found = LBP1.decrypted_beside(LBP1.game_root(sfo.parent.parent))
        if found:
            try:
                eboot.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(found, eboot)
                s["eboot"] = s["eboot_auto"] = True
            except OSError:
                pass
    cmd, how = LBP1.find_rpcs3()
    s["rpcs3"] = how
    lv = d / "levels" if installed else None
    s["levels"] = None
    if lv:
        lst = lv / "list.tsv"
        count = 0
        if lst.is_file():
            with lst.open("rb") as f:
                count = sum(1 for _ in f)
        files = lv / "files"
        s["levels"] = {"list": lst.is_file(), "count": count, "partial": (lv / "levels.db").exists(),
                       "downloaded": sum(1 for _ in files.iterdir()) if files.is_dir() else 0}
    s["firmware"] = firmware_of(gid)
    s["firmware_picked"] = load_config().get("games", {}).get(gid, {}).get("firmware", "")
    s["platform"] = "windows" if WINDOWS else ("mac" if sys.platform == "darwin" else "linux")
    s["save"] = None
    if title:
        sd, out = save_paths(d, title)
        if sd.is_dir():
            s["save"] = {"modified": max(f.stat().st_mtime for f in sd.iterdir()) if any(sd.iterdir()) else sd.stat().st_mtime}
    bdir = BACKUPS / gid
    s["backups"] = sorted(([{"name": f.name, "size": f.stat().st_size, "time": f.stat().st_mtime}
                            for f in bdir.glob("*.tar.gz")] if bdir.is_dir() else []),
                          key=lambda b: b["time"], reverse=True)
    s["shader_cache"] = dir_size(SHADER_CACHE) if SHADER_CACHE.is_dir() else 0
    s["playing"] = running(gid)
    j = JOBS.get(gid)
    s["job"] = {"name": j["name"], "running": j["proc"].poll() is None, "rc": j["proc"].poll(),
                "log": j["log"].name, "progress": last_progress(j["log"])} if j else None
    p = PLAYING.get(gid)
    s["play_log"] = p["log"].name if p else None
    # The one thing to do next.
    if not installed:
        nxt = "setup"
    elif not s["disc"]:
        nxt = "disc"
    elif not s["eboot"]:
        nxt = "eboot"
    elif not s["firmware"]:
        nxt = "firmware"
    elif not s["built"]:
        nxt = "build"
    else:
        nxt = "play"
    s["next"] = nxt
    return s


# --------------------------------------------------------------- actions ---

def need_dir(g):
    d = game_dir(g)
    if not d:
        raise ApiError(tr("Escolha a pasta de instalação primeiro.", "Pick the install folder first."))
    return d


def act(gid, action, args):
    g = game_def(gid)
    if g.get("status") != "disponivel":
        raise ApiError(tr("Esse jogo ainda não está disponível na coleção.", "This game isn't in the collection yet."))
    with LOCK:
        if action == "set_dir":
            p = Path(os.path.expanduser(str(args.get("dir", "")).strip()))
            if not p.is_absolute():
                raise ApiError(tr("Use um caminho completo, começando com / ou ~.", "Use a full path, starting with / or ~ (or a drive letter on Windows)."))
            cfg = load_config()
            cfg.setdefault("games", {}).setdefault(gid, {})["dir"] = str(p)
            save_config(cfg)
            return tr("Pasta definida.", "Folder set.")

        d = need_dir(g)
        if action in ("setup", "build", "levels", "install_rpcs3") and job_running(gid):
            raise ApiError(tr("Já tem uma tarefa rodando para esse jogo.", "Something is already running for this game."))

        if action == "setup":
            if d.exists():
                raise ApiError(tr(f"{d} já existe. Para usar uma instalação que já está aí, só defina a pasta.", f"{d} already exists. To use an install that's there, just set the folder."))
            proc, log = start_logged([*python_cmd(), g["_folder"] / "lbp1.py", "setup", d], ROOT, f"{gid}-setup.log")
            JOBS[gid] = {"name": "setup", "proc": proc, "log": log, "started": time.time()}
            return tr("Instalando…", "Installing…")

        if action == "build":
            if running(gid):
                raise ApiError(tr("Feche o jogo antes de compilar.", "Close the game before building."))
            proc, log = start_logged([*python_cmd(), g["_folder"] / "lbp1.py", "build", d], d, f"{gid}-build.log")
            JOBS[gid] = {"name": "build", "proc": proc, "log": log, "started": time.time()}
            return tr("Compilando…", "Building…")

        if action == "levels":
            if running(gid):
                raise ApiError(tr("Feche o jogo antes de montar a lista de níveis.", "Close the game before making the level list."))
            proc, log = start_logged([*python_cmd(), g["_folder"] / "lbp1.py", "levels", d], d, f"{gid}-levels.log")
            JOBS[gid] = {"name": "levels", "proc": proc, "log": log, "started": time.time()}
            return tr("Montando a lista de níveis da comunidade…", "Making the community level list…")

        if action == "install_rpcs3":
            if WINDOWS:
                import webbrowser
                webbrowser.open(LBP1.RPCS3_DOWNLOAD_PAGE)
                return tr("Abri a página de download do RPCS3: extraia o .7z numa pasta chamada rpcs3.", "Opened RPCS3's download page: extract the .7z to a folder named rpcs3.")
            proc, log = start_logged([*python_cmd(), g["_folder"] / "lbp1.py", "get-rpcs3"], ROOT, f"{gid}-rpcs3.log")
            JOBS[gid] = {"name": "rpcs3", "proc": proc, "log": log, "started": time.time()}
            return tr("Baixando o RPCS3 oficial…", "Downloading the official RPCS3…")

        if action == "open_rpcs3":
            cmd, _how = LBP1.find_rpcs3()
            if not cmd:
                raise ApiError(tr("O RPCS3 não está instalado. Use \"Instalar o RPCS3\" primeiro.", "RPCS3 isn't installed. Use \"Install RPCS3\" first."))
            kw = {"creationflags": subprocess.DETACHED_PROCESS} if WINDOWS else {"start_new_session": True}
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
            return tr("Abrindo o RPCS3.", "Opening RPCS3.")

        if action == "play":
            if running(gid):
                raise ApiError(tr("O jogo já está aberto.", "The game is open already."))
            if job_running(gid):
                raise ApiError(tr("Espere a tarefa atual terminar.", "Wait for the current task to finish."))
            if not (d / "build" / LBP1.EXE).is_file():
                raise ApiError(tr("Compile o jogo primeiro.", "Build the game first."))
            if not firmware_of(gid):
                raise ApiError(tr("Não achei o firmware do PS3. Instale-o no RPCS3 ou escolha a pasta dev_flash.", "The PS3 firmware isn't here. Install it in RPCS3 or pick its dev_flash folder."))
            cmd = [*python_cmd(), g["_folder"] / "lbp1.py", "play", d]
            picked = load_config().get("games", {}).get(gid, {}).get("firmware")
            if picked:
                cmd.append(f"--firmware={picked}")
            proc, log = start_logged(cmd, d, f"{gid}-play.log")
            PLAYING[gid] = {"proc": proc, "log": log, "started": time.time()}
            return tr("Abrindo o jogo…", "Starting the game…")

        if action == "stop":
            for table in (PLAYING, JOBS):
                e = table.get(gid)
                if e:
                    stop_process(e["proc"])
            return tr("Pedido para fechar enviado.", "Asked it to close.")

        if action == "set_firmware":
            path = str(args.get("path", "")).strip()
            cfg = load_config()
            entry = cfg.setdefault("games", {}).setdefault(gid, {})
            if not path:
                entry.pop("firmware", None)
                save_config(cfg)
                return tr("Firmware: procurando no lugar de sempre do RPCS3.", "Firmware: looking in RPCS3's usual place.")
            p = Path(os.path.expanduser(path))
            if not LBP1.find_firmware(p):
                raise ApiError(tr("Não achei o firmware nessa pasta. Escolha a dev_flash do RPCS3 (ou a pasta do RPCS3).", "No firmware in that folder. Pick RPCS3's dev_flash (or RPCS3's own folder)."))
            entry["firmware"] = str(p)
            save_config(cfg)
            return tr("Firmware definido.", "Firmware set.")

        if action == "link_disc":
            try:
                root, title = LBP1.check_copy(os.path.expanduser(str(args.get("path", "")).strip()))
                LBP1.make_link(d / "disc", root)
                # hdd/PS3_GAME may still point at the old disc: link it again through disc/
                if LBP1.is_link(d / "hdd" / "PS3_GAME") or not (d / "hdd" / "PS3_GAME").exists():
                    LBP1.make_link(d / "hdd" / "PS3_GAME", root / "PS3_GAME")
            except LBP1.Wrong as e:
                raise ApiError(e.args[1]) from None
            except LBP1.Failed as e:
                raise ApiError(str(e)) from None
            return tr(f"Disco {title} ligado.", f"Disc {title} linked.")

        if action == "set_eboot":
            src = Path(os.path.expanduser(str(args.get("path", "")).strip()))
            if not src.is_file():
                raise ApiError(tr("Arquivo não encontrado.", "File not found."))
            try:
                LBP1.check_eboot(src)
            except LBP1.Wrong as e:
                raise ApiError(e.args[1]) from None
            dst = d / "game" / "EBOOT.elf"
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                dst.replace(dst.with_name(f"EBOOT.elf.bak-{time.strftime('%Y%m%d-%H%M%S')}"))
            shutil.copy2(src, dst)
            return tr("EBOOT copiado. Agora é só compilar.", "EBOOT copied. Now build the game.")

        if action == "backup":
            name = backup(g, d).name
            return tr(f"Backup salvo: {name}", f"Backup saved: {name}")

        if action == "restore":
            if running(gid):
                raise ApiError(tr("Feche o jogo antes de restaurar um save.", "Close the game before restoring a save."))
            name = Path(str(args.get("name", ""))).name
            arc = BACKUPS / gid / name
            if not name.endswith(".tar.gz") or not arc.is_file():
                raise ApiError(tr("Backup não encontrado.", "Backup not found."))
            return restore(g, d, arc)

        if action == "clear_cache":
            if running(gid):
                raise ApiError(tr("Feche o jogo antes de limpar o cache.", "Close the game before clearing the cache."))
            if SHADER_CACHE.is_dir():
                shutil.rmtree(SHADER_CACHE)
            return tr("Cache de shaders limpo. Ele é refeito enquanto você joga.", "Shader cache cleared. It's made again while you play.")

        if action == "open_dir":
            target = BACKUPS / gid if args.get("what") == "backups" else d
            target.mkdir(parents=True, exist_ok=True)
            open_folder(target)
            return tr("Abrindo a pasta.", "Opening the folder.")

    raise ApiError(tr("Ação desconhecida.", "Unknown action."))


def current_title(d):
    sfo = disc_sfo(d)
    t = read_sfo(sfo).get("TITLE_ID") if sfo else None
    if not t:
        raise ApiError(tr("Ligue o disco do jogo primeiro.", "Link the game's disc first."))
    return t


def backup(g, d, tag=""):
    title = current_title(d)
    sd, out = save_paths(d, title)
    if not sd.is_dir() and not out.is_dir():
        raise ApiError(tr("Ainda não tem save para guardar.", "There's no save to back up yet."))
    bdir = BACKUPS / g["id"]
    bdir.mkdir(parents=True, exist_ok=True)
    arc = bdir / f"{title}-{time.strftime('%Y-%m-%d_%H-%M-%S')}{tag}.tar.gz"
    with tarfile.open(arc, "w:gz") as tf:
        if sd.is_dir():
            tf.add(sd, arcname="savedata")
        if out.is_dir():
            tf.add(out, arcname="output")
    return arc


def restore(g, d, arc):
    title = current_title(d)
    if not arc.name.startswith(title + "-"):
        raise ApiError(tr("Esse backup é de outra versão do disco.", "That backup is from another version of the disc."))
    sd, out = save_paths(d, title)
    with tarfile.open(arc, "r:gz") as tf:
        members = tf.getmembers()
        for m in members:
            top = m.name.split("/", 1)[0]
            if top not in ("savedata", "output") or m.issym() or m.islnk() or ".." in Path(m.name).parts:
                raise ApiError(tr("Backup com conteúdo inesperado; não restaurei nada.", "That backup holds something unexpected; nothing was restored."))
        # Nothing is deleted: what is there now goes to a backup and to a folder aside.
        if sd.is_dir() or out.is_dir():
            backup(g, d, "-antes-de-restaurar")
        aside = BACKUPS / g["id"] / f"substituido-{time.strftime('%Y-%m-%d_%H-%M-%S')}"
        for p, n in ((sd, "savedata"), (out, "output")):
            if p.exists():
                aside.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), str(aside / n))
        tmp = d / "hdd" / f".lbphub-restore-{os.getpid()}"
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            tf.extractall(tmp, filter="data")
        except TypeError:       # Python before 3.12: the members were already checked above
            tf.extractall(tmp)
    for src, dst in ((tmp / "savedata", sd), (tmp / "output", out)):
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
    shutil.rmtree(tmp, ignore_errors=True)
    return tr(f"Save restaurado de {arc.name}. O que estava antes ficou guardado em backups.", f"Save restored from {arc.name}. What was there before is kept in the backups.")


# ------------------------------------------------------------------ http ---

class Handler(BaseHTTPRequestHandler):
    server_version = "LBPCollection"

    def log_message(self, *_):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def set_lang(self):
        _REQ.lang = ui_lang(self.headers.get("Accept-Language", ""))
        LBP1.ENGLISH = _REQ.lang == "en"

    def authed(self):
        host = self.headers.get("Host", "")
        ok_host = host.split(":")[0] in ("127.0.0.1", "localhost")
        return ok_host and secrets.compare_digest(self.headers.get("X-Hub-Token", ""), TOKEN)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            html = (HUB / "ui.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
                             "img-src 'self' data:; frame-ancestors 'none'")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(html)
            return
        if url.path.startswith("/logos/") and url.path.endswith(".png"):
            gid = url.path[len("/logos/"):-len(".png")]
            f = HUB / "logos" / f"{gid}.png"
            if gid in {g["id"] for g in game_defs()} and f.is_file():
                return self.send(200, f.read_bytes(), "image/png")
            return self.send(404, {"error": "não encontrado"})
        if url.path in ("/icon.png", "/favicon.png", "/favicon.ico"):
            f = HUB / ("icon.png" if url.path == "/icon.png" else "favicon.png")
            return self.send(200, f.read_bytes(), "image/png")
        if not url.path.startswith("/api/"):
            return self.send(404, {"error": "não encontrado"})
        if not self.authed():
            return self.send(403, {"error": "token inválido / invalid token"})
        self.set_lang()
        if url.path == "/api/games":
            return self.send(200, {"lang": _REQ.lang, "app": PICKER is not None,
                                   "games": [status(g) for g in game_defs()]})
        if url.path == "/api/log":
            q = parse_qs(url.query)
            name = Path(q.get("name", [""])[0]).name
            off = int(q.get("offset", ["0"])[0] or 0)
            f = STATE / name
            if not name.endswith(".log") or not f.is_file():
                return self.send(200, {"text": "", "offset": 0})
            size = f.stat().st_size
            if off > size:
                off = 0
            if size - off > 200_000:
                off = size - 200_000
            with f.open("rb") as fh:
                fh.seek(off)
                text = fh.read().decode("utf-8", "replace")
            return self.send(200, {"text": text, "offset": size})
        return self.send(404, {"error": "não encontrado"})

    def do_POST(self):
        if not self.authed():
            return self.send(403, {"error": "token inválido / invalid token"})
        self.set_lang()
        if urlparse(self.path).path != "/api/action":
            return self.send(404, {"error": "não encontrado"})
        try:
            n = min(int(self.headers.get("Content-Length", "0")), 65536)
            req = json.loads(self.rfile.read(n) or b"{}")
            if req.get("action") == "set_lang":
                lang = req.get("args", {}).get("lang")
                if lang not in ("pt", "en"):
                    raise ApiError(tr("Idioma desconhecido.", "Unknown language."))
                cfg = load_config()
                cfg["lang"] = lang
                save_config(cfg)
                self.set_lang()
                return self.send(200, {"ok": True, "message": tr("Idioma: português.", "Language: English.")})
            if req.get("action") == "pick":
                a = req.get("args") or {}
                kind = "file" if a.get("kind") == "file" else "folder"
                if PICKER is None:
                    raise ApiError(tr("Escolher pela janela só funciona no app da coleção.", "Picking in a window only works in the collection's app."))
                path = PICKER(kind, str(a.get("title") or ""))
                return self.send(200, {"ok": True, "path": path or ""})
            msg = act(str(req.get("game", "")), str(req.get("action", "")), req.get("args") or {})
            self.send(200, {"ok": True, "message": msg})
        except ApiError as e:
            self.send(400, {"ok": False, "error": str(e)})
        except Exception as e:  # noqa: BLE001 - shown to the user, not swallowed
            self.send(500, {"ok": False, "error": tr(f"Erro inesperado: {e}", f"Unexpected error: {e}")})


def migrate_old_names():
    """Folders from when the project was the LBP Hub move to the new names, once."""
    home = Path.home()
    cfg_root = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
    for old, new in ((cfg_root / "lbphub", CONFIG.parent), (home / "LBPHub", BACKUPS.parent)):
        if old.is_dir() and not new.exists():
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(new))


def make_server():
    """The panel's server on a free port of 127.0.0.1, and the address the window opens."""
    migrate_old_names()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.daemon_threads = True
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/#{TOKEN}"


def stop_jobs():
    """The app's window closed: tasks it started stop with it (open games keep running)."""
    for job in list(JOBS.values()):
        proc = job.get("proc")
        if proc and proc.poll() is None:
            stop_process(proc)


def main():
    srv, url = make_server()
    print(f"LittleBigPlanet Collection: {url}\nCtrl+C fecha a central / closes the panel (open games keep running).", flush=True)
    if "--no-open" not in sys.argv:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
