# JMGO Translator

**Read and control a Chinese-language projector from your Mac, in Russian or English.**

JMGO Translator is an independent macOS utility for owners of Chinese-market JMGO projectors. It mirrors the Android interface over ADB, recognizes Chinese text with Apple Vision and draws translated labels over the original screenshot. You can navigate the projector directly from the same window.

[Инструкция на русском языке](README.ru.md)

## Why this project exists

Some Chinese-market projectors have no usable English-language settings menu. On the tested JMGO N5 Ultra, the factory settings application explicitly selects Simplified Chinese even when Android's per-app language is changed. This utility translates the screen on the Mac instead of modifying the projector's firmware.

## Features

- Russian, English and original-screen modes.
- Local Chinese OCR using Apple Vision.
- A small curated projector terminology dictionary and optional Apple Translation fallback.
- Persistent local translation cache.
- Mouse, keyboard and on-screen remote controls.
- ADB discovery on the local network, including dynamic wireless debugging ports.
- Screenshot-based updates with change detection and atomic rendering of translated frames.

No root, firmware replacement, modified system APK or cloud translation API is needed. Internet access is required for installation and downloading Apple's language models; translation can subsequently run locally.

## Requirements

- A Mac running a macOS release with the standalone Apple Translation API (macOS 26 or later), with a matching Swift SDK. Tested on Apple Silicon with macOS 27 and Swift 6.4.
- Xcode Command Line Tools or Xcode, Homebrew, Python 3.13 with modern Tk, and Android platform tools.
- An Android projector with ADB screenshot and input access. Tested device: Chinese-market JMGO N5 Ultra, Android 14.
- Mac and projector on the same trusted local network.

## Installation

Install Homebrew from [brew.sh](https://brew.sh/) if needed, then run:

```bash
xcode-select --install  # skip if already installed
brew install python@3.13 python-tk@3.13
brew install --cask android-platform-tools

git clone https://github.com/uralla/JMGO-Translator.git
cd JMGO-Translator
bash setup.sh
```

If pip cannot reach PyPI, retry with a trusted package index using `PIP_INDEX_URL=... bash setup.sh`.

For automatic translation, open **System Settings → General → Language & Region → Translation Languages** on the Mac. Download Simplified Chinese, Russian and English. Without installed language models, the dictionary still works.

## Connect your projector

1. Enable ADB debugging and wireless debugging on your own projector. On the tested JMGO firmware, the Developer section of SystemUI Tuner was needed to enable wireless debugging after the factory ADB switch was enabled. Other firmware may differ.
2. Approve wireless debugging only on your trusted network. If Android requires pairing, use its pairing code and pairing port with `adb pair IP:PAIRING_PORT`.
3. Run `adb mdns services` to discover the actual connection port. If necessary, connect with `adb connect IP:CONNECT_PORT`. The connection port can change after restarting the projector.
4. Verify that `adb devices -l` reports the projector as `device`.

Do not assume the wireless port is 5555. The pairing and connection ports may be different.

## Run

```bash
bash start.sh
```

Enter your projector's IP address in the top field and click the refresh/connect button (Обновить / подключить). Alternatively, start with the environment variable `JMGO_IP` set to the projector IP.

Choose Russian, English or Original. Use the mouse or the arrow keys, Enter, Escape/Backspace and Home; the bottom buttons also emulate the remote. Some projector menus accept only directional input. Hover over translated labels to see the full translation.

## Privacy and safety

Screenshots, OCR and translations are processed on the Mac. The translation cache stays local. The public repository does not include vendor APKs, extracted firmware dictionaries, device IPs or personal screenshots. If you have your own compatible dictionary from a previous installation, keep it in `dictionary.local.json` (ignored by Git).

ADB provides powerful device access. Use it only on a trusted network, and disable wireless debugging when finished. The application does not automatically disable ADB or alter the firmware. Always check the original text before confirming destructive settings such as factory reset.

## Current status

Version 0.2 is an experimental screenshot-based prototype, not a continuous scrcpy stream. Recognition and translation can be inaccurate; labels can be omitted if there is not enough room. Single-character Chinese labels may be skipped. Protected video may be black. Only the tested hardware/software combination is known to work; other models are unverified.

Planned: better technical terminology (HDR, MEMC, optics), short-label recognition, user dictionary editor, active-menu translation, faster refresh and a convenient launch command.

## Project layout

- `jmgo.py` — GUI, device connection and capture/control loop.
- `overlay.py` — text placement and frame rendering.
- `dictionary.py` / `dictionary.json` — curated translation lookup.
- `vision.swift` — Apple Vision OCR.
- `translation.swift` — local Apple Translation helper.
- `setup.sh` / `start.sh` — installation and launch.

Independent community project; not affiliated with JMGO or Apple. License terms have not yet been selected.
