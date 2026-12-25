"""Scoped keep-above support where Qt's Wayland hint is ignored by KWin."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication


class KWinStacking(QObject):
    failed = Signal(str)
    prepared = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.title = parent.windowTitle()
        self.command = (shutil.which("qdbus6")
                        if QApplication.instance().platformName() == "wayland"
                        and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")
                        else None)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kwin-stacking")
        self.plugin = None
        self.enabled = False
        self.closed = False
        self.submitted = False
        QApplication.instance().aboutToQuit.connect(self.close)

    def set_enabled(self, enabled):
        if self.closed or self.enabled == enabled:
            return
        self.enabled = enabled
        if self.command:
            if enabled and not self.submitted:
                self.title = self.parent().windowTitle()
            self.parent().setWindowTitle(self.title + (" · Active" if enabled else ""))
            if enabled and not self.submitted:
                self.submitted = True
                self.executor.submit(self.load_script)

    def call(self, path, method, *args):
        return subprocess.run([self.command, "org.kde.KWin", path, method, *args],
                              capture_output=True, text=True, check=True, timeout=5).stdout.strip()

    def unload(self, plugin):
        self.call("/Scripting", "org.kde.kwin.Scripting.unloadScript", plugin)

    def load_script(self):
        plugin = "whisper_stacking_" + uuid.uuid4().hex
        loaded = False
        try:
            # Scope every change to this process and this specific application window.
            script = """
const ownPid = %s;
const title = %s;
const activeTitle = title + " · Active";
function isControl(window) {
    return window && window.pid === ownPid && (window.caption === title || window.caption === activeTitle);
}
let previous = workspace.activeWindow;
function preserveFocus(window) {
    if (isControl(window)) {
        if (previous && workspace.windowList().indexOf(previous) !== -1 && !previous.minimized) {
            workspace.activeWindow = previous;
        }
    } else if (window) {
        previous = window;
    }
}
workspace.windowActivated.connect(preserveFocus);
workspace.windowRemoved.connect(function(window) { if (previous === window) previous = null; });
function attach(window) {
    if (window.pid !== ownPid || (window.caption !== title && window.caption !== activeTitle)) return;
    function update() { window.keepAbove = window.caption === activeTitle; }
    window.captionChanged.connect(update);
    window.skipTaskbar = true;
    window.skipSwitcher = true;
    update();
    preserveFocus(workspace.activeWindow);
}
workspace.windowList().forEach(attach);
workspace.windowAdded.connect(attach);
""" % (os.getpid(), json.dumps(self.title))
            with tempfile.TemporaryDirectory(prefix="whisper-stacking-") as directory:
                path = Path(directory) / "stacking.js"
                path.write_text(script)
                ident = self.call("/Scripting", "org.kde.kwin.Scripting.loadScript", str(path), plugin)
                loaded = True
                self.call(f"/Scripting/Script{int(ident)}", "org.kde.kwin.Script.run")
            self.plugin = plugin
            self.prepared.emit()
        except Exception:
            if loaded:
                try:
                    self.unload(plugin)
                except Exception:
                    pass
            self.failed.emit("KDE focus protection could not be applied. Dictation controls will stay hidden; use the global shortcut or tray to record.")

    def release(self):
        if self.plugin:
            try:
                self.unload(self.plugin)
                self.plugin = None
            except Exception:
                self.failed.emit("KDE keep-above cleanup could not be completed.")

    def close(self):
        if self.closed:
            return
        self.set_enabled(False)
        self.closed = True
        if self.command:
            self.executor.submit(self.release)
        self.executor.shutdown(wait=True)
