#!/usr/bin/env sh
# Linux / macOS: ./run.sh
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
echo "NEXTTECH: http://127.0.0.1:8000"
exec .venv/bin/python serve.py
