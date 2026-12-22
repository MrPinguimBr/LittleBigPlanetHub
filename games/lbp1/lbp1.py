#!/usr/bin/env python3
"""LittleBigPlanet (LittleBigRecomp) for the LittleBigPlanet Collection and for RecompLauncher, on Linux and Windows.

One program does everything, so the hub, RecompLauncher and the terminal run the same steps:

    lbp1.py setup <folder>                      download LittleBigRecomp and apply the hub's patches
    lbp1.py build <folder>                      lift the EBOOT and compile
    lbp1.py play  <folder>                      start the game
    lbp1.py levels <folder>                     make the list of community levels for the menu's Levels page
    lbp1.py get-rpcs3                           download the official RPCS3 (Linux AppImage) to decrypt the EBOOT with
    lbp1.py prepare --game=<copy> --eboot=<EBOOT.elf> [--firmware=<dev_flash>] --data=<folder>
                                                RecompLauncher's setup step: everything above, inside <folder>
    lbp1.py start --game=<copy> [--firmware=<dev_flash>] --data=<folder>
                                                RecompLauncher's Play

Nothing from the game is downloaded or shipped: the player brings the disc folder, the EBOOT
decrypted by RPCS3 and RPCS3's firmware. Under RecompLauncher everything is written in --data:
    <data>/src     LittleBigRecomp and its build
    <data>/hdd     what the game writes (saves, install data, trophies): PS3_VFS_ROOT
    <data>/cache   shader caches; <data>/logs  the last run's output
"""
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAME = json.loads((HERE / "game.json").read_text(encoding="utf-8"))
WINDOWS = os.name == "nt"
EXE = "LittleBigRecomp.exe" if WINDOWS else "LittleBigRecomp"
BUILD_VERSION = 1           # bump when what a build makes changes without the patches changing
GIT_ID = ["-c", "user.name=LittleBigPlanet Collection", "-c", "user.email=lbpcollection@localhost", "-c", "core.autocrlf=false"]


def _english():
    """RecompLauncher's players are everywhere: English there. Elsewhere, Portuguese for a Portuguese system."""
    if os.environ.get("LBP_LANG") in ("en", "pt"):     # what the collection's panel was set to
        return os.environ["LBP_LANG"] == "en"
    if os.environ.get("RECOMPLAUNCHER"):
        return True
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        v = os.environ.get(var)
        if v:
            return not v.lower().startswith("pt")
    try:
        import locale
        return not (locale.getlocale()[0] or "").lower().startswith("pt")
    except (ValueError, ImportError):
        return True


ENGLISH = _english()


def T(pt, en):
    return en if ENGLISH else pt


class Wrong(Exception):
    """A file the player picked is wrong: (input id, reason)."""


class Failed(Exception):
    pass


# ------------------------------------------------------------ small helpers ---

def say(msg):
    print(msg, flush=True)


def progress(frac, text):
    print(f"progress {max(0.0, min(1.0, frac)):.3f} {text}", flush=True)


def read_sfo(path):
    """PARAM.SFO -> {key: value}."""
    data = Path(path).read_bytes()
    if data[:4] != b"\0PSF":
        return {}
    key_tab, data_tab, count = struct.unpack_from("<III", data, 8)
    out = {}
    for i in range(count):
        koff, fmt, length, _max, doff = struct.unpack_from("<HHIII", data, 20 + i * 16)
        kend = data.index(b"\0", key_tab + koff)
        key = data[key_tab + koff:kend].decode("ascii", "replace")
        raw = data[data_tab + doff:data_tab + doff + length]
        out[key] = struct.unpack("<I", raw[:4])[0] if fmt == 0x0404 else raw.rstrip(b"\0").decode("utf-8", "replace")
    return out


def game_root(path):
    """The folder that holds PS3_GAME, given it or PS3_GAME itself; None if neither."""
    p = Path(path)
    if (p / "PS3_GAME" / "PARAM.SFO").is_file():
        return p
    if p.name.upper() == "PS3_GAME" and (p / "PARAM.SFO").is_file():
        return p.parent
    return None


def check_copy(path):
    """(root, title id) of a supported disc folder, or Wrong."""
    root = game_root(path) if path else None
    if not root:
        raise Wrong("game", T("Não achei PS3_GAME/PARAM.SFO. Escolha a pasta do jogo que contém PS3_GAME "
                              "(uma .iso precisa ser extraída antes).",
                              "No PS3_GAME/PARAM.SFO here. Pick the game's folder, the one with PS3_GAME in it "
                              "(extract an .iso first)."))
    info = read_sfo(root / "PS3_GAME" / "PARAM.SFO")
    title = info.get("TITLE_ID")
    if title not in GAME["title_ids"]:
        raise Wrong("game", T(f"Esse disco é {title or 'desconhecido'}; o port aceita "
                              f"{' ou '.join(GAME['title_ids'])} (LittleBigPlanet, EUA ou Europa).",
                              f"This disc is {title or 'unknown'}; the port takes "
                              f"{' or '.join(GAME['title_ids'])} (LittleBigPlanet, US or Europe)."))
    return root, title


def check_eboot(path):
    p = Path(path) if path else None
    if not p or not p.is_file():
        raise Wrong("eboot", T("Escolha o EBOOT.elf que o RPCS3 gerou em Utilities > Decrypt PS3 Binaries.",
                               "Pick the EBOOT.elf RPCS3 made with Utilities > Decrypt PS3 Binaries."))
    with p.open("rb") as f:
        magic = f.read(4)
    if magic.startswith(b"SCE"):
        raise Wrong("eboot", T("Esse EBOOT ainda está criptografado. No RPCS3: Utilities > Decrypt PS3 Binaries, "
                               "e escolha o .elf que ele gera.",
                               "This EBOOT is still encrypted. In RPCS3: Utilities > Decrypt PS3 Binaries, "
                               "then pick the .elf it makes."))
    if magic != b"\x7fELF":
        raise Wrong("eboot", T("Isso não é um EBOOT descriptografado (.elf).", "That isn't a decrypted EBOOT (.elf)."))
    return p


def decrypted_beside(root):
    """The EBOOT.elf RPCS3's Utilities > Decrypt PS3 Binaries leaves beside the disc's EBOOT.BIN, if it's there."""
    if not root:
        return None
    usr = Path(root) / "PS3_GAME" / "USRDIR"
    for name in ("EBOOT.elf", "EBOOT.ELF", "eboot.elf"):
        p = usr / name
        try:
            with p.open("rb") as f:
                if f.read(4) == b"\x7fELF":
                    return p
        except OSError:
            pass
    return None


def flash_in(rpcs3):
    """RPCS3's dev_flash: where its config/vfs.yml puts it, else the one in its folder."""
    for yml in (rpcs3 / "config" / "vfs.yml", rpcs3 / "vfs.yml"):
        try:
            lines = yml.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            key, _, value = line.strip().strip("\"'").partition(":")
            if key.strip("\"'") == "/dev_flash/" and value.strip():
                value = value.strip().strip("\"'").replace("$(EmulatorDir)", str(rpcs3) + "/")
                if Path(value).is_dir():
                    return Path(value)
    return rpcs3 / "dev_flash"


def is_flash(p):
    return p is not None and (Path(p) / "sys" / "external").is_dir()


def find_firmware(picked=None):
    """The PS3 firmware RPCS3 installed: a picked folder (dev_flash or RPCS3's own), $PS3_DEV_FLASH,
    then where RPCS3 keeps it."""
    cands = []
    if picked:
        p = Path(picked)
        cands += [p, p / "dev_flash", flash_in(p)]
    if os.environ.get("PS3_DEV_FLASH"):
        cands.append(Path(os.environ["PS3_DEV_FLASH"]))
    home = Path.home()
    if WINDOWS:
        tops = [home / "Downloads", home / "Desktop", home / "Documents",
                Path(os.environ.get("APPDATA", home)), Path(os.environ.get("LOCALAPPDATA", home))]
        tops += [Path(f"{d}:/") for d in "CDEFGHIJKLMNOPQRSTUVWXYZ" if Path(f"{d}:/").exists()]
        for top in tops:
            try:
                cands += [flash_in(r) for r in sorted(top.glob("[Rr][Pp][Cc][Ss]3*"), reverse=True) if r.is_dir()]
            except OSError:
                pass
    elif sys.platform == "darwin":
        cands.append(home / "Library/Application Support/rpcs3/dev_flash")
    else:
        xdg = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
        cands += [xdg / "rpcs3" / "dev_flash", home / ".var/app/net.rpcs3.RPCS3/config/rpcs3/dev_flash"]
    return next((str(c) for c in cands if is_flash(c)), None)


def is_link(p):
    """A symlink, or a Windows junction (Path.is_junction only exists from Python 3.12)."""
    p = Path(p)
    if p.is_symlink():
        return True
    if WINDOWS:
        try:
            return bool(os.lstat(p).st_file_attributes & 0x400)    # FILE_ATTRIBUTE_REPARSE_POINT
        except OSError:
            return False
    return False


def make_link(link, target):
    """link -> target (a folder): a symlink, or on Windows a junction, which needs no administrator."""
    link, target = Path(link), Path(target).resolve()
    if is_link(link):
        if WINDOWS and not link.is_symlink():
            os.rmdir(link)            # removes the junction, never what it points at
        else:
            link.unlink()
    elif link.exists():
        if link.is_dir() and not any(link.iterdir()):
            link.rmdir()
        else:
            raise Failed(T(f"{link} é uma pasta de verdade, não um atalho; mova-a antes.",
                           f"{link} is a real folder, not a link; move it away first."))
    link.parent.mkdir(parents=True, exist_ok=True)
    if WINDOWS:
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def sha1_file(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def patches_id():
    h = hashlib.sha1()
    h.update(GAME["upstream_base"].encode() + GAME["ps3recomp_base"].encode())
    for p in sorted((HERE / "patches").rglob("*.patch")):
        h.update(p.relative_to(HERE).as_posix().encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def run(cmd, cwd=None, env=None, on_line=None, check=True):
    """Run a command, echoing its output (and handing each line to on_line)."""
    proc = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd) if cwd else None, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    tail = []
    for raw in proc.stdout:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        print(line, flush=True)
        tail = (tail + [line])[-5:]
        if on_line:
            on_line(line)
    rc = proc.wait()
    if check and rc != 0:
        raise Failed(T(f"{Path(str(cmd[0])).name} parou com o código {rc} (o motivo está nas linhas acima).",
                       f"{Path(str(cmd[0])).name} stopped with code {rc} (the lines above say why)."))
    return rc


def need(tools):
    missing = [t for t in tools if not shutil.which(t)]
    return missing


# ------------------------------------------------------------------- setup ---

def setup(dest, on_progress=None):
    """Download LittleBigRecomp at the pinned commit and apply the hub's patches."""
    dest = Path(dest)
    step = on_progress or (lambda f, t: progress(f, t))
    if need(["git"]):
        raise Failed(T("Falta o Git. Instale o Git e tente de novo.",
                       "Missing: Git. Install it (https://git-scm.com) and try again."))
    if dest.exists() and any(dest.iterdir()):
        raise Failed(T(f"{dest} já existe e não está vazia.", f"{dest} already exists and isn't empty."))
    dest.parent.mkdir(parents=True, exist_ok=True)
    step(0.02, T("Baixando o LittleBigRecomp", "Downloading LittleBigRecomp's source code"))
    run(["git", "clone", "--filter=blob:none", GAME["upstream"], dest])
    step(0.06, T("Baixando o runtime ps3recomp", "Downloading the ps3recomp runtime"))
    run(["git", "-C", dest, "checkout", "-q", "-B", "lbphub", GAME["upstream_base"]])
    if run(["git", "-C", dest, "submodule", "update", "--init", "--filter=blob:none", "ps3recomp"], check=False):
        run(["git", "-C", dest, "submodule", "update", "--init", "ps3recomp"])
    apply_patches(dest)
    step(0.1, T("Mudanças da coleção aplicadas", "The collection's changes are applied"))


def apply_patches(src):
    """Put the tree back on the pinned commits and apply the patches again (an update of the hub)."""
    src = Path(src)
    ps = src / "ps3recomp"
    for repo, base in ((ps, GAME["ps3recomp_base"]), (src, GAME["upstream_base"])):
        run(["git", "-C", repo, "am", "--abort"], check=False)
        # a copy made by an older release doesn't have the commit a newer one pins yet
        if subprocess.run(["git", "-C", str(repo), "cat-file", "-e", base + "^{commit}"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            run(["git", "-C", repo, "fetch", "-q", "origin"])
        run(["git", "-C", repo, *GIT_ID, "checkout", "-q", "-f", "-B", "lbphub", base])
    run(["git", "-C", ps, *GIT_ID, "am", "-q", *sorted((HERE / "patches" / "ps3recomp").glob("*.patch"))])
    run(["git", "-C", src, *GIT_ID, "am", "-q", *sorted((HERE / "patches" / "lbr").glob("*.patch"))])
    (src / ".lbphub-patches").write_text(patches_id(), encoding="utf-8")


# ------------------------------------------------------------------- build ---

def build_env(data=None):
    env = dict(os.environ)
    if data:
        cache = Path(data) / "cache"
        env["PIP_CACHE_DIR"] = str(cache / "pip")
        env["PS3RECOMP_SPIRV_CACHE"] = str(cache / "spirv")
        (cache / "spirv").mkdir(parents=True, exist_ok=True)   # the runtime writes there, it doesn't make it
    return env


def is_x64_exe(path):
    """A Windows program built for 64-bit x86 (its PE header says machine 0x8664)."""
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
        at = struct.unpack_from("<I", head, 0x3C)[0]
        return head[at:at + 4] == b"PE\0\0" and struct.unpack_from("<H", head, at + 4)[0] == 0x8664
    except (OSError, struct.error):
        return False


def find_llvm():
    """LLVM's own 64-bit clang-cl, wherever it's installed; never the copy inside Visual Studio
    (VS 2019's is 32-bit and the build comes out 32-bit and fails to link: upstream's issue #12)."""
    cands = []
    if os.environ.get("LBP_LLVM_BIN"):
        cands.append(Path(os.environ["LBP_LLVM_BIN"]))
    try:
        import winreg
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\LLVM\LLVM", 0, winreg.KEY_READ | view) as k:
                    cands.append(Path(winreg.QueryValueEx(k, "")[0]) / "bin")
            except OSError:
                pass
    except ImportError:
        pass
    for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        if os.environ.get(var):
            cands.append(Path(os.environ[var]) / "LLVM" / "bin")
    if os.environ.get("LOCALAPPDATA"):
        cands.append(Path(os.environ["LOCALAPPDATA"]) / "Programs" / "LLVM" / "bin")
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if d:
            cands.append(Path(d))
    seen_32 = None
    for d in cands:
        exe = d / "clang-cl.exe"
        if "microsoft visual studio" in str(d).lower() or not exe.is_file():
            continue
        if is_x64_exe(exe):
            return str(d), None
        seen_32 = seen_32 or str(d)
    return None, seen_32


def toolchain_missing():
    if WINDOWS:
        miss = need(["git"])
        llvm, llvm_32 = find_llvm()
        if not llvm:
            miss.append(T("LLVM de 64 bits (a de " + llvm_32 + " é de 32: winget uninstall LLVM.LLVM e "
                          "winget install LLVM.LLVM --architecture x64)",
                          "64-bit LLVM (the one in " + llvm_32 + " is 32-bit: winget uninstall LLVM.LLVM, then "
                          "winget install LLVM.LLVM --architecture x64)") if llvm_32 else
                        "LLVM (winget install LLVM.LLVM --architecture x64)")
        vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / \
            "Microsoft Visual Studio/Installer/vswhere.exe"
        if not vswhere.is_file():
            miss.append(T("Visual Studio 2022 Build Tools com o workload de C++",
                          "Visual Studio 2022 Build Tools with the C++ workload"))
        return miss
    return need(["git", "clang", "clang++", "cmake", "ninja", "pkg-config", "glslangValidator"])


def build(src, data=None, on_progress=None):
    src = Path(src)
    step = on_progress or (lambda f, t: progress(f, t))
    if not (src / "game" / "EBOOT.elf").is_file():
        raise Failed(T("Falta game/EBOOT.elf (o EBOOT descriptografado).", "Missing game/EBOOT.elf (the decrypted EBOOT)."))
    miss = toolchain_missing()
    if miss:
        if WINDOWS:
            raise Failed(T("Faltam ferramentas para compilar: ", "Missing build tools: ") + "; ".join(miss) +
                         T(". Instale-as (veja o README do LittleBigPlanet Collection) e tente de novo.",
                           ". Install them (the LittleBigPlanet Collection README lists them) and try again."))
        raise Failed(T("Faltam ferramentas para compilar: ", "Missing build tools: ") + ", ".join(miss) +
                     T(". No CachyOS/Arch: ", ". On Arch/CachyOS: ") + "sudo pacman -S --needed clang cmake ninja python "
                     "pkgconf vulkan-headers vulkan-icd-loader sdl2-compat glslang freetype2 fontconfig curl")
    env = build_env(data)
    if WINDOWS:
        env["LBP_LLVM_BIN"] = find_llvm()[0]      # tools\win-env.bat uses this one
    ninja = re.compile(r"^\[(\d+)/(\d+)\]")

    def track(line):
        m = ninja.match(line)
        if m and int(m.group(2)):
            step(0.4 + 0.58 * int(m.group(1)) / int(m.group(2)),
                 T(f"Compilando {m.group(1)}/{m.group(2)}", f"Compiling {m.group(1)}/{m.group(2)}"))
        elif "lift" in line.lower() and "progress" not in line:
            step(0.3, T("Traduzindo o EBOOT para C++", "Translating the EBOOT to C++"))

    step(0.25, T("Traduzindo o EBOOT e compilando (alguns minutos)", "Translating the EBOOT and compiling (a few minutes)"))
    if WINDOWS:
        # the translator's Python libraries go in the game's own .venv, as tools/build-linux.sh does on Linux:
        # never into the PC's own Python (that failed with code 1 for Store or all-users Pythons)
        venv = src / ".venv"
        py = venv / "Scripts" / "python.exe"
        if not py.is_file():
            step(0.22, T("Criando o ambiente de Python do jogo", "Making the game's own Python environment"))
            run([sys.executable, "-m", "venv", venv], cwd=src, env=env)
        run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", "ps3recomp/requirements.txt"],
            cwd=src, env=env)
        run([py, "tools/relift.py"], cwd=src, env=env, on_line=track)
        run(["cmd", "/c", r"tools\build.bat"], cwd=src, env=env, on_line=track)
    else:
        run(["bash", "tools/build-linux.sh"], cwd=src, env=env, on_line=track)
    if not (src / "build" / EXE).is_file():
        raise Failed(T("A compilação terminou sem gerar o executável. Veja as mensagens acima.",
                       "The build ended without making the game. The lines above say why."))


# ------------------------------------------------------------------- RPCS3 ---
# The collection never decrypts anything itself: RPCS3 does, when the player picks
# Utilities > Decrypt PS3 Binaries. This only finds or installs the official RPCS3.

RPCS3_HOME = Path.home() / "LittleBigPlanetCollection" / "rpcs3"
RPCS3_FLATPAK = "net.rpcs3.RPCS3"
RPCS3_RELEASES = "https://api.github.com/repos/RPCS3/rpcs3-binaries-linux/releases/latest"
RPCS3_DOWNLOAD_PAGE = "https://rpcs3.net/download"


def find_rpcs3():
    """How to start RPCS3 here: (command list, what it is), or (None, None)."""
    own = RPCS3_HOME / "rpcs3.AppImage"
    if not WINDOWS and own.is_file() and os.access(own, os.X_OK):
        return [str(own)], T("instalado pela coleção", "installed by the collection")
    exe = shutil.which("rpcs3")
    if exe:
        return [exe], T("instalado no sistema", "installed on the system")
    if not WINDOWS and shutil.which("flatpak"):
        if subprocess.run(["flatpak", "info", RPCS3_FLATPAK], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0:
            return ["flatpak", "run", RPCS3_FLATPAK], "Flatpak"
    if WINDOWS:
        home = Path.home()
        tops = [home / "Downloads", home / "Desktop", home / "Documents"]
        tops += [Path(f"{d}:/") for d in "CDEFGHIJKLMNOPQRSTUVWXYZ" if Path(f"{d}:/").exists()]
        for top in tops:
            try:
                for r in sorted(top.glob("[Rr][Pp][Cc][Ss]3*"), reverse=True):
                    if (r / "rpcs3.exe").is_file():
                        return [str(r / "rpcs3.exe")], str(r)
            except OSError:
                pass
    return None, None


def get_rpcs3():
    """The newest official RPCS3 AppImage from its GitHub releases, checked against GitHub's SHA-256."""
    import urllib.request
    if WINDOWS:
        raise Failed(T(f"No Windows o RPCS3 vem em .7z: baixe em {RPCS3_DOWNLOAD_PAGE} e extraia numa pasta rpcs3.",
                       f"On Windows RPCS3 comes as a .7z: get it from {RPCS3_DOWNLOAD_PAGE} and extract it to a folder named rpcs3."))
    head = {"User-Agent": "LittleBigPlanet-Collection", "Accept": "application/vnd.github+json"}
    progress(0.02, T("Procurando a versão mais nova do RPCS3", "Looking for RPCS3's newest build"))
    with urllib.request.urlopen(urllib.request.Request(RPCS3_RELEASES, headers=head), timeout=30) as r:
        rel = json.load(r)
    asset = next((a for a in rel.get("assets", []) if a["name"].endswith(".AppImage")
                  and ("linux64" in a["name"] or "x86_64" in a["name"])), None)
    if not asset:
        raise Failed(T("O release mais novo do RPCS3 não tem um AppImage para x86_64.",
                       "RPCS3's newest release has no x86_64 AppImage."))
    want = (asset.get("digest") or "").removeprefix("sha256:")
    RPCS3_HOME.mkdir(parents=True, exist_ok=True)
    part = RPCS3_HOME / "rpcs3.AppImage.part"
    h, done, total = hashlib.sha256(), 0, asset.get("size") or 0
    with urllib.request.urlopen(urllib.request.Request(asset["browser_download_url"], headers=head), timeout=60) as r, \
            part.open("wb") as out:
        last = 0
        for chunk in iter(lambda: r.read(1 << 20), b""):
            out.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if total and done - last > (4 << 20):
                last = done
                progress(0.05 + 0.9 * done / total, T(f"Baixando o RPCS3: {done >> 20} de {total >> 20} MB",
                                                      f"Downloading RPCS3: {done >> 20} of {total >> 20} MB"))
    if want and h.hexdigest() != want:
        part.unlink(missing_ok=True)
        raise Failed(T("O download do RPCS3 veio diferente do que o GitHub publicou; nada foi instalado. Tente de novo.",
                       "The RPCS3 download didn't match what GitHub published; nothing was installed. Try again."))
    part.chmod(0o755)
    part.replace(RPCS3_HOME / "rpcs3.AppImage")
    progress(1, T(f"RPCS3 {asset['name']} instalado", f"RPCS3 {asset['name']} installed"))


# ------------------------------------------------------- community levels ---

def levels_list_ready(src):
    return (Path(src) / "levels" / "list.tsv").is_file()


def levels(src, data=None, base=0.0, span=1.0):
    """levels/list.tsv for the menu's Levels page, from archive.org's copy of the game's level server.
    It reads that 2.65 GB database over the net in pieces and goes on where it stopped if it's run again.
    The levels themselves are downloaded one at a time when they're chosen in the game."""
    src = Path(src)
    lv = src / "levels"
    lv.mkdir(parents=True, exist_ok=True)
    if levels_list_ready(src) and not (lv / "levels.db").exists():
        progress(base + span, T("A lista de níveis já está pronta", "The level list is ready already"))
        return
    env = build_env(data)
    piece = re.compile(r"^(\d+) of (\d+) levels (\d+)")

    def track(line):
        m = piece.match(line)
        if m and int(m.group(2)):
            progress(base + span * 0.9 * int(m.group(1)) / int(m.group(2)),
                     T(f"Lendo o servidor de níveis: {m.group(1)} de {m.group(2)} partes, {m.group(3)} níveis",
                       f"Reading the level server: {m.group(1)} of {m.group(2)} pieces, {m.group(3)} levels"))

    progress(base, T("Lendo o servidor de níveis no archive.org (15 a 30 minutos)",
                     "Reading archive.org's copy of the level server (15 to 30 minutes)"))
    run([sys.executable, "tools/levels_fetch.py", lv / "levels.db"], cwd=src, env=env, on_line=track)
    progress(base + span * 0.92, T("Escrevendo a lista dos níveis que o disco abre",
                                   "Writing the list of levels this disc can open"))
    run([sys.executable, "tools/levels_list.py", lv / "levels.db", lv / "list.tsv", "800"], cwd=src, env=env)
    if not levels_list_ready(src):
        raise Failed(T("A lista de níveis não foi escrita (a linha acima diz por quê).",
                       "The level list wasn't written (the line above says why)."))
    (lv / "levels.db").unlink(missing_ok=True)
    n = sum(1 for _ in (lv / "list.tsv").open(encoding="utf-8"))
    progress(base + span, T(f"{n} níveis da comunidade prontos: no jogo, F1 > Levels",
                            f"{n} community levels ready: in the game, F1 > Levels"))


# -------------------------------------------------------------------- play ---

def play(src, vfs=None, firmware=None, data=None, copy=None, extra=()):
    """Start the game and return its exit code."""
    src = Path(src)
    vfs = Path(vfs) if vfs else src / "hdd"
    if copy:
        root, _title = check_copy(copy)
        if data:
            root = reachable_root(root, data)
        link_copy(vfs, root)
        make_link(src / "disc", root)
    elif not (vfs / "PS3_GAME").exists():
        disc = src / "disc" / "PS3_GAME"
        if not disc.is_dir():
            raise Failed(T("O disco não está ligado: escolha a pasta do jogo.", "The disc isn't linked: pick the game's folder."))
        make_link(vfs / "PS3_GAME", disc)
    flash = find_firmware(firmware)
    if not flash:
        raise Failed(T("Não achei o firmware do PS3. Instale-o no RPCS3 (File > Install Firmware) "
                       "ou escolha a pasta dev_flash.",
                       "The PS3 firmware isn't here. Install it in RPCS3 (File > Install Firmware) "
                       "or pick its dev_flash folder in the game's setup."))
    exe = src / "build" / EXE
    if not exe.is_file():
        raise Failed(T("O jogo ainda não foi compilado.", "The game isn't built yet: run its setup."))
    env = build_env(data)
    env["PS3_VFS_ROOT"] = str(vfs)
    env["PS3_DEV_FLASH"] = flash
    env.setdefault("SPU_INTERP_UNLIFTED", "1")
    env.setdefault("PS3_NET_SOCKETS", "1")
    if data:
        d = Path(data)
        env["LBP_SETTINGS"] = str(d / "settings.ini")
        fps_back_to_30(d)
        env.setdefault("__GL_SHADER_DISK_CACHE_PATH", str(d / "cache" / "nvidia"))
        env.setdefault("MESA_SHADER_CACHE_DIR", str(d / "cache" / "mesa"))
        (d / "cache" / "nvidia").mkdir(parents=True, exist_ok=True)
    cmd = [str(exe), str(src / "game" / "EBOOT.elf"), *extra]
    if not WINDOWS:
        # the guest's main thread runs on the program's own: 512 MB of stack, as on Windows and macOS
        try:
            import resource
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            want = 512 << 20
            if hard == resource.RLIM_INFINITY or hard >= want:
                resource.setrlimit(resource.RLIMIT_STACK, (want, hard))
        except (ImportError, ValueError, OSError):
            pass
    log = None
    if data:
        (Path(data) / "logs").mkdir(parents=True, exist_ok=True)
        log = open(Path(data) / "logs" / "lbp1.log", "wb")
    proc = None
    nxt = src / "levels" / "next.txt"
    nxt.unlink(missing_ok=True)     # a choice left by a run that crashed doesn't count
    try:
        while True:
            proc = subprocess.Popen(cmd, cwd=str(src), env=env, stdout=subprocess.PIPE if log else None,
                                    stderr=subprocess.STDOUT if log else None)
            if log:
                for raw in proc.stdout:
                    log.write(raw)
                    sys.stdout.buffer.write(raw)
                sys.stdout.flush()
            rc = proc.wait()
            # the menu's Levels page leaves levels/next.txt and closes the game: start it again into the level
            crashed = rc >= 0xC0000000 if WINDOWS else (rc < 0 or rc >= 128)
            if crashed or not nxt.is_file():
                return rc
    except KeyboardInterrupt:
        # Ctrl+C or the launcher closing the game reaches the game too: let it quit and pass its code on
        if proc is None:
            return 130
        try:
            return proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.terminate()
            return proc.wait()
    finally:
        if log:
            log.close()


def fps_back_to_30(data):
    """v0.1.0 to v0.2.0 offered 60 FPS and no limit in RecompLauncher's settings, and the game runs its clock
    per frame, so it ran fast. Put those players back at 30, once; what they pick in F1 after that stays."""
    ini, mark = Path(data) / "settings.ini", Path(data) / ".fps-30"
    if mark.exists() or not ini.is_file():
        return
    try:
        lines = ini.read_text(encoding="utf-8").splitlines()
        out = [("fps_limit = 30" if line.split("=", 1)[0].strip() == "fps_limit" else line) for line in lines]
        ini.write_text("\n".join(out) + "\n", encoding="utf-8")
        mark.write_text("1", encoding="utf-8")
    except OSError:
        pass


def applied_patches(src):
    f = Path(src) / ".lbphub-patches"
    return f.read_text(encoding="utf-8").strip() if f.is_file() else ""


def link_copy(vfs, root):
    make_link(Path(vfs) / "PS3_GAME", Path(root) / "PS3_GAME")


def reachable_root(root, data):
    """The disc folder to link to. A Windows junction can't point at a network or some removable drives
    ("local volumes are required", upstream's issue #12): then PS3_GAME is copied once into <data>/disc."""
    root = Path(root)
    if not WINDOWS:
        return root
    probe = Path(data) / ".linktest"
    try:
        make_link(probe, root)
        os.rmdir(probe)
        return root
    except (OSError, Failed):
        pass
    copy = Path(data) / "disc"
    sfo = root / "PS3_GAME" / "PARAM.SFO"
    mark = copy / ".copied-from"
    stamp = f"{root.resolve()}|{sfo.stat().st_mtime_ns}|{sfo.stat().st_size}"
    if not (mark.is_file() and mark.read_text(encoding="utf-8") == stamp):
        progress(0.01, T("O Windows não deixa ligar essa pasta: copiando o PS3_GAME (alguns GB)",
                         "Windows can't link to this folder: copying PS3_GAME instead (a few GB)"))
        if copy.exists():
            shutil.rmtree(copy)
        shutil.copytree(root / "PS3_GAME", copy / "PS3_GAME")
        mark.write_text(stamp, encoding="utf-8")
    return copy


# -------------------------------------------------- RecompLauncher's steps ---

def stamp_of(src, eboot_sha):
    return {"build": BUILD_VERSION, "patches": patches_id(), "eboot": eboot_sha, "system": os.name}


def prepare(game, eboot, firmware, data, with_levels=False, accepted=True):
    data = Path(data)
    if not accepted:
        raise Failed(T("A preparação baixa o código do LittleBigRecomp, cria um ambiente de Python só do jogo e "
                       "compila no seu PC. Marque a caixa na tela de configuração para continuar.",
                       "The setup downloads LittleBigRecomp's source code, makes a Python environment just for "
                       "this game and compiles it on your PC. Tick the box on the setup screen to go on."))
    root, title = check_copy(game)
    if not eboot:
        found = decrypted_beside(root)
        if not found:
            raise Wrong("eboot", T("Falta o EBOOT descriptografado. No RPCS3: Utilities > Decrypt PS3 Binaries, "
                                   "escolhendo PS3_GAME/USRDIR/EBOOT.BIN da pasta do jogo; o .elf fica ao lado dele.",
                                   "The decrypted EBOOT is missing. In RPCS3: Utilities > Decrypt PS3 Binaries, "
                                   "pick PS3_GAME/USRDIR/EBOOT.BIN in the game's folder; the .elf lands beside it."))
        eboot = found
    eb = check_eboot(eboot)
    if firmware and not find_firmware(firmware):
        raise Wrong("firmware", T("Não achei o firmware nessa pasta. Escolha a pasta dev_flash do RPCS3 "
                                  "(ou a pasta do RPCS3), depois de instalar o firmware nele.",
                                  "No firmware in that folder. Pick RPCS3's dev_flash folder (or RPCS3's own "
                                  "folder) after installing the firmware in it."))
    if not find_firmware(firmware):
        say(T("Aviso: o firmware do PS3 não foi encontrado. Instale-o no RPCS3 (File > Install Firmware) "
              "antes de jogar, ou escolha a pasta dev_flash na configuração do jogo.",
              "Note: the PS3 firmware wasn't found. Install it in RPCS3 (File > Install Firmware) "
              "before playing, or pick its dev_flash folder in the game's setup."))
    src, vfs = data / "src", data / "hdd"
    stamp_file = data / "build.json"
    eb_sha = sha1_file(eb)
    want = stamp_of(src, eb_sha)
    data.mkdir(parents=True, exist_ok=True)
    root = reachable_root(root, data)
    link_copy(vfs, root)
    try:
        have = json.loads(stamp_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        have = None
    if have == want and (src / "build" / EXE).is_file():
        if with_levels and not levels_list_ready(src):
            levels(src, data)
        progress(1, "Already built")
        return 0
    # a build cut short must never look finished
    stamp_file.unlink(missing_ok=True)
    progress(0.01, T(f"Preparando {GAME['name']} ({title})", f"Setting up {GAME['name']} ({title})"))
    if not (src / ".git").exists():
        if src.exists():
            shutil.rmtree(src)
        setup(src)
    elif applied_patches(src) != patches_id():
        progress(0.08, T("Atualizando as mudanças da coleção", "Updating the collection's changes"))
        apply_patches(src)
    make_link(src / "disc", root)       # the build checks disc/PS3_GAME too
    dst = src / "game" / "EBOOT.elf"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.is_file() or sha1_file(dst) != eb_sha:
        shutil.copy2(eb, dst)
    build(src, data)
    stamp_file.write_text(json.dumps(want), encoding="utf-8")
    if with_levels:
        levels(src, data, base=0.99, span=0.0)
    progress(1, T("Pronto", "Done"))
    return 0


# --------------------------------------------------------------------- cli ---

def opts(argv):
    out, pos = {}, []
    for a in argv:
        if a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1)
            out[k] = v
        else:
            pos.append(a)
    return out, pos


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, (o, pos) = argv[0], opts(argv[1:])
    try:
        if cmd == "setup":
            setup(pos[0] if pos else Path.home() / "recomps" / "LittleBigRecomp")
            return 0
        if cmd == "build":
            build(pos[0] if pos else ".")
            return 0
        if cmd == "get-rpcs3":
            get_rpcs3()
            return 0
        if cmd == "levels":
            levels(pos[0] if pos else ".")
            return 0
        if cmd == "play":
            return play(pos[0] if pos else ".", firmware=o.get("firmware"), extra=pos[1:])
        if cmd == "prepare":
            if not o.get("data"):
                raise Failed(T("Falta --data.", "Missing --data."))
            accepted = "--accept-setup" in pos or not os.environ.get("RECOMPLAUNCHER")
            return prepare(o.get("game"), o.get("eboot"), o.get("firmware"), o["data"], "--levels" in pos, accepted)
        if cmd == "start":
            data = Path(o.get("data") or os.environ.get("RECOMPLAUNCHER_DATA", ""))
            if not str(data):
                raise Failed(T("Falta --data.", "Missing --data."))
            return play(data / "src", vfs=data / "hdd", firmware=o.get("firmware"), data=data,
                        copy=o.get("game"), extra=pos)
        print(__doc__)
        return 2
    except Wrong as e:
        print(f"wrong-input {e.args[0]} {e.args[1]}", flush=True)
        return 3
    except Failed as e:
        print(str(e), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
