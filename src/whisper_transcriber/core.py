# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Configuration and shortcut semantics, independent of the desktop toolkit."""
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import tempfile
from .formatter import DEFAULT_PROMPT

APP_ID = "io.github.whisper_transcriber"


def xdg_home(variable, default):
    directory = Path(os.environ.get(variable, ""))
    return directory if directory.is_absolute() else Path.home() / default


def config_path():
    return xdg_home("XDG_CONFIG_HOME", ".config") / APP_ID / "settings.json"


def write_private_json(path, data):
    """Create the replacement privately before writing any sensitive fields."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, filename = tempfile.mkstemp(prefix=f".{path.stem}-", dir=path.parent)
    temporary = Path(filename)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@dataclass
class Settings:
    model: str = "large-v3"
    device: str = "cuda"
    language: str = "en"
    shortcut: str = "CTRL+ALT+space"
    toggle_shortcut: str = "CTRL+ALT+r"
    controls_shortcut: str = "CTRL+ALT+d"
    mode: str = "hold"
    hold_ms: int = 350
    max_seconds: int = 300
    microphone: str = ""
    prompt: str = ""
    autostart: bool = True
    tray_click_action: str = "preferences"
    startup_mode: str = "minimized"
    output_mode: str = "type"
    ollama_enabled: bool = False
    ollama_model: str = ""
    ollama_prompt: str = DEFAULT_PROMPT

    def validate(self):
        if self.model not in {"large-v3", "large-v3-turbo", "medium"}:
            raise ValueError("Invalid model")
        if self.device not in {"cuda", "cpu"} or self.mode not in {"hold", "toggle"}:
            raise ValueError("Invalid device or mode")
        if not 0 <= self.hold_ms <= 3000 or not 5 <= self.max_seconds <= 1800:
            raise ValueError("Duration outside the allowed range")
        shortcuts = [self.shortcut, self.toggle_shortcut, self.controls_shortcut]
        if any(not value.strip() for value in shortcuts):
            raise ValueError("Enter a shortcut for each action")
        if len({value.strip().lower() for value in shortcuts}) != len(shortcuts):
            raise ValueError("Use different preferred shortcuts for each action")
        if self.language not in {"pt", "en", "es", "auto"}:
            raise ValueError("Invalid language")
        if self.tray_click_action not in {"preferences", "record", "transcription"}:
            raise ValueError("Invalid tray icon click action")
        if self.startup_mode not in {"foreground", "minimized", "transcription"}:
            raise ValueError("Invalid startup mode")
        if self.output_mode not in {"clipboard", "type"}:
            raise ValueError("Invalid text output mode")
        if (type(self.ollama_enabled) is not bool or not isinstance(self.ollama_model, str)
                or not isinstance(self.ollama_prompt, str)):
            raise ValueError("Invalid Ollama settings")
        if self.ollama_enabled and not self.ollama_model.strip():
            raise ValueError("Enter the name of an installed Ollama model")
        return self

    @classmethod
    def load(cls, path=None):
        path = path or config_path()
        if not path.exists():
            return cls()
        return cls(**json.loads(path.read_text(encoding="utf-8"))).validate()

    def save(self, path=None):
        self.validate()
        write_private_json(path or config_path(), asdict(self))


class Trigger:
    """Only one activation per physical press, including keyboard autorepeat."""
    def __init__(self, mode="hold"):
        self.mode = mode
        self.pressed = False
        self.pending = False
        self.recording = False

    def press(self, busy=False):
        if self.pressed:
            return None
        self.pressed = True
        if busy:
            return None
        if self.recording and self.mode == "toggle":
            self.recording = False
            return "stop"
        self.pending = True
        return "arm"

    def elapsed(self):
        if self.pending and self.pressed:
            self.pending = False
            self.recording = True
            return "start"

    def release(self):
        self.pressed = False
        self.pending = False
        if self.recording and self.mode == "hold":
            self.recording = False
            return "stop"

    def reset(self):
        self.pending = self.recording = False
