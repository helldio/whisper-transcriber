# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Capsule overlay placement and failure behavior."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QMargins, QPoint
from PySide6.QtWidgets import QApplication
from whisper_transcriber.ui import Capsule


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = Capsule(lambda: None)
        self.overlay = self.window.overlay

    def tearDown(self):
        self.window.close()

    def test_missing_layer_shell_keeps_capsule_hidden_and_reports_once(self):
        self.overlay.required = True
        errors = []
        self.overlay.failed.connect(errors.append)
        with patch("whisper_transcriber.overlay._CONFIGURE_LAYER", b"import MissingModule\n"):
            with self.assertLogs(level="WARNING"):
                self.window.show()
            self.window.show()

        self.assertFalse(self.window.isVisible())
        self.assertEqual(len(errors), 1)

    def test_drag_clamps_margins_to_available_screen(self):
        class Layer:
            def setProperty(self, name, value):
                self.name, self.value = name, value

        self.overlay.layer = layer = Layer()
        self.overlay.offset = QPoint(100, 36)
        self.overlay.move_by(QPoint(-1000, 1000))
        self.assertEqual(layer.name, "offset")
        self.assertEqual(layer.value, QMargins(0, 0, 0, 0))

        area = self.window.screen().availableGeometry()
        self.overlay.move_by(QPoint(10000, -10000))
        self.assertEqual(layer.value, QMargins(area.width() - self.window.width(), 0, 0,
                                              area.height() - self.window.height()))
