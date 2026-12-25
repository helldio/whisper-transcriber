# Whisper Transcriber

[![License GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-blue.svg)](LICENSE)

Local dictation for Linux/Wayland, with an English interface and a focus on KDE Plasma. Uses Whisper **large-v3** by default with CUDA acceleration, initially validated on the RTX 5090.

- Dedicated shortcut settings for showing controls, Start/Stop, and hold-to-talk, with actual KDE assignments.
- Hold to talk and press to start/stop modes.
- Translucent capsule with real-time audio levels.
- Discreet dictation capsule with Start/Stop, without taking focus from your text field.
- Text copied or typed into the focused application, without saving audio to disk.
- Optional transcript cleanup through an installed local Ollama model before delivery.
- Automatic startup at login and preferences accessible from the tray.

![Recording indicator](artifacts/capsule.png)

## Getting started

On CachyOS/Arch:

```sh
sudo pacman -S uv ffmpeg wl-clipboard portaudio xdg-desktop-portal-kde layer-shell-qt
./scripts/install.sh
.venv/bin/whisper-transcriber
```

The first model load downloads the weights. Confirm the shortcut in the KDE dialog and wait for the model to become ready. By default, hold **Ctrl+Alt+Space** for at least **350 ms**, speak, and release to transcribe. Grant keyboard permission and dictate into the focused text field. Existing clipboard configurations can switch to direct typing in preferences. New configurations default to English speech recognition; existing language preferences are preserved.

## Documentation

- [Index](docs/README.md)
- [Installation and desktop integration](docs/installation.md)
- [Usage, configuration, and limitations](docs/usage.md)
- [Architecture](docs/architecture.md)
- [Development and testing](docs/development.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Completed validation and pending checks](docs/validation.md)
- [Agent guidelines](AGENTS.md)

Super alone depends on compositor support. On KDE/Wayland the capsule uses a native overlay with keyboard focus disabled. Other compositors control placement and stacking. Text is produced after recording; there is no incremental transcription. Direct typing requires system keyboard permission, which is remembered between launches when the desktop grants persistent authorization.

## License

Copyright © 2026 [helldio](https://github.com/helldio).

Whisper Transcriber is licensed under the [GNU General Public License, version 3 only](LICENSE) (`GPL-3.0-only`). Third-party dependencies and model weights retain their own licenses.
