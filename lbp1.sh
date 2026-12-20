#!/bin/sh
# LittleBigPlanet: RecompLauncher's setup step and Play on Linux (and the terminal's).
HERE="$(cd "$(dirname "$0")" && pwd)"
PY="$(command -v python3 || command -v python)"
if [ -z "$PY" ]; then
    echo "Missing: Python 3."
    echo "Falta o Python 3. Instale-o (CachyOS/Arch: sudo pacman -S python) e tente de novo."
    exit 1
fi
exec "$PY" "$HERE/games/lbp1/lbp1.py" "$@"
