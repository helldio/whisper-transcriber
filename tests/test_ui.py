"""Window lifecycle checks without a microphone or compositor."""
import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QApplication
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

    def test_wayland_capsule_waits_for_compositor_guard_before_mapping(self):
        self.window.stacking.command = 'qdbus6'
        self.window.stacking.set_enabled = Mock()
        self.window.display('Ready')
        self.assertFalse(self.window.isVisible())
        self.window.show_pending()
        self.assertTrue(self.window.isVisible())
        self.window.stacking.command = None

    def test_hiding_pending_capsule_cancels_late_mapping(self):
        self.window.stacking.command = 'qdbus6'
        self.window.stacking.set_enabled = Mock()
        self.window.display('Ready')
        self.window.hide()
        self.window.show_pending()
        self.assertFalse(self.window.isVisible())
        self.window.stacking.command = None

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
        import sys
        from whisper_transcriber.ui import Preferences
        from whisper_transcriber.core import Settings
        from PySide6.QtWidgets import QScrollArea
        save = Mock()
        with patch.dict(sys.modules, {"sounddevice": Mock(query_devices=lambda: [])}):
            window = Preferences(Settings(), save, Mock())
        window.show()
        self.app.processEvents()
        self.assertEqual(window.findChild(QScrollArea).verticalScrollBar().maximum(), 0)
        window.autostart.setChecked(False)
        window.output_mode.setCurrentIndex(window.output_mode.findData("clipboard"))
        window.persist(save)
        self.assertFalse(save.call_args.args[0].autostart)
        self.assertEqual(save.call_args.args[0].output_mode, "clipboard")
        window.close()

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
