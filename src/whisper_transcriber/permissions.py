# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Private portal authorization state, kept separate from user preferences."""
import json
from pathlib import Path

from .core import APP_ID, write_private_json, xdg_home


class KeyboardPermission:
    def __init__(self, path=None):
        state = xdg_home("XDG_STATE_HOME", ".local/state")
        self.path = Path(path) if path is not None else state / APP_ID / "keyboard-permission.json"

    def take(self):
        """Consume a single-use restore token before attempting to restore it."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        finally:
            self.path.unlink(missing_ok=True)
        token = data.get("restore_token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise ValueError("Invalid keyboard permission state")
        return token

    def save(self, token):
        write_private_json(self.path, {"restore_token": token})
