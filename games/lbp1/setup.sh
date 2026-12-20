#!/bin/sh
# games/lbp1/setup.sh [pasta]: o mesmo que "lbp1.py setup" (padrão: ~/recomps/LittleBigRecomp)
exec python3 "$(cd "$(dirname "$0")" && pwd)/lbp1.py" setup "$@"
