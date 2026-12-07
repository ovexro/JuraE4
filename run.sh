#!/bin/bash
cd "$(dirname "$0")"
source .venv/bin/activate
# full path in the process list, so uninstall.sh can find and stop it
exec python3 "$PWD/jura_app.py" "$@"
