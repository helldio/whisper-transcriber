# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

from pathlib import Path
import sys
from .core import APP_ID, xdg_home


def desktop_entry():
    # Desktop Entry escaping differs from shell quoting.
    executable = str(Path(sys.executable).parent / "whisper-transcriber")
    escaped = executable.replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%')
    return f'''[Desktop Entry]
Type=Application
Name=Whisper Transcriber
Comment=Local dictation with Whisper
Exec="{escaped}"
Icon=audio-input-microphone
Terminal=false
Categories=AudioVideo;Audio;
StartupNotify=false
'''


def install_desktop(autostart):
    data = xdg_home("XDG_DATA_HOME", ".local/share") / "applications"
    config = xdg_home("XDG_CONFIG_HOME", ".config") / "autostart"
    data.mkdir(parents=True, exist_ok=True)
    (data / f"{APP_ID}.desktop").write_text(desktop_entry())
    target = config / f"{APP_ID}.desktop"
    if autostart:
        config.mkdir(parents=True, exist_ok=True)
        target.write_text(desktop_entry())
    else:
        target.unlink(missing_ok=True)
