import os
from pathlib import Path
import sys
from .core import APP_ID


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
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "applications"
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart"
    data.mkdir(parents=True, exist_ok=True)
    (data / f"{APP_ID}.desktop").write_text(desktop_entry())
    target = config / f"{APP_ID}.desktop"
    if autostart:
        config.mkdir(parents=True, exist_ok=True)
        target.write_text(desktop_entry())
    else:
        target.unlink(missing_ok=True)
