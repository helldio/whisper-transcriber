# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

import math
from PySide6.QtCore import Qt, QRectF, QTimer, QEvent, QThreadPool, Signal, Slot
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QLinearGradient
from PySide6.QtWidgets import (QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFormLayout, QComboBox,
    QSpinBox, QLineEdit, QCheckBox, QDialogButtonBox, QTextEdit, QPlainTextEdit, QPushButton, QMessageBox, QScrollArea, QGroupBox)
from .core import Settings
from .formatter import DEFAULT_PROMPT, FormattingError, list_local_models
from .overlay import CapsuleOverlay

STYLE = '''
QWidget { color: #e8edf7; font-size: 14px; }
QDialog, QScrollArea, QWidget#preferenceFields { background: #11151e; }
QScrollBar:vertical { background: #1c2331; width: 10px; }
QScrollBar::handle:vertical { background: #405965; min-height: 24px; border-radius: 4px; }
QLabel#title { font-size: 26px; font-weight: 700; }
QLabel#sub { color: #9aa8bd; }
QLineEdit, QComboBox, QSpinBox, QTextEdit, QPlainTextEdit { background: #1c2331; border: 1px solid #303b4f;
 border-radius: 8px; padding: 8px; selection-background-color: #366e79; }
QComboBox, QSpinBox { min-height: 22px; }
QPushButton { background: #253a44; border: 1px solid #405965; border-radius: 8px; padding: 9px 16px; }
QGroupBox { border: 1px solid #303b4f; border-radius: 10px; margin-top: 12px; padding: 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; }
QPushButton:focus, QComboBox:focus, QSpinBox:focus, QLineEdit:focus { border: 1px solid #79e2cf; }
QPushButton:hover { background: #34515d; }
QPushButton:disabled { color: #788598; background: #1c2331; border-color: #303b4f; }
'''


class Capsule(QWidget):
    menu_requested = Signal(object)

    def contextMenuEvent(self, event):
        self.menu_requested.emit(event.globalPos())
        event.accept()

    def __init__(self, toggle):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setWindowTitle("Whisper · Recording indicator")
        self.overlay = CapsuleOverlay(self)
        self.drag_origin = None
        self.position_initialized = False
        self.setCursor(Qt.OpenHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(328, 88)
        self.active = False
        self.record = QPushButton("Start", self)
        self.record.setGeometry(244, 24, 66, 40)
        self.record.setFocusPolicy(Qt.NoFocus)
        self.record.setCursor(Qt.PointingHandCursor)
        self.record.setStyleSheet(STYLE)
        self.record.setEnabled(False)
        self.record.clicked.connect(toggle)
        self.label = "Preparing…"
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
        if not self.overlay.required and not self.position_initialized:
            area = self.screen().availableGeometry()
            self.move(area.center().x() - self.width() // 2, area.bottom() - self.height() - 36)
            self.position_initialized = True
        if not self.isVisible():
            self.show()
        self.update()

    def setVisible(self, visible):
        if not visible:
            self.drag_origin = None
        if not visible or self.overlay.prepare():
            super().setVisible(visible)

    def set_state(self, status, ready=False, recording=False, busy=False):
        self.active = recording or busy
        self.record.setText("Stop" if recording else ("Wait…" if busy else "Start"))
        self.record.setEnabled(recording or (ready and not busy))
        self.setToolTip(status)
        self.label = status
        self.recording = recording
        self.update()
        if self.active:
            self.display("Listening" if recording else "Processing…", recording)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.record.geometry().contains(event.position().toPoint()):
            if self.overlay.layer is not None:
                self.drag_origin = event.position().toPoint()
                event.accept()
                return
            handle = self.windowHandle()
            # Wayland requires the compositor to move the window using this pointer press.
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self.drag_origin is not None and event.button() == Qt.LeftButton:
            # Keep the surface stationary during the implicit Wayland pointer grab.
            self.overlay.move_by(event.position().toPoint() - self.drag_origin)
            self.drag_origin = None
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def closeEvent(self, event):
        if self.active:
            event.ignore()
        else:
            super().closeEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and self.active and self.isMinimized():
            QTimer.singleShot(0, self.showNormal)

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
        p.drawText(QRectF(40, 19, 190, 20), Qt.AlignLeft, self.fontMetrics().elidedText(self.label, Qt.ElideRight, 190))
        if self.recording:
            p.setPen(QColor("#9eafc2"))
            p.drawText(QRectF(185, 45, 42, 20), Qt.AlignRight, f"{int(self.seconds)//60}:{int(self.seconds)%60:02}")
        p.setPen(Qt.NoPen)
        for i, level in enumerate(self.levels):
            height = 3 + level * 23 if self.recording else 3 + 4 * (0.5 + 0.5 * math.sin(self.phase + i * 0.32))
            p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 100 + int(130 * min(1, level + 0.15))))
            p.drawRoundedRect(QRectF(25 + i * 4.2, 58 - height / 2, 3.6, height), 1.8, 1.8)


class Preferences(QDialog):
    ollama_models_loaded = Signal(list, str)

    def __init__(self, settings, save, shortcuts, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("Whisper · Preferences")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(680)
        self.resize(960, 730)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        title = QLabel("Preferences")
        title.setObjectName("title")
        layout.addWidget(title)
        sub = QLabel("Local processing · Whisper · Wayland")
        sub.setObjectName("sub")
        layout.addWidget(sub)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        fields = QWidget()
        fields.setObjectName("preferenceFields")
        columns = QHBoxLayout(fields)
        columns.setContentsMargins(0, 0, 12, 0)
        columns.setSpacing(20)
        left, right = QVBoxLayout(), QVBoxLayout()
        columns.addLayout(left, 1)
        columns.addLayout(right, 1)

        def section(title, column):
            group = QGroupBox(title)
            form = QFormLayout(group)
            form.setRowWrapPolicy(QFormLayout.WrapLongRows)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            form.setVerticalSpacing(8)
            column.addWidget(group)
            return form

        form = section("Recognition", left)
        scroll.setWidget(fields)
        layout.addWidget(scroll)
        self.model = QComboBox()
        for label, value in [("Large v3 — quality", "large-v3"), ("Large v3 Turbo — speed", "large-v3-turbo"), ("Medium — less memory", "medium")]:
            self.model.addItem(label, value)
        self.model.setCurrentIndex(self.model.findData(settings.model))
        form.addRow("Model", self.model)
        self.device = QComboBox()
        self.device.addItem("NVIDIA · CUDA", "cuda")
        self.device.addItem("CPU", "cpu")
        self.device.setCurrentIndex(self.device.findData(settings.device))
        form.addRow("Processing", self.device)
        self.language = QComboBox()
        for label, value in [("English", "en"), ("Detect language", "auto"), ("Portuguese", "pt"), ("Spanish", "es")]:
            self.language.addItem(label, value)
        self.language.setCurrentIndex(self.language.findData(settings.language))
        form.addRow("Language", self.language)
        form.addRow("Vocabulary context", self.make_prompt(settings))
        form = section("Recording", left)
        shortcut_button = QPushButton("Manage shortcuts…")
        shortcut_button.clicked.connect(shortcuts)
        form.addRow("Keyboard shortcuts", shortcut_button)
        self.maximum = QSpinBox()
        self.maximum.setRange(5, 1800)
        self.maximum.setSuffix(" s")
        self.maximum.setValue(settings.max_seconds)
        form.addRow("Recording limit", self.maximum)
        self.microphone = QComboBox()
        self.microphone.addItem("System default", "")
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
        form.addRow("Microphone", self.microphone)
        form = section("Text delivery", right)
        self.output_mode = QComboBox()
        self.output_mode.addItem("Copy to clipboard", "clipboard")
        self.output_mode.addItem("Type into focused app", "type")
        self.output_mode.setCurrentIndex(self.output_mode.findData(settings.output_mode))
        form.addRow("Text output", self.output_mode)
        self.output_hint = QLabel()
        self.output_hint.setWordWrap(True)
        self.output_hint.setObjectName("sub")
        def update_output_hint():
            self.output_hint.setText("Requires system keyboard permission. Focus your destination before dictating."
                if self.output_mode.currentData() == "type" else
                "Copies each result to the clipboard. Paste it where you need it.")
        self.output_mode.currentIndexChanged.connect(update_output_hint)
        update_output_hint()
        form.addRow(self.output_hint)
        self.ollama_enabled = QCheckBox("Format transcript with Ollama")
        self.ollama_enabled.setChecked(settings.ollama_enabled)
        form.addRow(self.ollama_enabled)
        self.ollama_model = QComboBox()
        self.ollama_model.setEditable(True)
        self.ollama_model.setInsertPolicy(QComboBox.NoInsert)
        self.ollama_model.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.ollama_model.lineEdit().setPlaceholderText("Select or enter a model")
        self.ollama_model.setEditText(settings.ollama_model)
        self.ollama_model.lineEdit().setCursorPosition(0)
        self.ollama_model.editTextChanged.connect(self.ollama_model.setToolTip)
        self.ollama_model.setToolTip(settings.ollama_model)
        self.ollama_refresh = QPushButton("Refresh")
        self.ollama_refresh.clicked.connect(self.refresh_ollama_models)
        model_row = QHBoxLayout()
        model_row.addWidget(self.ollama_model, 1)
        model_row.addWidget(self.ollama_refresh)
        form.addRow("Ollama model", model_row)
        self.ollama_status = QLabel()
        self.ollama_status.setObjectName("sub")
        self.ollama_status.setWordWrap(True)
        form.addRow(self.ollama_status)
        self.ollama_prompt = settings.ollama_prompt.strip() or DEFAULT_PROMPT
        prompt_button = QPushButton("Edit formatting prompt…")
        prompt_button.clicked.connect(self.edit_ollama_prompt)
        form.addRow(prompt_button)
        for widget in (self.ollama_model, prompt_button):
            widget.setEnabled(settings.ollama_enabled)
            self.ollama_enabled.toggled.connect(widget.setEnabled)
        self.ollama_models_loaded.connect(self.update_ollama_models, Qt.QueuedConnection)
        self.refresh_ollama_models()
        form = section("Startup and tray", right)
        self.tray_click_action = QComboBox()
        self.tray_click_action.addItem("Open preferences", "preferences")
        self.tray_click_action.addItem("Toggle dictation controls", "transcription")
        self.tray_click_action.addItem("Start / stop recording", "record")
        self.tray_click_action.setCurrentIndex(self.tray_click_action.findData(settings.tray_click_action))
        form.addRow("Tray icon click", self.tray_click_action)
        self.startup_mode = QComboBox()
        self.startup_mode.addItem("Minimized to tray", "minimized")
        self.startup_mode.addItem("Show controls (idle)", "transcription")
        self.startup_mode.addItem("Open preferences", "foreground")
        self.startup_mode.setCurrentIndex(self.startup_mode.findData(settings.startup_mode))
        form.addRow("On startup", self.startup_mode)
        self.autostart = QCheckBox("Start automatically at login")
        self.autostart.setChecked(settings.autostart)
        form.addRow(self.autostart)
        left.addStretch()
        right.addStretch()
        note = QLabel("Save applies text delivery, tray click and login startup. Restart the app to apply recognition and recording changes. Startup view applies on the next launch.")
        note.setObjectName("sub")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Save")
        buttons.button(QDialogButtonBox.Cancel).setText("Cancel")
        buttons.accepted.connect(lambda: self.persist(save))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def make_prompt(self, settings):
        self.prompt = QLineEdit(settings.prompt)
        self.prompt.setPlaceholderText("Proper names, technical terms…")
        self.prompt.setClearButtonEnabled(True)
        return self.prompt

    def refresh_ollama_models(self):
        self.ollama_refresh.setEnabled(False)
        self.ollama_status.setText("Looking for installed Ollama models…")
        models_loaded = self.ollama_models_loaded

        def discover():
            try:
                models = list_local_models()
            except FormattingError as exc:
                models_loaded.emit([], str(exc))
            else:
                models_loaded.emit(models, "")

        QThreadPool.globalInstance().start(discover)

    @Slot(list, str)
    def update_ollama_models(self, models, error):
        current = self.ollama_model.currentText()
        editor = self.ollama_model.lineEdit()
        cursor = editor.cursorPosition()
        self.ollama_model.clear()
        self.ollama_model.addItems(models)
        self.ollama_model.setCurrentIndex(self.ollama_model.findText(current))
        self.ollama_model.setEditText(current)
        editor.setCursorPosition(cursor)
        status = error or ("Local Ollama models are available." if models else "No local Ollama models found.")
        self.ollama_status.setText(status)
        self.ollama_refresh.setEnabled(True)

    def edit_ollama_prompt(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Whisper · Formatting prompt")
        dialog.resize(640, 440)
        layout = QVBoxLayout(dialog)
        hint = QLabel("These instructions are sent to Ollama with each transcript.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        editor = QPlainTextEdit(self.ollama_prompt)
        editor.setAccessibleName("Formatting prompt")
        layout.addWidget(editor, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        reset = buttons.addButton("Restore default", QDialogButtonBox.ResetRole)
        reset.clicked.connect(lambda: editor.setPlainText(DEFAULT_PROMPT))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.Accepted:
            self.ollama_prompt = editor.toPlainText().strip() or DEFAULT_PROMPT
        dialog.deleteLater()

    def persist(self, save):
        try:
            settings = Settings(model=self.model.currentData(), device=self.device.currentData(),
                language=self.language.currentData(), shortcut=self.settings.shortcut,
                toggle_shortcut=self.settings.toggle_shortcut, controls_shortcut=self.settings.controls_shortcut,
                mode=self.settings.mode, hold_ms=self.settings.hold_ms, max_seconds=self.maximum.value(),
                microphone=self.microphone.currentData(), prompt=self.prompt.text(), autostart=self.autostart.isChecked(),
                tray_click_action=self.tray_click_action.currentData(), startup_mode=self.startup_mode.currentData(),
                output_mode=self.output_mode.currentData(), ollama_enabled=self.ollama_enabled.isChecked(),
                ollama_model=self.ollama_model.currentText().strip(), ollama_prompt=self.ollama_prompt)
            save(settings.validate())
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, "Could not save", str(exc))


class Transcript(QDialog):
    def __init__(self, copy, preferences):
        super().__init__()
        self.setWindowTitle("Whisper · Last transcript")
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet(STYLE)
        self.resize(600, 420)
        layout = QVBoxLayout(self)
        title = QLabel("Last transcript")
        title.setObjectName("title")
        layout.addWidget(title)
        self.status = QLabel("Preparing model…")
        layout.addWidget(self.status)
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.setPlaceholderText("Your next transcript will appear here. Nothing is saved to disk.")
        layout.addWidget(self.text)
        actions = QHBoxLayout()
        self.copy_button = QPushButton("Copy text")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(lambda: copy(self.text.toPlainText()))
        self.text.textChanged.connect(lambda: self.copy_button.setEnabled(bool(self.text.toPlainText().strip())))
        actions.addWidget(self.copy_button)
        actions.addStretch()
        button = QPushButton("Preferences…")
        button.clicked.connect(preferences)
        actions.addWidget(button)
        button = QPushButton("Close")
        button.clicked.connect(self.close)
        actions.addWidget(button)
        layout.addLayout(actions)

    def set_state(self, status, ready=False, recording=False, busy=False):
        self.status.setText(status)


class ShortcutSettings(QDialog):
    """Show compositor assignments; the portal owns editing the actual bindings."""
    def __init__(self, settings, configure, reconnect, save_behavior, refresh):
        super().__init__()
        self.setWindowTitle("Whisper · Shortcuts")
        self.setStyleSheet(STYLE)
        self.resize(650, 640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        title = QLabel("Keyboard shortcuts")
        title.setObjectName("title")
        layout.addWidget(title)
        note = QLabel("These are the shortcuts assigned by your desktop. Configure them in the system editor; suggestions alone do not activate a shortcut.")
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.assignments = {}
        for ident, label in [("controls", "Show Dictation Controls"),
                             ("toggle", "Start / stop dictation"),
                             ("dictate", "Dictation (hold or toggle)")]:
            value = QLabel("Not assigned")
            value.setWordWrap(True)
            self.assignments[ident] = value
            form.addRow(label, value)
        layout.addLayout(form)
        self.connection = QLabel("Connecting to system shortcuts…")
        self.connection.setWordWrap(True)
        layout.addWidget(self.connection)
        button = QPushButton("Configure system shortcuts…")
        button.clicked.connect(configure)
        layout.addWidget(button)
        actions = QHBoxLayout()
        button = QPushButton("Refresh assignments")
        button.clicked.connect(refresh)
        actions.addWidget(button)
        button = QPushButton("Reconnect shortcuts")
        button.clicked.connect(reconnect)
        actions.addWidget(button)
        layout.addLayout(actions)
        behavior_fields = QWidget()
        behavior_fields.setMinimumHeight(112)
        behavior = QFormLayout(behavior_fields)
        behavior.setContentsMargins(0, 0, 0, 0)
        behavior.setVerticalSpacing(12)
        self.mode = QComboBox()
        self.mode.setMinimumHeight(44)
        self.mode.addItem("Hold to talk", "hold")
        self.mode.addItem("Press to start / stop", "toggle")
        self.mode.setCurrentIndex(self.mode.findData(settings.mode))
        behavior.addRow("Dictation shortcut behavior", self.mode)
        self.hold = QSpinBox()
        self.hold.setMinimumHeight(44)
        self.hold.setRange(0, 3000)
        self.hold.setSuffix(" ms")
        self.hold.setValue(settings.hold_ms)
        behavior.addRow("Minimum press duration", self.hold)
        layout.addWidget(behavior_fields)
        note = QLabel("Start / stop dictation always toggles. The minimum press duration applies when starting from either recording shortcut. Showing the controls never records or requests keyboard focus.")
        note.setWordWrap(True)
        layout.addWidget(note)
        button = QPushButton("Apply recording behavior")
        def apply():
            try:
                save_behavior(self.mode.currentData(), self.hold.value())
                self.connection.setText("Recording behavior applied.")
            except Exception as exc:
                self.set_error(str(exc))
        button.clicked.connect(apply)
        layout.addWidget(button)
        button = QPushButton("Close")
        button.clicked.connect(self.close)
        layout.addWidget(button)

    def set_bindings(self, bindings):
        for ident, label in self.assignments.items():
            label.setText(bindings.get(ident, "Not assigned"))
        if not bindings:
            self.connection.setText("Waiting for system assignments. Reconnect if the service is unavailable.")
        elif any(value == "Not assigned" for value in (label.text() for label in self.assignments.values())):
            self.connection.setText("Some actions have no shortcut. Use Configure system shortcuts to assign them.")
        else:
            self.connection.setText("System shortcuts connected. Changes in the system editor apply immediately.")

    def set_error(self, message):
        self.connection.setText(message)
