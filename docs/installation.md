# Installation

On CachyOS/Arch, install the system dependencies:

```sh
sudo pacman -S uv ffmpeg wl-clipboard portaudio xdg-desktop-portal-kde layer-shell-qt
./scripts/install.sh
.venv/bin/whisper-transcriber
```

The installer creates a Python 3.12 environment, installs the CUDA version of PyTorch, registers the application in the menu, and enables autostart at the next login. The first load downloads Whisper weights (several GB); subsequent loads use the local cache. Autostart can be disabled in preferences. Do not run as root.

## Environment and dependencies

The package supports Python 3.11 through 3.13; the installer uses Python 3.12. This project's local environment was prepared in `.venv/`, with the interpreter in `.python/`; both are ignored by Git. On another machine, run the installer to recreate the environment.

The installer resolves `filelock>=4.3` and `setuptools>=78.1.1,<82` before using the CUDA 12.8 index for PyTorch. This avoids the older setuptools wheels on that index and respects PyTorch 2.11's runtime requirement. The editable installation uses an isolated build environment with `setuptools>=84.1`. The project has no lockfile. See [Validation](validation.md) for the versions tested and known dependency advisories.

On KDE/Wayland, `layer-shell-qt` supplies the native focusless overlay. The reference install uses the system QML module in `/usr/lib/qt6/qml`. On a distribution with a different module path, add its Qt 6 QML directory to `QML_IMPORT_PATH`. The module must be compatible with the Qt version used by PySide6.

## Desktop integration

The `--install-desktop` option writes:

- `$XDG_DATA_HOME/applications/io.github.whisper_transcriber.desktop` (default directory: `~/.local/share/applications/`).
- `$XDG_CONFIG_HOME/autostart/io.github.whisper_transcriber.desktop` when autostart is enabled (default directory: `~/.config/autostart/`).
- Preferences in `$XDG_CONFIG_HOME/io.github.whisper_transcriber/settings.json`.

The menu entry contains the absolute path to the executable in the virtual environment. If you move the project, recreate the virtual environment and run the desktop installer again. Autostart occurs at graphical login, rather than during boot without a session.

New configurations use English for speech recognition. Saved language choices remain unchanged; choose another language in preferences and restart to apply it. Run `--install-desktop` again to update existing desktop entries to English.

## Removal

Close the application from the tray. Remove the two `.desktop` entries above and, optionally, the preferences directory. You can then remove the virtual environment and project files. Whisper weights are usually stored in `~/.cache/whisper`; remove them only if other applications do not use them.
