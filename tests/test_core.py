import tempfile
from pathlib import Path
import unittest
from whisper_transcriber.core import Settings, Trigger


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
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            settings = Settings(prompt="João, NVIDIA", hold_ms=500)
            settings.save(path)
            self.assertEqual(settings, Settings.load(path))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_invalid_configuration(self):
        for change in [{"hold_ms": -1}, {"model": "unknown"}, {"max_seconds": 0}, {"shortcut": ""}, {"language": "oops"}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                Settings(**change).validate()


if __name__ == "__main__":
    unittest.main()
