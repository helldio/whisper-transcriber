# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Window lifecycle checks without a microphone or compositor."""
import os
import sys
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt, QPoint, QThreadPool, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QPlainTextEdit
from PySide6.QtTest import QTest
from whisper_transcriber.ui import Capsule, Transcript


class TranscriptionWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.toggle = Mock()
        self.window = Capsule(self.toggle)

    def tearDown(self):
        self.window.set_state("Idle", ready=True)
        self.window.close()

    def test_idle_open_does_not_start_and_button_is_guarded(self):
        self.window.show()
        self.toggle.assert_not_called()
        self.assertFalse(self.window.record.isEnabled())
        self.window.set_state("Ready", ready=True)
        self.window.record.click()
        self.toggle.assert_called_once_with()

    def test_recording_button_stops_and_window_remains_visible(self):
        self.window.set_state("Listening", ready=True, recording=True)
        self.assertEqual(self.window.record.text(), "Stop")
        self.window.record.click()
        self.toggle.assert_called_once_with()
        self.window.close()
        self.assertTrue(self.window.isVisible())

    def test_processing_cannot_be_closed_or_minimized(self):
        self.window.set_state("Transcribing", ready=True, busy=True)
        self.assertFalse(self.window.record.isEnabled())
        self.assertTrue(self.window.windowFlags() & Qt.WindowStaysOnTopHint)
        self.window.close()
        self.assertTrue(self.window.isVisible())
        self.window.showMinimized()
        self.app.processEvents()
        self.assertFalse(self.window.isMinimized())
        self.window.set_state("Ready", ready=True)
        self.assertTrue(self.window.isVisible())
        self.window.close()
        self.assertFalse(self.window.isVisible())

    def test_capsule_button_never_accepts_keyboard_focus(self):
        self.assertEqual(self.window.record.focusPolicy(), Qt.NoFocus)
        self.assertTrue(self.window.windowFlags() & Qt.WindowDoesNotAcceptFocus)
        self.assertTrue(self.window.testAttribute(Qt.WA_ShowWithoutActivating))

    def test_last_transcript_stays_hidden_and_can_close_while_busy(self):
        window = Transcript(Mock(), Mock())
        window.set_state("Transcribing", busy=True)
        self.assertFalse(window.isVisible())
        self.assertTrue(window.text.isReadOnly())
        window.show()
        window.close()
        self.assertFalse(window.isVisible())

    def test_capsule_configures_overlay_before_mapping(self):
        def prepare():
            self.assertFalse(self.window.isVisible())
            return True

        with patch.object(self.window.overlay, "prepare", side_effect=prepare) as setup:
            self.window.set_state("Listening", ready=True, recording=True)
            self.window.display("Processing")
        setup.assert_called_once_with()
        self.assertTrue(self.window.isVisible())

    def test_failed_overlay_setup_blocks_all_show_paths(self):
        with patch.object(self.window.overlay, "prepare", return_value=False):
            self.window.display("Listening", recording=True)
            self.window.showNormal()
            self.assertFalse(self.window.isVisible())

    def test_overlay_background_drag_updates_position_on_release(self):
        self.window.show()
        with patch.object(self.window.overlay, "layer", Mock()), patch.object(self.window.overlay, "move_by") as move:
            QTest.mousePress(self.window, Qt.LeftButton, pos=QPoint(100, 40))
            move.assert_not_called()
            QTest.mouseRelease(self.window, Qt.LeftButton, pos=QPoint(130, 20))
            move.assert_called_once_with(QPoint(30, -20))
            self.toggle.assert_not_called()

    def test_drag_background_uses_system_move_and_button_still_toggles(self):
        self.window.set_state("Ready", ready=True)
        self.window.show()
        handle = Mock()
        handle.startSystemMove.return_value = True
        with patch.object(self.window, "windowHandle", return_value=handle):
            QTest.mouseClick(self.window, Qt.LeftButton, pos=QPoint(100, 40))
            self.toggle.assert_not_called()
            handle.startSystemMove.assert_called_once_with()
            QTest.mouseClick(self.window.record, Qt.LeftButton)
            self.toggle.assert_called_once_with()
            handle.startSystemMove.assert_called_once_with()


class PreferencesUXTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_preferences_fit_and_save_reversible_options(self):
        from whisper_transcriber.ui import Preferences
        from whisper_transcriber.core import Settings
        from PySide6.QtWidgets import QScrollArea
        save = Mock()
        with patch.dict(sys.modules, {"sounddevice": Mock(query_devices=lambda: [])}), \
                patch("whisper_transcriber.ui.list_local_models", return_value=["local:latest"]):
            window = Preferences(Settings(), save, Mock())
            self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
        window.show()
        self.app.processEvents()
        self.assertEqual(window.findChild(QScrollArea).verticalScrollBar().maximum(), 0)
        window.autostart.setChecked(False)
        window.output_mode.setCurrentIndex(window.output_mode.findData("clipboard"))
        self.assertFalse(window.ollama_model.isEnabled())
        window.ollama_enabled.setChecked(True)
        self.assertTrue(window.ollama_model.isEnabled())
        self.assertEqual(window.ollama_model.itemText(0), "local:latest")
        window.ollama_model.setCurrentIndex(0)

        def edit_prompt():
            dialog = self.app.activeModalWidget()
            editor = dialog.findChild(QPlainTextEdit)
            buttons = dialog.findChild(QDialogButtonBox)
            prompt = editor.toPlainText()
            editor.setPlainText("Temporary edit")
            next(button for button in buttons.buttons() if buttons.buttonRole(button) == QDialogButtonBox.ResetRole).click()
            restored = editor.toPlainText()
            editor.setPlainText("Use short paragraphs.")
            dialog.accept()
            return prompt, restored

        observed = []
        QTimer.singleShot(0, lambda: observed.extend(edit_prompt()))
        window.edit_ollama_prompt()
        self.assertEqual(observed, [Settings().ollama_prompt] * 2)
        window.persist(save)
        self.assertFalse(save.call_args.args[0].autostart)
        self.assertEqual(save.call_args.args[0].output_mode, "clipboard")
        self.assertTrue(save.call_args.args[0].ollama_enabled)
        self.assertEqual(save.call_args.args[0].ollama_model, "local:latest")
        self.assertEqual(save.call_args.args[0].ollama_prompt, "Use short paragraphs.")
        window.close()

    def test_ollama_refresh_preserves_manual_model_when_service_is_unavailable(self):
        from whisper_transcriber.core import Settings
        from whisper_transcriber.formatter import FormattingError
        from whisper_transcriber.ui import Preferences

        with patch.dict(sys.modules, {"sounddevice": Mock(query_devices=lambda: [])}), \
                patch("whisper_transcriber.ui.list_local_models", return_value=["local:latest"]):
            window = Preferences(Settings(ollama_enabled=True, ollama_model="custom:4b"), Mock(), Mock())
            self.addCleanup(window.close)
            self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
        self.app.processEvents()
        self.assertEqual(window.ollama_model.currentText(), "custom:4b")
        window.ollama_model.setEditText("manual:8b")
        with patch("whisper_transcriber.ui.list_local_models", side_effect=FormattingError("Ollama unavailable.")):
            window.ollama_refresh.click()
            self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
        self.app.processEvents()
        self.assertEqual(window.ollama_model.currentText(), "manual:8b")
        self.assertEqual(window.ollama_status.text(), "Ollama unavailable.")
        self.assertTrue(window.ollama_refresh.isEnabled())

    def test_copy_disabled_until_text_exists(self):
        window = Transcript(Mock(), Mock())
        self.assertFalse(window.copy_button.isEnabled())
        window.text.setPlainText("Synthetic text")
        self.assertTrue(window.copy_button.isEnabled())
        window.text.clear()
        self.assertFalse(window.copy_button.isEnabled())
        window.close()

    def test_context_menu_request_does_not_record(self):
        from PySide6.QtGui import QContextMenuEvent
        toggle, menu = Mock(), Mock()
        window = Capsule(toggle)
        window.menu_requested.connect(menu)
        event = QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(40, 30), QPoint(140, 130))
        QApplication.sendEvent(window, event)
        menu.assert_called_once_with(QPoint(140, 130))
        toggle.assert_not_called()
        window.close()
