# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

import json
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from whisper_transcriber.core import APP_ID, Settings, Trigger, config_path


class TriggerTests(unittest.TestCase):
    def test_short_press_does_not_record(self):
        t = Trigger()
        self.assertEqual(t.press(), "arm")
        self.assertIsNone(t.release())
        self.assertIsNone(t.elapsed())
        self.assertFalse(t.recording)

    def test_hold_records_until_release(self):
        t = Trigger()
        t.press()
        self.assertEqual(t.elapsed(), "start")
        self.assertEqual(t.release(), "stop")
        self.assertIsNone(t.release())

    def test_toggle_and_key_repeat(self):
        t = Trigger("toggle")
        t.press()
        t.elapsed()
        self.assertIsNone(t.press())
        self.assertIsNone(t.release())
        self.assertTrue(t.recording)
        self.assertEqual(t.press(), "stop")
        self.assertIsNone(t.press())

    def test_busy_press_cannot_start_after_model_becomes_ready(self):
        t = Trigger()
        self.assertIsNone(t.press(busy=True))
        self.assertIsNone(t.elapsed())
        self.assertIsNone(t.press())
        t.release()
        self.assertEqual(t.press(), "arm")

    def test_forced_stop_does_not_rearm_held_key(self):
        t = Trigger()
        t.press()
        t.elapsed()
        t.reset()
        self.assertIsNone(t.press())
        self.assertIsNone(t.release())
        self.assertEqual(t.press(), "arm")


class SettingsTests(unittest.TestCase):
    def test_invalid_xdg_config_home_never_uses_the_working_directory(self):
        for value in ("", "relative"):
            with self.subTest(value=value), patch.dict(os.environ, {"XDG_CONFIG_HOME": value}):
                self.assertEqual(config_path(), Path.home() / ".config" / APP_ID / "settings.json")

    def test_settings_are_private_before_the_first_write(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prefs" / "settings.json"
            dump = json.dump
            def check_permissions(data, stream, **kwargs):
                self.assertEqual(os.fstat(stream.fileno()).st_mode & 0o777, 0o600)
                return dump(data, stream, **kwargs)
            with patch("whisper_transcriber.core.json.dump", side_effect=check_permissions) as write:
                Settings().save(path)
                write.assert_called_once()
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_failed_save_preserves_previous_preferences_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            Settings(language="pt").save(path)
            with patch("whisper_transcriber.core.os.fsync", side_effect=OSError), self.assertRaises(OSError):
                Settings(language="es").save(path)
            self.assertEqual(Settings.load(path).language, "pt")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_new_configuration_defaults_to_english(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings.load(Path(directory) / "missing.json")
            self.assertEqual(settings.language, "en")

    def test_saved_language_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            settings = Settings(language="pt")
            settings.save(path)
            self.assertEqual(Settings.load(path).language, "pt")

    def test_explicit_clipboard_choice_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            Settings(output_mode="clipboard").save(path)
            self.assertEqual(Settings.load(path).output_mode, "clipboard")

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            settings = Settings(prompt="Zoë, NVIDIA", hold_ms=500, tray_click_action="record",
                                startup_mode="transcription", output_mode="type",
                                ollama_enabled=True, ollama_model="local:latest",
                                ollama_prompt="Preserve the speaker’s tone.\nUse short paragraphs.")
            settings.save(path)
            self.assertEqual(settings, Settings.load(path))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_invalid_configuration(self):
        for change in [{"hold_ms": -1}, {"model": "unknown"}, {"max_seconds": 0}, {"shortcut": ""}, {"language": "oops"}, {"tray_click_action": "unknown"}, {"startup_mode": "unknown"}, {"output_mode": "unknown"}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                Settings(**change).validate()

    def test_existing_configuration_defaults_to_preferences_on_tray_click(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text('{"language": "pt"}')
            settings = Settings.load(path)
            self.assertEqual(settings.tray_click_action, "preferences")
            self.assertEqual(settings.language, "pt")
            self.assertEqual(settings.startup_mode, "minimized")
            self.assertEqual(settings.output_mode, "type")
            self.assertFalse(settings.ollama_enabled)
            self.assertEqual(settings.ollama_prompt, Settings().ollama_prompt)

    def test_enabled_formatter_requires_a_model(self):
        with self.assertRaisesRegex(ValueError, "installed Ollama model"):
            Settings(ollama_enabled=True, ollama_model=" ").validate()


if __name__ == "__main__":
    unittest.main()
