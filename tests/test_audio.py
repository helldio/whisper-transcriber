# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

import unittest
from unittest.mock import patch
import numpy as np
from whisper_transcriber.audio import Recorder


class Status:
    input_overflow = False


class AudioTests(unittest.TestCase):
    def test_capture_is_bounded_and_waveform_follows_audio(self):
        recorder = Recorder(1)
        recorder.rate = 100
        for _ in range(4):
            recorder.callback(np.ones((40, 1), dtype=np.float32) * .05, 40, None, Status())
        levels, seconds = recorder.snapshot()
        self.assertEqual(seconds, 1)
        self.assertGreater(levels[-1], .4)
        audio, rate = recorder.stop()
        self.assertEqual(rate, 100)
        self.assertEqual(len(audio), 100)
        self.assertEqual(recorder.chunks, [])

    def test_overflow_is_reported(self):
        recorder = Recorder(1)
        status = Status()
        status.input_overflow = True
        recorder.callback(np.zeros((30, 1), dtype=np.float32), 30, None, status)
        self.assertTrue(recorder.overflow)
        self.assertEqual(recorder.snapshot()[0][-1], 0)

    @patch('whisper_transcriber.audio.sd')
    def test_failed_start_closes_device(self, sd):
        sd.query_devices.return_value = {'default_samplerate': 48000}
        sd.InputStream.return_value.start.side_effect = RuntimeError('unavailable')
        recorder = Recorder(10)
        with self.assertRaises(RuntimeError):
            recorder.start()
        sd.InputStream.return_value.close.assert_called_once()
        self.assertIsNone(recorder.stream)
