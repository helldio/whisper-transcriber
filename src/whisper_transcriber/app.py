# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

import argparse
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from PySide6.QtCore import QLockFile, QStandardPaths, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon
from .core import APP_ID, Settings, Trigger
from .desktop import install_desktop
from .ui import Capsule, Preferences, Transcript, ShortcutSettings


class Application:
    def __init__(self, app, settings, preview=False):
        self.app, self.settings = app, settings
        self.saved_settings = settings
        self.preview = preview
        self.startup_minimized = False
        self.ready = False
        self.busy = False
        self.recording = False
        self.trigger = Trigger(settings.mode)
        self.toggle_trigger = Trigger("toggle")
        self.shortcut_bindings = {}
        self.shortcut_dialog = None
        self.controls_pinned = False
        self.capsule = Capsule(self.toggle)
        self.transcript = Transcript(self.copy, self.show_preferences)
        self.capsule.overlay.failed.connect(self.notify)
        self.text_input = None
        self.delivering = False
        self.preferences = None
        self.hide_timer = QTimer()
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.capsule.hide)
        self.hold_timer = QTimer()
        self.hold_timer.setSingleShot(True)
        self.hold_timer.timeout.connect(self.activate_after_delay)
        self.toggle_hold_timer = QTimer()
        self.toggle_hold_timer.setSingleShot(True)
        self.toggle_hold_timer.timeout.connect(self.activate_toggle_after_delay)
        self.tick = QTimer()
        self.tick.timeout.connect(self.update_audio)
        self.tick.start(33)
        self.tray = QSystemTrayIcon(self.icon(), app)
        menu = QMenu()
        self.status = menu.addAction("Preparing model…")
        self.status.setEnabled(False)
        menu.addSeparator()
        self.record_action = menu.addAction("Start recording", self.toggle)
        self.controls_action = menu.addAction("Keep controls visible")
        self.controls_action.setCheckable(True)
        self.controls_action.triggered.connect(self.set_controls_pinned)
        self.hide_action = menu.addAction("Hide controls", lambda: self.set_controls_pinned(False))
        menu.addAction("Last transcript", self.show_last_transcript)
        menu.addAction("Shortcuts…", self.show_shortcuts)
        menu.addAction("Preferences", self.show_preferences)
        menu.addSeparator()
        menu.addAction("Quit", self.quit)
        self.tray.setContextMenu(menu)
        self.menu = menu
        menu.aboutToShow.connect(self.update_menu)
        self.capsule.menu_requested.connect(menu.popup)
        self.tray.setToolTip("Whisper Transcriber\nWaiting for system shortcuts…")
        self.tray.activated.connect(self.tray_clicked)
        self.tray.show()
        app.aboutToQuit.connect(self.close)
        if preview:
            self.capsule.display("Listening", True)
            self.status.setText("Visual preview — no recording")
            self.show_preferences()
            self.transcript.set_state("Visual preview — no recording")
            self.show_transcription()
            return
        from .audio import Recorder
        from .engine import Engine
        self.recorder = Recorder(settings.max_seconds, settings.microphone)
        self.engine = Engine(settings)
        self.engine.loaded.connect(self.loaded)
        self.engine.result.connect(self.result)
        self.engine.failed.connect(self.error)
        self.engine.formatting.connect(self.formatting)
        self.engine.formatting_failed.connect(self.notify)
        self.connect_shortcuts()
        self.configure_text_input()
        self.show_startup()
        self.engine.load()

    def connect_shortcuts(self):
        from .portal import Shortcuts
        self.portal = Shortcuts(self.settings.shortcut, self.settings.toggle_shortcut, self.settings.controls_shortcut)
        self.portal.action_activated.connect(self.shortcut_press)
        self.portal.action_deactivated.connect(self.shortcut_release)
        self.portal.bindings_changed.connect(self.shortcuts_changed)
        self.portal.ready.connect(self.shortcut_ready)
        self.portal.failed.connect(self.shortcut_error)
        self.portal.start()

    def shortcuts_changed(self, bindings):
        self.shortcut_bindings = bindings
        if not bindings:
            self.tray.setToolTip("Whisper Transcriber\nWaiting for system shortcuts…")
        if self.shortcut_dialog:
            self.shortcut_dialog.set_bindings(bindings)

    def show_shortcuts(self):
        if self.shortcut_dialog is None:
            self.shortcut_dialog = ShortcutSettings(self.settings, self.configure_shortcuts,
                self.reconnect_shortcuts, self.save_shortcut_behavior, self.refresh_shortcuts)
        self.shortcut_dialog.set_bindings(self.shortcut_bindings)
        self.refresh_shortcuts()
        self.shortcut_dialog.showNormal()
        self.shortcut_dialog.raise_()
        self.shortcut_dialog.activateWindow()

    def configure_shortcuts(self):
        if not self.preview:
            try:
                self.portal.configure()
            except Exception as exc:
                self.shortcut_error(str(exc))

    def refresh_shortcuts(self):
        if not self.preview:
            try:
                self.portal.submit(self.portal.refresh())
            except Exception as exc:
                self.shortcut_error(str(exc))

    def reconnect_shortcuts(self):
        if self.preview:
            return
        if self.recording or self.busy:
            self.notify("Wait until dictation finishes before reconnecting shortcuts.")
            return
        self.hold_timer.stop()
        self.toggle_hold_timer.stop()
        self.trigger = Trigger(self.settings.mode)
        self.toggle_trigger = Trigger("toggle")
        self.shortcuts_changed({})
        if self.portal.thread.is_alive() and self.portal.loop and self.portal.loop.is_running():
            self.portal.reconnect()
        else:
            self.connect_shortcuts()

    def save_shortcut_behavior(self, mode, hold_ms):
        if self.recording or self.busy:
            raise ValueError("Wait until dictation finishes before changing shortcut behavior.")
        from dataclasses import replace
        settings = replace(Settings.load(), mode=mode, hold_ms=hold_ms)
        settings.save()
        self.settings.mode, self.settings.hold_ms = mode, hold_ms
        self.saved_settings.mode, self.saved_settings.hold_ms = mode, hold_ms
        self.trigger.mode = mode

    def shortcut_press(self, action):
        if action == "controls":
            self.show_transcription()
        elif action == "dictate":
            if not self.toggle_trigger.pressed:
                self.press()
        elif action == "toggle":
            self.toggle_trigger.recording = self.recording
            result = self.toggle_trigger.press(busy=self.busy or not self.ready or self.trigger.pressed)
            if result == "arm":
                self.toggle_hold_timer.start(self.settings.hold_ms)
            elif result == "stop":
                self.stop()

    def shortcut_release(self, action):
        if action == "dictate" and self.trigger.pressed:
            self.release()
        elif action == "toggle":
            self.toggle_hold_timer.stop()
            self.toggle_trigger.release()

    def activate_toggle_after_delay(self):
        if self.toggle_trigger.elapsed() == "start":
            self.start()

    def configure_text_input(self):
        if self.settings.output_mode == "type" and self.text_input is None:
            from .portal import TextInput
            self.text_input = TextInput()
            self.text_input.warning.connect(self.notify)
            self.text_input.ready.connect(self.typing_ready)
            self.text_input.failed.connect(self.typing_failed)
            self.text_input.completed.connect(self.typing_completed)
            self.text_input.start()

    def show_startup(self):
        tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.startup_minimized = self.settings.startup_mode == "minimized" and tray_available
        if not self.startup_minimized:
            self.capsule.display("Loading Whisper…")
            if self.settings.startup_mode == "foreground":
                self.show_preferences()
            else:
                self.show_transcription()
        if not tray_available:
            self.show_transcription()

    @staticmethod
    def icon():
        pix = QPixmap(64, 64)
        pix.fill(QColor("transparent"))
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor("#1b2a38"))
        p.setPen(QColor("#79e2cf"))
        p.drawRoundedRect(3, 3, 58, 58, 18, 18)
        for x, h in [(17, 13), (25, 27), (33, 37), (41, 22), (49, 10)]:
            p.drawLine(x, 32 - h // 2, x, 32 + h // 2)
        p.end()
        return QIcon(pix)

    def notify(self, text):
        self.tray.showMessage("Whisper", text, QSystemTrayIcon.Information, 6000)

    def flash(self, text, ms=2200):
        if self.recording or self.busy:
            return
        self.hide_timer.stop()
        self.capsule.display(text)
        if not self.controls_pinned:
            self.hide_timer.start(ms)

    def loaded(self, text):
        logging.info("Model ready: %s", text)
        self.ready = True
        self.status.setText(text)
        self.refresh_transcription("Ready to listen")
        if not self.startup_minimized:
            self.flash("Ready to listen")

    def shortcut_ready(self, text):
        logging.info("Shortcut registered: %s", text)
        self.tray.setToolTip("Whisper Transcriber\n" + text.replace(" · ", "\n"))

    def shortcut_error(self, text):
        logging.warning("%s", text)
        self.tray.setToolTip("Whisper Transcriber\nShortcuts need attention — open Shortcuts…")
        if self.shortcut_dialog:
            self.shortcut_dialog.set_error(text)
        self.notify(text + ". You can record from the tray menu.")

    def error(self, text):
        logging.error("Dictation failed. See the application notification for details.")
        self.busy = False
        self.refresh_transcription("Error — open Last transcript for details")
        self.trigger.reset()
        self.status.setText("Error — see notification")
        self.flash("Something went wrong", 5000)
        self.notify(text)
        # Persistent, inspectable error even when desktop notifications are suppressed.
        self.transcript.text.setPlainText(text)

    def press(self):
        action = self.trigger.press(busy=self.busy or not self.ready)
        if action == "arm":
            self.hold_timer.start(self.settings.hold_ms)
        elif action == "stop":
            self.stop()

    def release(self):
        self.hold_timer.stop()
        if self.trigger.release() == "stop":
            self.stop()

    def activate_after_delay(self):
        if self.trigger.elapsed() == "start":
            self.start()

    def toggle(self):
        if self.preview:
            return
        if self.recording:
            self.stop()
        elif self.ready and not self.busy:
            self.start()

    def start(self):
        if self.recording or self.busy or not self.ready:
            self.trigger.reset()
            return
        try:
            self.recorder.start()
            self.recording = True
            self.started_at = time.monotonic()
            self.trigger.recording = True
            self.hide_timer.stop()
            self.capsule.seconds = 0
            self.capsule.display("Listening", True)
            self.refresh_transcription("Listening…")
        except Exception as exc:
            self.error(f"Could not open the microphone: {exc}")

    def stop(self):
        self.trigger.reset()
        self.toggle_trigger.reset()
        self.hold_timer.stop()
        self.toggle_hold_timer.stop()
        if not self.recording:
            return
        self.recording = False
        try:
            audio, rate = self.recorder.stop()
            if self.recorder.overflow:
                self.notify("Audio was lost during capture; the transcript may contain gaps.")
            self.busy = True
            self.hide_timer.stop()
            self.capsule.display("Transcribing…")
            self.refresh_transcription("Transcribing…")
            self.engine.transcribe(audio, rate)
        except Exception as exc:
            self.error(str(exc))

    def update_audio(self):
        if self.preview:
            import math
            self.capsule.levels = [0.1 + 0.75 * abs(math.sin(i * 0.51 + self.capsule.phase)) for i in range(36)]
        elif self.recording:
            self.capsule.levels, self.capsule.seconds = self.recorder.snapshot()
            if not self.recorder.stream.active:
                self.stop()
                self.notify("The microphone was disconnected. Captured audio will be transcribed.")
            elif time.monotonic() - self.started_at >= self.settings.max_seconds:
                self.stop()

    def formatting(self):
        self.refresh_transcription("Formatting with Ollama…")
        self.capsule.display("Formatting…")

    def result(self, text):
        self.busy = False
        if text:
            self.transcript.text.setPlainText(text)
            if self.settings.output_mode == "type":
                self.busy = True
                self.delivering = True
                self.refresh_transcription("Waiting to type into the focused application…")
                QTimer.singleShot(300, lambda: self.deliver_text(text))
            else:
                self.refresh_transcription("Ready to listen")
                self.copy(text)
        else:
            self.refresh_transcription("No speech detected · ready to listen")
            self.flash("No speech detected")

    def deliver_text(self, text):
        if not self.delivering:
            return
        # A toggle stop happens on key-down; wait for release before sending input.
        if self.trigger.pressed or self.toggle_trigger.pressed:
            QTimer.singleShot(100, lambda: self.deliver_text(text))
            return
        try:
            if self.app.focusWindow() is not None:
                raise RuntimeError("Focus a text field in another application before transcription finishes. Open Last transcript from the tray to recover the text.")
            self.refresh_transcription("Typing into the focused application…")
            self.text_input.type_text(text)
        except Exception as exc:
            self.typing_failed(str(exc))

    def copy(self, text):
        if not text:
            return
        try:
            if os.environ.get("WAYLAND_DISPLAY"):
                if not shutil.which("wl-copy"):
                    raise RuntimeError("Install wl-clipboard to copy without taking focus from the current application.")
                subprocess.run(["wl-copy", "--type", "text/plain;charset=utf-8"], input=text.encode(), check=True, timeout=5)
            else:
                self.app.clipboard().setText(text)
            self.flash("Copied · ready to paste")
        except Exception as exc:
            self.notify(f"Text is available in the transcript window. Could not copy: {exc}")
            self.flash("Text ready · open the tray")

    def refresh_transcription(self, status):
        self.capsule.set_state(status, self.ready, self.recording, self.busy)
        self.transcript.set_state(status, self.ready, self.recording, self.busy)

    def update_menu(self):
        self.controls_action.setChecked(self.controls_pinned)
        self.record_action.setText("Stop recording" if self.recording else ("Processing…" if self.busy else "Start recording"))
        self.record_action.setEnabled(not self.preview and (self.recording or (self.ready and not self.busy)))
        self.hide_action.setEnabled(not self.recording and not self.busy and self.capsule.isVisible()
                                    and QSystemTrayIcon.isSystemTrayAvailable())

    def set_controls_pinned(self, enabled):
        self.controls_pinned = enabled
        self.hide_timer.stop()
        if enabled:
            self.show_transcription()
        elif not self.recording and not self.busy and QSystemTrayIcon.isSystemTrayAvailable():
            self.capsule.hide()

    def toggle_controls(self):
        # Active indicators stay visible; only their idle pin state changes.
        shown = self.controls_pinned if self.recording or self.busy else self.capsule.isVisible()
        self.set_controls_pinned(not shown)

    def show_transcription(self):
        self.controls_pinned = True
        self.hide_timer.stop()
        self.capsule.display("Listening" if self.recording else ("Processing…" if self.busy else ("Ready to listen" if self.ready else "Loading Whisper…")), self.recording)

    def show_last_transcript(self):
        self.transcript.showNormal()
        self.transcript.raise_()
        self.transcript.activateWindow()

    def typing_ready(self, text):
        self.notify(text + ". Focus the target text field and use the global shortcut.")

    def typing_completed(self):
        self.delivering = False
        self.busy = False
        self.refresh_transcription("Text inserted · ready to listen")
        self.flash("Text inserted")

    def typing_failed(self, text):
        if self.delivering:
            self.busy = False
            self.delivering = False
        self.refresh_transcription("Direct typing unavailable · open Last transcript")
        self.notify(text)
        self.flash("Direct typing unavailable", 5000)

    def show_preferences(self):
        if self.preferences is None or not self.preferences.isVisible():
            self.preferences = Preferences(self.saved_settings, self.save, self.show_shortcuts)
        self.preferences.showNormal()
        self.preferences.raise_()
        self.preferences.activateWindow()

    def save(self, settings):
        install_desktop(settings.autostart)
        settings.save()
        self.saved_settings = settings
        self.settings.tray_click_action = settings.tray_click_action
        self.settings.output_mode = settings.output_mode
        self.settings.ollama_enabled = settings.ollama_enabled
        self.settings.ollama_model = settings.ollama_model
        self.settings.ollama_prompt = settings.ollama_prompt
        if not self.preview:
            self.configure_text_input()
        self.notify("Preferences saved. Text delivery and tray click settings are active. Restart to apply recognition, recording, and startup view changes.")

    def tray_clicked(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            if self.settings.tray_click_action == "record":
                self.toggle()
            elif self.settings.tray_click_action == "transcription":
                self.toggle_controls()
            else:
                self.show_preferences()

    def quit(self):
        # Allow an explicit Quit even while the capsule rejects accidental closing.
        self.capsule.active = False
        self.app.quit()

    def close(self):
        self.delivering = False
        self.tick.stop()
        self.toggle_hold_timer.stop()
        self.hold_timer.stop()
        self.hide_timer.stop()
        if not self.preview:
            if self.recording:
                self.recorder.stop()
            if self.text_input:
                self.text_input.close()
            self.portal.close()
            self.engine.close()
        self.tray.hide()


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true", help="Preview the interface without recording audio or loading the model")
    parser.add_argument("--install-desktop", action="store_true", help="Install the application menu entry and autostart entry")
    args = parser.parse_args()
    if args.install_desktop:
        settings = Settings.load()
        install_desktop(settings.autostart)
        settings.save()
        return
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_ID)
    app.setDesktopFileName(APP_ID)
    app.setQuitOnLastWindowClosed(False)
    runtime = QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation)
    lock = QLockFile(str(Path(runtime) / (APP_ID + (".preview" if args.preview else "") + ".lock")))
    if not lock.tryLock(100):
        QMessageBox.information(None, "Whisper", "The application is already running. Use the tray icon.")
        return
    try:
        settings = Settings.load()
    except Exception as exc:
        QMessageBox.critical(None, "Invalid configuration", str(exc))
        return
    controller = Application(app, settings, args.preview)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
