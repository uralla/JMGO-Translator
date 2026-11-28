#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
for python in .venv-modern/bin/python .venv/bin/python; do
  if [[ -x "$python" ]] && "$python" -c 'import tkinter; from PIL import ImageTk; assert float(tkinter.TkVersion) >= 8.6' 2>/dev/null; then
    exec "$python" jmgo.py
  fi
done
printf '%s\n' 'Современный Python/Tk не найден. Запустите bash setup.sh.' >&2
exit 1
