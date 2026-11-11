"""Configuration and shortcut semantics, independent of the desktop toolkit."""
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path

APP_ID = "io.github.whisper_transcriber"


def config_path():
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_ID / "settings.json"


@dataclass
class Settings:
    model: str = "large-v3"
    device: str = "cuda"
    language: str = "pt"
    shortcut: str = "CTRL+ALT+space"
    mode: str = "hold"
    hold_ms: int = 350
    max_seconds: int = 300
    microphone: str = ""
    prompt: str = ""
    autostart: bool = True

    def validate(self):
        if self.model not in {"large-v3", "large-v3-turbo", "medium"}:
            raise ValueError("Modelo inválido")
        if self.device not in {"cuda", "cpu"} or self.mode not in {"hold", "toggle"}:
            raise ValueError("Dispositivo ou modo inválido")
        if not 0 <= self.hold_ms <= 3000 or not 5 <= self.max_seconds <= 1800:
            raise ValueError("Duração fora do intervalo permitido")
        if not self.shortcut.strip():
            raise ValueError("Informe um atalho")
        if self.language not in {"pt", "en", "es", "auto"}:
            raise ValueError("Idioma inválido")
        return self

    @classmethod
    def load(cls, path=None):
        path = path or config_path()
        if not path.exists():
            return cls()
        return cls(**json.loads(path.read_text())).validate()

    def save(self, path=None):
        self.validate()
        path = path or config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False))
        temp.chmod(0o600)
        temp.replace(path)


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
