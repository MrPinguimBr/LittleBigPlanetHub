#!/usr/bin/env bash
# Abre a central do LittleBigPlanet Collection no navegador.
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/hub/collection.py" "$@"
