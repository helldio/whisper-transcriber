"""Private portal authorization state, kept separate from user preferences."""
import json
import os
from pathlib import Path
import tempfile

from .core import APP_ID


class KeyboardPermission:
    def __init__(self, path=None):
        state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        if not state.is_absolute():
            state = Path.home() / ".local/state"
        self.path = Path(path) if path is not None else state / APP_ID / "keyboard-permission.json"

    def take(self):
        """Consume a single-use restore token before attempting to restore it."""
        try:
            data = json.loads(self.path.read_text())
        except FileNotFoundError:
            return None
        finally:
            self.path.unlink(missing_ok=True)
        token = data.get("restore_token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise ValueError("Invalid keyboard permission state")
        return token

    def save(self, token):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor, filename = tempfile.mkstemp(prefix=".keyboard-permission-", dir=self.path.parent)
        temporary = Path(filename)
        try:
            with os.fdopen(descriptor, "w") as stream:
                json.dump({"restore_token": token}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(self.path)
        finally:
            temporary.unlink(missing_ok=True)
