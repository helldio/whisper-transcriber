#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if ! command -v uv >/dev/null; then
  echo 'Install uv first. On CachyOS/Arch: sudo pacman -S uv'
  exit 1
fi
for executable in ffmpeg wl-copy; do
  if ! command -v "$executable" >/dev/null; then
    echo 'System dependencies: sudo pacman -S ffmpeg wl-clipboard portaudio xdg-desktop-portal-kde layer-shell-qt'
    exit 1
  fi
done
if [ ! -x .venv/bin/python ]; then
  uv venv --python 3.12 .venv
fi
# The CUDA 12.8 index only carries older setuptools wheels. Install patched
# versions from PyPI first, respecting the PyTorch 2.11 runtime constraint.
uv pip install --python .venv/bin/python 'setuptools>=78.1.1,<82' 'filelock>=4.3'
uv pip install --python .venv/bin/python 'torch>=2.7,<3' --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv/bin/python -e .
.venv/bin/whisper-transcriber --install-desktop
printf '\nInstalled. Open Whisper Transcriber from the application menu.\n'
