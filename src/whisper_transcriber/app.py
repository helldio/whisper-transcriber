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
from .ui import Capsule, Preferences, Transcript


class Application:
    def __init__(self, app, settings, preview=False):
        self.app, self.settings = app, settings
        self.preview = preview
        self.ready = False
        self.busy = False
        self.recording = False
        self.trigger = Trigger(settings.mode)
        self.capsule = Capsule()
        self.transcript = Transcript(self.copy)
        self.preferences = None
        self.hide_timer = QTimer()
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.capsule.hide)
        self.hold_timer = QTimer()
        self.hold_timer.setSingleShot(True)
        self.hold_timer.timeout.connect(self.activate_after_delay)
        self.tick = QTimer()
        self.tick.timeout.connect(self.update_audio)
        self.tick.start(33)
        self.tray = QSystemTrayIcon(self.icon(), app)
        menu = QMenu()
        self.status = menu.addAction("Preparando modelo…")
        self.status.setEnabled(False)
        self.shortcut_status = menu.addAction("Aguardando atalho…")
        self.shortcut_status.setEnabled(False)
        menu.addSeparator()
        menu.addAction("Iniciar / finalizar gravação", self.toggle)
        menu.addAction("Última transcrição", self.transcript.show)
        menu.addAction("Preferências", self.show_preferences)
        menu.addSeparator()
        menu.addAction("Sair", app.quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("Whisper Transcriber")
        self.tray.activated.connect(self.tray_clicked)
        self.tray.show()
        app.aboutToQuit.connect(self.close)
        if preview:
            self.capsule.display("Ouvindo você", True)
            self.status.setText("Prévia visual — sem microfone")
            self.show_preferences()
            return
        from .audio import Recorder
        from .engine import Engine
        from .portal import Shortcuts
        self.recorder = Recorder(settings.max_seconds, settings.microphone)
        self.engine = Engine(settings)
        self.engine.loaded.connect(self.loaded)
        self.engine.result.connect(self.result)
        self.engine.failed.connect(self.error)
        self.portal = Shortcuts(settings.shortcut)
        self.portal.activated.connect(self.press)
        self.portal.deactivated.connect(self.release)
        self.portal.ready.connect(self.shortcut_ready)
        self.portal.failed.connect(self.shortcut_error)
        self.portal.start()
        self.capsule.display("Carregando Whisper…")
        self.engine.load()
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.show_preferences()
            self.transcript.show()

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
        self.hide_timer.stop()
        self.capsule.display(text)
        self.hide_timer.start(ms)

    def loaded(self, text):
        logging.info("Modelo pronto: %s", text)
        self.ready = True
        self.status.setText(text)
        self.flash("Pronto para ouvir")

    def shortcut_ready(self, text):
        logging.info("Atalho registrado: %s", text)
        self.shortcut_status.setText(f"Atalho: {text}")

    def shortcut_error(self, text):
        logging.warning("%s", text)
        self.shortcut_status.setText("Atalho indisponível")
        self.notify(text + ". Você pode gravar pelo menu da bandeja.")

    def error(self, text):
        logging.error("%s", text)
        self.busy = False
        self.trigger.reset()
        self.status.setText("Erro — veja a notificação")
        self.flash("Algo deu errado", 5000)
        self.notify(text)
        # Persistent, inspectable error even when desktop notifications are suppressed.
        self.transcript.text.setPlainText(text)
        self.transcript.show()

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
            self.capsule.display("Ouvindo você", True)
        except Exception as exc:
            self.error(f"Não foi possível abrir o microfone: {exc}")

    def stop(self):
        self.trigger.reset()
        self.hold_timer.stop()
        if not self.recording:
            return
        self.recording = False
        try:
            audio, rate = self.recorder.stop()
            if self.recorder.overflow:
                self.notify("Houve perda de áudio na captura; a transcrição pode conter lacunas.")
            self.busy = True
            self.capsule.display("Transcrevendo…")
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
                self.notify("O microfone foi desconectado. O áudio capturado será transcrito.")
            elif time.monotonic() - self.started_at >= self.settings.max_seconds:
                self.stop()

    def result(self, text):
        self.busy = False
        if text:
            self.transcript.text.setPlainText(text)
            self.copy(text)
        else:
            self.flash("Nenhuma fala detectada")

    def copy(self, text):
        if not text:
            return
        try:
            if os.environ.get("WAYLAND_DISPLAY"):
                if not shutil.which("wl-copy"):
                    raise RuntimeError("Instale wl-clipboard para copiar sem tirar o foco do aplicativo atual.")
                subprocess.run(["wl-copy", "--type", "text/plain;charset=utf-8"], input=text.encode(), check=True, timeout=5)
            else:
                self.app.clipboard().setText(text)
            self.flash("Copiado · pronto para colar")
        except Exception as exc:
            self.notify(f"Texto disponível na janela de transcrição. Não foi possível copiar: {exc}")
            self.transcript.show()
            self.flash("Texto pronto · abra a bandeja")

    def show_preferences(self):
        self.preferences = Preferences(self.settings, self.save)
        self.preferences.show()

    def save(self, settings):
        install_desktop(settings.autostart)
        settings.save()
        self.notify("Preferências salvas. Reinicie o aplicativo para aplicá-las.")

    def tray_clicked(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.show_preferences()

    def close(self):
        if not self.preview:
            if self.recording:
                self.recorder.stop()
            self.portal.close()
            self.engine.close()
        self.tray.hide()


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true", help="Prévia da interface, sem áudio ou modelo")
    parser.add_argument("--install-desktop", action="store_true", help="Instalar entrada de menu e inicialização automática")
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
        QMessageBox.information(None, "Whisper", "O aplicativo já está aberto. Use o ícone na bandeja.")
        return
    try:
        settings = Settings.load()
    except Exception as exc:
        QMessageBox.critical(None, "Configuração inválida", str(exc))
        return
    controller = Application(app, settings, args.preview)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
