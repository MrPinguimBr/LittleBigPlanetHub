#!/usr/bin/env python3
"""LittleBigPlanet (LittleBigRecomp) for the LittleBigPlanet Collection and for RecompLauncher, on Linux and Windows.

One program does everything, so the hub, RecompLauncher and the terminal run the same steps:

    lbp1.py setup <folder>                      download LittleBigRecomp and apply the hub's patches
    lbp1.py build <folder>                      lift the EBOOT and compile
    lbp1.py play  <folder>                      start the game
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
        raise Wrong("game", "Não achei PS3_GAME/PARAM.SFO. Escolha a pasta do jogo que contém PS3_GAME "
                            "(uma .iso precisa ser extraída antes).")
    info = read_sfo(root / "PS3_GAME" / "PARAM.SFO")
    title = info.get("TITLE_ID")
    if title not in GAME["title_ids"]:
        raise Wrong("game", f"Esse disco é {title or 'desconhecido'}; o port aceita "
                            f"{' ou '.join(GAME['title_ids'])} (LittleBigPlanet, EUA ou Europa).")
    return root, title


def check_eboot(path):
    p = Path(path) if path else None
    if not p or not p.is_file():
        raise Wrong("eboot", "Escolha o EBOOT.elf que o RPCS3 gerou em Utilities > Decrypt PS3 Binaries.")
    with p.open("rb") as f:
        magic = f.read(4)
    if magic.startswith(b"SCE"):
        raise Wrong("eboot", "Esse EBOOT ainda está criptografado. No RPCS3: Utilities > Decrypt PS3 Binaries, "
                             "e escolha o .elf que ele gera.")
    if magic != b"\x7fELF":
        raise Wrong("eboot", "Isso não é um EBOOT descriptografado (.elf).")
    return p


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
    p = Path(p)
    return p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction())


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
            raise Failed(f"{link} é uma pasta de verdade, não um atalho; mova-a antes.")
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
        raise Failed(f"{Path(str(cmd[0])).name} parou com o código {rc}.")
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
        raise Failed("Falta o Git. Instale o Git e tente de novo.")
    if dest.exists() and any(dest.iterdir()):
        raise Failed(f"{dest} já existe e não está vazia.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    step(0.02, "Baixando o LittleBigRecomp")
    run(["git", "clone", "--filter=blob:none", GAME["upstream"], dest])
    step(0.06, "Baixando o runtime ps3recomp")
    run(["git", "-C", dest, "checkout", "-q", "-B", "lbphub", GAME["upstream_base"]])
    if run(["git", "-C", dest, "submodule", "update", "--init", "--filter=blob:none", "ps3recomp"], check=False):
        run(["git", "-C", dest, "submodule", "update", "--init", "ps3recomp"])
    apply_patches(dest)
    step(0.1, "Mudanças da coleção aplicadas")


def apply_patches(src):
    """Put the tree back on the pinned commits and apply the patches again (an update of the hub)."""
    src = Path(src)
    ps = src / "ps3recomp"
    for repo, base in ((ps, GAME["ps3recomp_base"]), (src, GAME["upstream_base"])):
        run(["git", "-C", repo, "am", "--abort"], check=False)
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


def toolchain_missing():
    if WINDOWS:
        miss = need(["git", "cmake", "ninja"])
        if not shutil.which("clang-cl") and not Path(r"C:\Program Files\LLVM\bin\clang-cl.exe").is_file():
            miss.append("LLVM (clang-cl)")
        vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / \
            "Microsoft Visual Studio/Installer/vswhere.exe"
        if not vswhere.is_file():
            miss.append("Visual Studio 2022 Build Tools (C++)")
        return miss
    return need(["git", "clang", "clang++", "cmake", "ninja", "pkg-config", "glslangValidator"])


def build(src, data=None, on_progress=None):
    src = Path(src)
    step = on_progress or (lambda f, t: progress(f, t))
    if not (src / "game" / "EBOOT.elf").is_file():
        raise Failed("Falta game/EBOOT.elf (o EBOOT descriptografado).")
    miss = toolchain_missing()
    if miss:
        if WINDOWS:
            raise Failed("Faltam ferramentas para compilar: " + ", ".join(miss) +
                         ". Instale-as (veja o README do LittleBigPlanet Collection) e tente de novo.")
        raise Failed("Faltam ferramentas para compilar: " + ", ".join(miss) + ". No CachyOS/Arch: sudo pacman -S "
                     "--needed clang cmake ninja python pkgconf vulkan-headers vulkan-icd-loader sdl2-compat "
                     "glslang freetype2 fontconfig")
    env = build_env(data)
    ninja = re.compile(r"^\[(\d+)/(\d+)\]")

    def track(line):
        m = ninja.match(line)
        if m and int(m.group(2)):
            step(0.4 + 0.58 * int(m.group(1)) / int(m.group(2)), f"Compilando {m.group(1)}/{m.group(2)}")
        elif "lift" in line.lower() and "progress" not in line:
            step(0.3, "Traduzindo o EBOOT para C++")

    step(0.25, "Traduzindo o EBOOT e compilando (alguns minutos)")
    if WINDOWS:
        py = sys.executable
        run([py, "-m", "pip", "install", "-q", "-r", "ps3recomp/requirements.txt"], cwd=src, env=env)
        run([py, "tools/relift.py"], cwd=src, env=env, on_line=track)
        run(["cmd", "/c", r"tools\build.bat"], cwd=src, env=env, on_line=track)
    else:
        run(["bash", "tools/build-linux.sh"], cwd=src, env=env, on_line=track)
    if not (src / "build" / EXE).is_file():
        raise Failed("A compilação terminou sem gerar o executável. Veja as mensagens acima.")


# -------------------------------------------------------------------- play ---

def play(src, vfs=None, firmware=None, data=None, copy=None, extra=()):
    """Start the game and return its exit code."""
    src = Path(src)
    vfs = Path(vfs) if vfs else src / "hdd"
    if copy:
        root, _title = check_copy(copy)
        link_copy(vfs, root)
        make_link(src / "disc", root)
    elif not (vfs / "PS3_GAME").exists():
        disc = src / "disc" / "PS3_GAME"
        if not disc.is_dir():
            raise Failed("O disco não está ligado: escolha a pasta do jogo.")
        make_link(vfs / "PS3_GAME", disc)
    flash = find_firmware(firmware)
    if not flash:
        raise Failed("Não achei o firmware do PS3. Instale-o no RPCS3 (File > Install Firmware) "
                     "ou escolha a pasta dev_flash.")
    exe = src / "build" / EXE
    if not exe.is_file():
        raise Failed("O jogo ainda não foi compilado.")
    env = build_env(data)
    env["PS3_VFS_ROOT"] = str(vfs)
    env["PS3_DEV_FLASH"] = flash
    env.setdefault("SPU_INTERP_UNLIFTED", "1")
    env.setdefault("PS3_NET_SOCKETS", "1")
    if data:
        d = Path(data)
        env["LBP_SETTINGS"] = str(d / "settings.ini")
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
    try:
        proc = subprocess.Popen(cmd, cwd=str(src), env=env, stdout=subprocess.PIPE if log else None,
                                stderr=subprocess.STDOUT if log else None)
        if log:
            for raw in proc.stdout:
                log.write(raw)
                sys.stdout.buffer.write(raw)
            sys.stdout.flush()
        return proc.wait()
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


def applied_patches(src):
    f = Path(src) / ".lbphub-patches"
    return f.read_text(encoding="utf-8").strip() if f.is_file() else ""


def link_copy(vfs, root):
    make_link(Path(vfs) / "PS3_GAME", Path(root) / "PS3_GAME")


# -------------------------------------------------- RecompLauncher's steps ---

def stamp_of(src, eboot_sha):
    return {"build": BUILD_VERSION, "patches": patches_id(), "eboot": eboot_sha, "system": os.name}


def prepare(game, eboot, firmware, data):
    data = Path(data)
    root, title = check_copy(game)
    eb = check_eboot(eboot)
    if firmware and not find_firmware(firmware):
        raise Wrong("firmware", "Não achei o firmware nessa pasta. Escolha a pasta dev_flash do RPCS3 "
                                "(ou a pasta do RPCS3), depois de instalar o firmware nele.")
    if not find_firmware(firmware):
        say("Aviso: o firmware do PS3 não foi encontrado. Instale-o no RPCS3 (File > Install Firmware) "
            "antes de jogar, ou escolha a pasta dev_flash na configuração do jogo.")
    src, vfs = data / "src", data / "hdd"
    stamp_file = data / "build.json"
    eb_sha = sha1_file(eb)
    want = stamp_of(src, eb_sha)
    link_copy(vfs, root)
    try:
        have = json.loads(stamp_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        have = None
    if have == want and (src / "build" / EXE).is_file():
        progress(1, "Already built")
        return 0
    # a build cut short must never look finished
    stamp_file.unlink(missing_ok=True)
    progress(0.01, f"Preparando {GAME['name']} ({title})")
    if not (src / ".git").exists():
        if src.exists():
            shutil.rmtree(src)
        setup(src)
    elif applied_patches(src) != patches_id():
        progress(0.08, "Atualizando as mudanças da coleção")
        apply_patches(src)
    make_link(src / "disc", root)       # the build checks disc/PS3_GAME too
    dst = src / "game" / "EBOOT.elf"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.is_file() or sha1_file(dst) != eb_sha:
        shutil.copy2(eb, dst)
    build(src, data)
    stamp_file.write_text(json.dumps(want), encoding="utf-8")
    progress(1, "Pronto")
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
        if cmd == "play":
            return play(pos[0] if pos else ".", firmware=o.get("firmware"), extra=pos[1:])
        if cmd == "prepare":
            if not o.get("data"):
                raise Failed("Falta --data.")
            return prepare(o.get("game"), o.get("eboot"), o.get("firmware"), o["data"])
        if cmd == "start":
            data = Path(o.get("data") or os.environ.get("RECOMPLAUNCHER_DATA", ""))
            if not str(data):
                raise Failed("Falta --data.")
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
