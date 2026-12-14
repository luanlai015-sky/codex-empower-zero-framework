#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export CODEX_EMPOWER_ALLOW_CUSTOM_ENDPOINT=1
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
