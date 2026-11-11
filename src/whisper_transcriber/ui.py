import math
from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QLinearGradient
from PySide6.QtWidgets import (QWidget, QDialog, QVBoxLayout, QLabel, QFormLayout, QComboBox,
    QSpinBox, QLineEdit, QCheckBox, QDialogButtonBox, QTextEdit, QPushButton, QMessageBox)
from .core import Settings

STYLE = '''
QWidget { color: #e8edf7; font-size: 14px; }
QDialog { background: #11151e; }
QLabel#title { font-size: 26px; font-weight: 700; }
QLabel#sub { color: #9aa8bd; }
QLineEdit, QComboBox, QSpinBox, QTextEdit { background: #1c2331; border: 1px solid #303b4f;
 border-radius: 8px; padding: 8px; selection-background-color: #366e79; }
QPushButton { background: #253a44; border: 1px solid #405965; border-radius: 8px; padding: 9px 16px; }
QPushButton:hover { background: #34515d; }
'''


class Capsule(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(328, 88)
        self.label = "Preparando…"
        self.levels = [0.0] * 36
        self.recording = False
        self.seconds = 0
        self.phase = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(33)

    def animate(self):
        if self.isVisible():
            self.phase += 0.12
            self.update()

    def display(self, label, recording=False):
        self.label = label
        self.recording = recording
        if not self.isVisible():
            area = self.screen().availableGeometry()
            self.move(area.center().x() - self.width() // 2, area.bottom() - self.height() - 36)
        self.show()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(8, 8, self.width() - 16, self.height() - 16)
        for i in range(6, 0, -1):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 5))
            p.drawRoundedRect(rect.adjusted(-i, -i / 2, i, i), 25, 25)
        gradient = QLinearGradient(0, 8, 0, 80)
        gradient.setColorAt(0, QColor(35, 45, 61, 218))
        gradient.setColorAt(1, QColor(15, 21, 33, 205))
        p.setBrush(gradient)
        p.setPen(QPen(QColor(214, 237, 255, 55), 1))
        p.drawRoundedRect(rect, 23, 23)
        accent = QColor("#79e2cf") if self.recording else QColor("#aabaf5")
        p.setBrush(accent)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(25, 25, 6, 6))
        p.setFont(QFont("Sans Serif", 10, QFont.Medium))
        p.setPen(QColor("#e5edf7"))
        p.drawText(QRectF(40, 19, 245, 20), Qt.AlignLeft, self.label)
        if self.recording:
            p.setPen(QColor("#9eafc2"))
            p.drawText(QRectF(252, 19, 50, 20), Qt.AlignRight, f"{int(self.seconds)//60}:{int(self.seconds)%60:02}")
        p.setPen(Qt.NoPen)
        for i, level in enumerate(self.levels):
            height = 3 + level * 23 if self.recording else 3 + 4 * (0.5 + 0.5 * math.sin(self.phase + i * 0.32))
            p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 100 + int(130 * min(1, level + 0.15))))
            p.drawRoundedRect(QRectF(25 + i * 7.7, 58 - height / 2, 3.6, height), 1.8, 1.8)


class Preferences(QDialog):
    def __init__(self, settings, save, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Whisper · Preferências")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        title = QLabel("Sua voz, em texto.")
        title.setObjectName("title")
        layout.addWidget(title)
        sub = QLabel("Processamento local · Whisper · Wayland")
        sub.setObjectName("sub")
        layout.addWidget(sub)
        form = QFormLayout()
        form.setVerticalSpacing(14)
        layout.addLayout(form)
        self.model = QComboBox()
        for label, value in [("Large v3 — qualidade", "large-v3"), ("Large v3 Turbo — velocidade", "large-v3-turbo"), ("Medium — menos memória", "medium")]:
            self.model.addItem(label, value)
        self.model.setCurrentIndex(self.model.findData(settings.model))
        form.addRow("Modelo", self.model)
        self.device = QComboBox()
        self.device.addItem("NVIDIA · CUDA", "cuda")
        self.device.addItem("CPU", "cpu")
        self.device.setCurrentIndex(self.device.findData(settings.device))
        form.addRow("Processamento", self.device)
        self.language = QComboBox()
        for label, value in [("Português", "pt"), ("Detectar idioma", "auto"), ("English", "en"), ("Español", "es")]:
            self.language.addItem(label, value)
        self.language.setCurrentIndex(self.language.findData(settings.language))
        form.addRow("Idioma", self.language)
        self.shortcut = QLineEdit(settings.shortcut)
        self.shortcut.setPlaceholderText("CTRL+ALT+space")
        form.addRow("Atalho preferido", self.shortcut)
        self.mode = QComboBox()
        self.mode.addItem("Segurar para falar", "hold")
        self.mode.addItem("Pressionar para iniciar / parar", "toggle")
        self.mode.setCurrentIndex(self.mode.findData(settings.mode))
        form.addRow("Comportamento", self.mode)
        self.hold = QSpinBox()
        self.hold.setRange(0, 3000)
        self.hold.setSuffix(" ms")
        self.hold.setValue(settings.hold_ms)
        form.addRow("Pressão mínima", self.hold)
        self.maximum = QSpinBox()
        self.maximum.setRange(5, 1800)
        self.maximum.setSuffix(" s")
        self.maximum.setValue(settings.max_seconds)
        form.addRow("Limite por gravação", self.maximum)
        self.microphone = QComboBox()
        self.microphone.addItem("Padrão do sistema", "")
        try:
            import sounddevice as sd
            seen = set()
            for device in sd.query_devices():
                if device["max_input_channels"] and device["name"] not in seen:
                    seen.add(device["name"])
                    self.microphone.addItem(device["name"], device["name"])
        except Exception:
            pass
        if self.microphone.findData(settings.microphone) < 0:
            self.microphone.addItem(settings.microphone, settings.microphone)
        self.microphone.setCurrentIndex(self.microphone.findData(settings.microphone))
        form.addRow("Microfone", self.microphone)
        self.prompt = QLineEdit(settings.prompt)
        self.prompt.setPlaceholderText("Nomes próprios, termos técnicos…")
        form.addRow("Vocabulário de contexto", self.prompt)
        self.autostart = QCheckBox("Iniciar automaticamente ao entrar na sessão")
        self.autostart.setChecked(settings.autostart)
        layout.addWidget(self.autostart)
        note = QLabel("O sistema confirma o atalho. Super sozinha pode ser reservada pelo KDE.\nAlterações entram em vigor ao reiniciar o aplicativo.")
        note.setObjectName("sub")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Salvar")
        buttons.button(QDialogButtonBox.Cancel).setText("Cancelar")
        buttons.accepted.connect(lambda: self.persist(save))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def persist(self, save):
        try:
            settings = Settings(model=self.model.currentData(), device=self.device.currentData(),
                language=self.language.currentData(), shortcut=self.shortcut.text().strip(),
                mode=self.mode.currentData(), hold_ms=self.hold.value(), max_seconds=self.maximum.value(),
                microphone=self.microphone.currentData(), prompt=self.prompt.text(), autostart=self.autostart.isChecked())
            save(settings.validate())
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, "Não foi possível salvar", str(exc))


class Transcript(QDialog):
    def __init__(self, copy):
        super().__init__()
        self.setWindowTitle("Whisper · Última transcrição")
        self.setStyleSheet(STYLE)
        self.resize(600, 350)
        layout = QVBoxLayout(self)
        self.text = QTextEdit()
        self.text.setPlaceholderText("Sua próxima transcrição aparecerá aqui. Nada é salvo em disco.")
        layout.addWidget(self.text)
        button = QPushButton("Copiar texto")
        button.clicked.connect(lambda: copy(self.text.toPlainText()))
        layout.addWidget(button)
