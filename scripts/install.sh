#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if ! command -v uv >/dev/null; then
  echo 'Instale uv primeiro. No CachyOS/Arch: sudo pacman -S uv'
  exit 1
fi
for executable in ffmpeg wl-copy; do
  if ! command -v "$executable" >/dev/null; then
    echo 'Dependências do sistema: sudo pacman -S ffmpeg wl-clipboard portaudio xdg-desktop-portal-kde'
    exit 1
  fi
done
if [ ! -x .venv/bin/python ]; then
  uv venv --python 3.12 .venv
fi
uv pip install --python .venv/bin/python 'torch>=2.7,<3' --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv/bin/python -e .
.venv/bin/whisper-transcriber --install-desktop
printf '\nInstalado. Abra Whisper Transcriber no menu de aplicativos.\n'
