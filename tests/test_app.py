# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Tray activation tests without a microphone, model, or desktop session."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QSystemTrayIcon

from whisper_transcriber.app import Application
from whisper_transcriber.core import Settings


class TrayClickTests(unittest.TestCase):
    def controller(self, **changes):
        controller = SimpleNamespace(
            settings=Settings(), preview=False, ready=True, busy=False,
            recording=False, start=Mock(), stop=Mock(), show_preferences=Mock(),
            show_transcription=Mock(),
        )
        controller.__dict__.update(changes)
        controller.toggle = lambda: Application.toggle(controller)
        return controller

    def test_default_click_opens_preferences(self):
        controller = self.controller()
        Application.tray_clicked(controller, QSystemTrayIcon.Trigger)
        controller.show_preferences.assert_called_once_with()
        controller.start.assert_not_called()

    def test_record_click_starts_and_next_click_stops(self):
        controller = self.controller(settings=Settings(tray_click_action="record"))
        Application.tray_clicked(controller, QSystemTrayIcon.Trigger)
        controller.start.assert_called_once_with()
        controller.recording = True
        Application.tray_clicked(controller, QSystemTrayIcon.Trigger)
        controller.stop.assert_called_once_with()
        controller.show_preferences.assert_not_called()

    def test_record_click_respects_readiness_busy_and_preview(self):
        for state in ({"ready": False}, {"busy": True}, {"preview": True}):
            with self.subTest(state=state):
                controller = self.controller(settings=Settings(tray_click_action="record"), **state)
                Application.tray_clicked(controller, QSystemTrayIcon.Trigger)
                controller.start.assert_not_called()
                controller.stop.assert_not_called()

    def test_other_activations_do_not_record_or_open_preferences(self):
        for action in ("preferences", "record"):
            for reason in (QSystemTrayIcon.Context, QSystemTrayIcon.DoubleClick,
                           QSystemTrayIcon.MiddleClick, QSystemTrayIcon.Unknown):
                with self.subTest(action=action, reason=reason):
                    controller = self.controller(settings=Settings(tray_click_action=action))
                    Application.tray_clicked(controller, reason)
                    controller.start.assert_not_called()
                    controller.stop.assert_not_called()
                    controller.show_preferences.assert_not_called()

    @patch("whisper_transcriber.app.install_desktop")
    def test_saved_click_action_applies_without_other_restart_settings(self, install):
        controller = self.controller()
        controller.notify = Mock()
        controller.configure_text_input = Mock()
        settings = Settings(tray_click_action="record", language="es")
        with patch.object(settings, "save") as save:
            Application.save(controller, settings)
        save.assert_called_once_with()
        self.assertEqual(controller.settings.tray_click_action, "record")
        self.assertEqual(controller.settings.language, "en")
        Application.tray_clicked(controller, QSystemTrayIcon.Trigger)
        controller.start.assert_called_once_with()

    @patch("whisper_transcriber.app.install_desktop")
    def test_text_output_change_applies_immediately(self, install):
        controller = self.controller(settings=Settings(output_mode="clipboard"))
        controller.notify = Mock()
        controller.configure_text_input = Mock()
        settings = Settings(output_mode="type", ollama_enabled=True, ollama_model="local:latest",
                            ollama_prompt="Preserve the speaker's tone.")
        with patch.object(settings, "save"):
            Application.save(controller, settings)
        self.assertEqual(controller.settings.output_mode, "type")
        self.assertTrue(controller.settings.ollama_enabled)
        self.assertEqual(controller.settings.ollama_model, "local:latest")
        self.assertEqual(controller.settings.ollama_prompt, settings.ollama_prompt)
        controller.configure_text_input.assert_called_once_with()


class StartupTests(unittest.TestCase):
    @patch("whisper_transcriber.app.QSystemTrayIcon.isSystemTrayAvailable")
    def test_startup_visibility_and_ready_indicator(self, tray_available):
        for mode in ("foreground", "minimized", "transcription"):
            for available in (True, False):
                with self.subTest(mode=mode, tray_available=available):
                    tray_available.return_value = available
                    controller = SimpleNamespace(
                        settings=Settings(startup_mode=mode), capsule=Mock(),
                        show_preferences=Mock(), transcript=Mock(), status=Mock(),
                        flash=Mock(), ready=False, show_transcription=Mock(),
                        refresh_transcription=Mock(), start=Mock(),
                    )
                    Application.show_startup(controller)
                    minimized = mode == "minimized" and available
                    self.assertEqual(controller.startup_minimized, minimized)
                    self.assertEqual(controller.show_preferences.call_count, int(not minimized and mode == "foreground"))
                    self.assertEqual(controller.capsule.display.call_count, int(not minimized))
                    self.assertGreaterEqual(controller.show_transcription.call_count, int(not available or mode == "transcription"))
                    controller.start.assert_not_called()
                    Application.loaded(controller, "Model ready")
                    self.assertTrue(controller.ready)
                    self.assertEqual(controller.flash.call_count, int(not minimized))


class TranscriptionFlowTests(unittest.TestCase):
    def controller(self, **changes):
        controller = SimpleNamespace(
            settings=Settings(), busy=False, ready=True, recording=False,
            delivering=False, transcript=Mock(), text_input=Mock(), app=Mock(),
            copy=Mock(), flash=Mock(), refresh_transcription=Mock(), notify=Mock(),
            show_transcription=Mock(), capsule=Mock(), hide_timer=Mock(), trigger=SimpleNamespace(pressed=False),
            toggle_trigger=SimpleNamespace(pressed=False), toggle_hold_timer=Mock(),
        )
        controller.deliver_text = lambda text: Application.deliver_text(controller, text)
        controller.app.focusWindow.return_value = None
        controller.typing_failed = lambda text: Application.typing_failed(controller, text)
        controller.__dict__.update(changes)
        return controller

    @patch("whisper_transcriber.app.QTimer.singleShot", side_effect=lambda ms, callback: callback())
    def test_transcript_output_routes_without_implicit_clipboard_copy(self, timer):
        for mode in ("clipboard", "type"):
            c = self.controller(settings=Settings(output_mode=mode))
            Application.result(c, "Synthetic example")
            c.transcript.text.setPlainText.assert_called_once_with("Synthetic example")
            c.transcript.show.assert_not_called()
            c.transcript.showNormal.assert_not_called()
            self.assertEqual(c.copy.call_count, int(mode == "clipboard"))
            self.assertEqual(c.text_input.type_text.call_count, int(mode == "type"))
            self.assertEqual(c.busy, mode == "type")

    @patch("whisper_transcriber.app.QTimer.singleShot", side_effect=lambda ms, callback: callback())
    def test_typing_refuses_application_focus_and_preserves_text(self, timer):
        c = self.controller(settings=Settings(output_mode="type"))
        c.app.focusWindow.return_value = object()
        Application.result(c, "Synthetic example")
        c.text_input.type_text.assert_not_called()
        c.copy.assert_not_called()
        c.show_transcription.assert_not_called()
        self.assertFalse(c.busy)

    def test_typing_failure_does_not_release_an_inference_guard(self):
        c = self.controller(busy=True)
        Application.typing_failed(c, "Permission denied")
        self.assertTrue(c.busy)
        c.delivering = True
        Application.typing_failed(c, "Input failed")
        self.assertFalse(c.busy)

    def test_stop_keeps_indicators_until_inference_finishes(self):
        c = self.controller(recording=True, trigger=Mock(), toggle_trigger=Mock(), hold_timer=Mock(),
                            recorder=Mock(), hide_timer=Mock(), capsule=Mock(), engine=Mock())
        c.recorder.stop.return_value = (object(), 48000)
        c.recorder.overflow = False
        Application.stop(c)
        self.assertTrue(c.busy)
        self.assertFalse(c.recording)
        c.hide_timer.stop.assert_called_once()
        c.capsule.display.assert_called_once_with("Transcribing…")
        c.refresh_transcription.assert_called_once_with("Transcribing…")

    def test_open_transcription_does_not_start_capture(self):
        c = self.controller(start=Mock())
        Application.show_transcription(c)
        c.capsule.display.assert_called_once_with("Ready to listen", False)
        c.transcript.showNormal.assert_not_called()
        self.assertTrue(c.controls_pinned)
        c.start.assert_not_called()


    @patch("whisper_transcriber.app.QTimer.singleShot")
    def test_typing_waits_for_shortcut_release(self, timer):
        c = self.controller(delivering=True, busy=True)
        c.trigger.pressed = True
        Application.deliver_text(c, "Synthetic example")
        c.text_input.type_text.assert_not_called()
        self.assertTrue(c.busy)
        c.trigger.pressed = False
        timer.call_args.args[1]()
        c.text_input.type_text.assert_called_once_with("Synthetic example")

class SeparateShortcutTests(unittest.TestCase):
    def controller(self):
        from whisper_transcriber.core import Trigger
        return SimpleNamespace(
            ready=True, busy=False, recording=False, settings=Settings(),
            trigger=Trigger('hold'), toggle_trigger=Trigger('toggle'),
            hold_timer=Mock(), toggle_hold_timer=Mock(), start=Mock(), stop=Mock(),
            show_transcription=Mock(), press=Mock(), release=Mock(),
        )

    def test_controls_shortcut_never_starts_capture(self):
        c = self.controller()
        Application.shortcut_press(c, 'controls')
        c.show_transcription.assert_called_once_with()
        c.start.assert_not_called()
        c.stop.assert_not_called()

    def test_toggle_shortcut_waits_for_minimum_and_stops_on_second_press(self):
        c = self.controller()
        Application.shortcut_press(c, 'toggle')
        c.toggle_hold_timer.start.assert_called_once_with(c.settings.hold_ms)
        c.start.assert_not_called()
        Application.activate_toggle_after_delay(c)
        c.start.assert_called_once_with()
        c.recording = True
        Application.shortcut_release(c, 'toggle')
        c.stop.assert_not_called()
        Application.shortcut_press(c, 'toggle')
        c.stop.assert_called_once_with()

    def test_early_release_busy_and_repeated_toggle_do_not_start(self):
        for busy in (False, True):
            c = self.controller()
            c.busy = busy
            Application.shortcut_press(c, 'toggle')
            Application.shortcut_press(c, 'toggle')
            Application.shortcut_release(c, 'toggle')
            Application.activate_toggle_after_delay(c)
            c.start.assert_not_called()
            c.stop.assert_not_called()

    def test_ignored_dictation_press_does_not_stop_toggle_on_release(self):
        c = self.controller()
        c.recording = True
        c.toggle_trigger.pressed = True
        Application.shortcut_press(c, 'dictate')
        Application.shortcut_release(c, 'dictate')
        c.press.assert_not_called()
        c.release.assert_not_called()
        c.stop.assert_not_called()

    def test_explicit_quit_releases_active_capsule_close_guard(self):
        c = SimpleNamespace(capsule=SimpleNamespace(active=True), app=Mock())
        Application.quit(c)
        self.assertFalse(c.capsule.active)
        c.app.quit.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()


class ControlsVisibilityTests(unittest.TestCase):
    @patch("whisper_transcriber.app.QSystemTrayIcon.isSystemTrayAvailable", return_value=True)
    def test_unpin_hides_only_when_idle(self, tray):
        for recording, busy in ((False, False), (True, False), (False, True)):
            c = SimpleNamespace(recording=recording, busy=busy, controls_pinned=True,
                                hide_timer=Mock(), capsule=Mock(), show_transcription=Mock())
            Application.set_controls_pinned(c, False)
            self.assertFalse(c.controls_pinned)
            self.assertEqual(c.capsule.hide.call_count, int(not recording and not busy))
            Application.set_controls_pinned(c, True)
            c.show_transcription.assert_called_once_with()

    @patch("whisper_transcriber.app.QSystemTrayIcon.isSystemTrayAvailable", return_value=False)
    def test_no_tray_keeps_controls_accessible(self, tray):
        c = SimpleNamespace(recording=False, busy=False, controls_pinned=True,
                            hide_timer=Mock(), capsule=Mock())
        Application.set_controls_pinned(c, False)
        c.capsule.hide.assert_not_called()


class TrayControlsToggleTests(unittest.TestCase):
    def test_tray_controls_action_routes_to_toggle(self):
        c = SimpleNamespace(settings=Settings(tray_click_action="transcription"), toggle_controls=Mock())
        Application.tray_clicked(c, QSystemTrayIcon.Trigger)
        c.toggle_controls.assert_called_once_with()

    def test_visibility_and_active_pin_toggle(self):
        for visible, active, pinned, expected in (
            (False, False, False, True),
            (True, False, False, False),
            (True, True, True, False),
            (True, True, False, True),
        ):
            with self.subTest(visible=visible, active=active, pinned=pinned):
                c = SimpleNamespace(capsule=Mock(), recording=active, busy=False,
                                    controls_pinned=pinned, set_controls_pinned=Mock())
                c.capsule.isVisible.return_value = visible
                Application.toggle_controls(c)
                c.set_controls_pinned.assert_called_once_with(expected)

    def test_shortcut_status_moves_to_tooltip_including_errors(self):
        c = SimpleNamespace(tray=Mock(), shortcut_dialog=None, notify=Mock())
        Application.shortcut_ready(c, "Controls: Ctrl+Alt+D · Dictation: Ctrl+Alt+Space")
        c.tray.setToolTip.assert_called_with("Whisper Transcriber\nControls: Ctrl+Alt+D\nDictation: Ctrl+Alt+Space")
        Application.shortcut_error(c, "Service unavailable")
        self.assertIn("Shortcuts need attention", c.tray.setToolTip.call_args.args[0])
