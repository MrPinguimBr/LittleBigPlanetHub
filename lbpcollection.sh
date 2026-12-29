#!/usr/bin/env bash
# Abre o app do LittleBigPlanet Collection (uma janela própria, sem navegador).
#   ./lbpcollection.sh            abre o app
#   ./lbpcollection.sh --atalho   põe o app no menu de aplicativos (e tira com --sem-atalho)
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESKTOP="${XDG_DATA_HOME:-$HOME/.local/share}/applications/lbpcollection.desktop"
case "$1" in
    --atalho|--shortcut)
        mkdir -p "$(dirname "$DESKTOP")"
        cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=LittleBigPlanet Collection
Comment=Install, build and play the LittleBigPlanet recompilations
Exec="$HERE/lbpcollection.sh"
Icon=$HERE/hub/icon.png
Terminal=false
Categories=Game;
StartupWMClass=lbpcollection
EOF
        echo "Atalho criado / shortcut made: $DESKTOP"
        exit 0 ;;
    --sem-atalho|--no-shortcut)
        rm -f "$DESKTOP"; echo "Atalho removido / shortcut removed."; exit 0 ;;
esac
PY="$(command -v python3 || command -v python)"
if [ -z "$PY" ]; then
    echo "Falta o Python 3 / Python 3 is missing (CachyOS/Arch: sudo pacman -S python)." >&2
    exit 1
fi
exec "$PY" "$HERE/hub/app.py" "$@"
