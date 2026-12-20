#!/usr/bin/env bash
# Instala o LittleBigPlanet (LittleBigRecomp) com as mudanças do hub.
#   games/lbp1/setup.sh [pasta]     (padrão: ~/recomps/LittleBigRecomp)
# Baixa o projeto original no commit fixado, o runtime ps3recomp no commit
# que ele usa, e aplica os patches deste repositório nos dois. Não baixa
# nada do jogo: o disco, o EBOOT descriptografado e o firmware são seus.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:-$HOME/recomps/LittleBigRecomp}"
URL="https://github.com/meandmydawgcoco-collab/LittleBigRecomp"
BASE="$(sed -n 's/.*"upstream_base": *"\([0-9a-f]*\)".*/\1/p' "$HERE/game.json")"
PSBASE="$(sed -n 's/.*"ps3recomp_base": *"\([0-9a-f]*\)".*/\1/p' "$HERE/game.json")"
ID=(-c user.name="${GIT_AUTHOR_NAME:-LBP Hub}" -c user.email="${GIT_AUTHOR_EMAIL:-lbphub@localhost}")

say() { printf '\033[1;36m==\033[0m %s\n' "$*"; }
command -v git >/dev/null || { echo "Precisa do git instalado." >&2; exit 1; }
if [ -e "$DEST" ]; then
    echo "A pasta $DEST já existe. Escolha outra ou mova a atual antes." >&2
    exit 1
fi

say "Baixando o LittleBigRecomp para $DEST"
mkdir -p "$(dirname "$DEST")"
git clone --filter=blob:none "$URL" "$DEST"
cd "$DEST"
git checkout -q -B lbphub "$BASE"

say "Baixando o runtime ps3recomp"
git submodule update --init --filter=blob:none ps3recomp 2>/dev/null || git submodule update --init ps3recomp
(cd ps3recomp && git checkout -q -B lbphub "$PSBASE")

say "Aplicando as mudanças do hub no runtime"
(cd ps3recomp && git "${ID[@]}" am -q "$HERE"/patches/ps3recomp/*.patch)
say "Aplicando as mudanças do hub no jogo"
git "${ID[@]}" am -q "$HERE"/patches/lbr/*.patch

say "Pronto. Próximos passos (a central faz isso por você):"
echo "  1. ligue a pasta do seu disco: ln -s \"/caminho/do/LittleBigPlanet\" \"$DEST/disc\""
echo "  2. copie o EBOOT descriptografado pelo RPCS3 para $DEST/game/EBOOT.elf"
echo "  3. compile: bash \"$DEST/tools/build-linux.sh\""
