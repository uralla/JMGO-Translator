#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON=${PYTHON:-$(brew --prefix python@3.13)/bin/python3.13}
"$PYTHON" -c 'import tkinter; assert float(tkinter.TkVersion)>=8.6' || { echo 'Install: brew install python@3.13 python-tk@3.13'; exit 1; }
if ! .venv-modern/bin/python -c 'import tkinter; assert float(tkinter.TkVersion)>=8.6' >/dev/null 2>&1; then
    "$PYTHON" -m venv .venv-modern
fi
VENV_PY=.venv-modern/bin/python
PILLOW='Pillow>=11.3,<13'
pillow_ready() {
    "$VENV_PY" -c 'from PIL import Image, ImageTk; from importlib.metadata import version; assert (11,3) <= tuple(map(int,version("Pillow").split(".")[:2])) < (13,0)' >/dev/null 2>&1
}
install_pillow() {
    "$VENV_PY" -m pip --disable-pip-version-check install --timeout 5 --retries 0 --only-binary=:all: --index-url "$1" "$PILLOW"
}
if pillow_ready; then
    echo 'Pillow already installed; skipping download.'
else
    if [[ -n ${PIP_INDEX_URL:-} ]]; then
        echo 'Installing Pillow using configured PIP_INDEX_URL...'
        install_pillow "$PIP_INDEX_URL"
    elif ! install_pillow 'https://pypi.org/simple'; then
        echo 'PyPI unavailable or installation failed; trying Tsinghua mirror...'
        install_pillow 'https://pypi.tuna.tsinghua.edu.cn/simple'
    fi
    pillow_ready || { echo 'Pillow installation or import check failed.' >&2; exit 1; }
fi
swiftc -O vision.swift -o vision
swiftc -O translation.swift -o translation
printf '\nReady. Run: ./start.sh\n'
