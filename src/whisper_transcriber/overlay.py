# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Configure the capsule's Wayland role before its first map."""
import logging
import os

from PySide6.QtCore import QMargins, QObject, QPoint, QUrl, Signal
from PySide6.QtWidgets import QApplication

_CONFIGURE_LAYER = b"""
import QtQml
import org.kde.layershell as LayerShell

QtObject {
    required property QtObject capsule
    required property var offset
    property bool configured: false

    onOffsetChanged: {
        if (configured)
            capsule.LayerShell.Window.margins = offset
    }

    Component.onCompleted: {
        let layer = capsule.LayerShell.Window
        layer.scope = "whisper-transcriber-capsule"
        layer.layer = LayerShell.Window.LayerOverlay
        layer.keyboardInteractivity = LayerShell.Window.KeyboardInteractivityNone
        layer.activateOnShow = false
        layer.anchors = LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorBottom
        layer.exclusionZone = 0
        layer.margins = offset
        configured = true
    }
}
"""


class CapsuleOverlay(QObject):
    failed = Signal(str)

    def __init__(self, capsule):
        super().__init__(capsule)
        self.required = (QApplication.instance().platformName().startswith("wayland")
                         and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":"))
        self.engine = None
        self.layer = None
        self.unavailable = False
        self.offset = QPoint()

    def prepare(self):
        if not self.required or self.layer is not None:
            return True
        if self.unavailable:
            return False

        from PySide6.QtQml import QQmlComponent, QQmlEngine

        capsule = self.parent()
        capsule.winId()
        engine = QQmlEngine(self)
        # PySide's bundled Qt searches its own QML directory by default.
        engine.addImportPath("/usr/lib/qt6/qml")
        component = QQmlComponent(engine)
        component.setData(_CONFIGURE_LAYER, QUrl())
        area = capsule.screen().availableGeometry()
        self.offset = QPoint(max(0, (area.width() - capsule.width()) // 2),
                             min(36, max(0, area.height() - capsule.height())))
        layer = (component.createWithInitialProperties({
            "capsule": capsule.windowHandle(),
            "offset": self.margins(),
        }) if component.isReady() else None)
        if layer is None or not layer.property("configured"):
            self.unavailable = True
            logging.warning("Could not configure the Wayland overlay: %s", component.errorString().strip())
            if layer is not None:
                layer.deleteLater()
            engine.deleteLater()
            self.failed.emit("The KDE overlay is unavailable. Install layer-shell-qt and restart. Use the global shortcut or tray to dictate.")
            return False

        layer.setParent(engine)
        self.engine = engine
        self.layer = layer
        return True

    def margins(self):
        return QMargins(self.offset.x(), 0, 0, self.offset.y())

    def move_by(self, delta):
        capsule = self.parent()
        area = capsule.screen().availableGeometry()
        self.offset = QPoint(
            max(0, min(self.offset.x() + delta.x(), area.width() - capsule.width())),
            max(0, min(self.offset.y() - delta.y(), area.height() - capsule.height())),
        )
        self.layer.setProperty("offset", self.margins())
