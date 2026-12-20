#!/usr/bin/env bash
# Abre a central do LBP Hub no navegador.
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/hub/lbphub.py" "$@"
