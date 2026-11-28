#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON=${PYTHON:-$(brew --prefix python@3.13)/bin/python3.13}
"$PYTHON" -c 'import tkinter; assert float(tkinter.TkVersion)>=8.6' || { echo 'Install: brew install python@3.13 python-tk@3.13'; exit 1; }
"$PYTHON" -m venv .venv-modern
.venv-modern/bin/python -m pip install 'Pillow>=11.3,<13'
swiftc -O vision.swift -o vision
swiftc -O translation.swift -o translation
printf '\nReady. Run: bash start.sh\n'
