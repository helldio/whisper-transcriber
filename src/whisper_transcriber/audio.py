# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

import threading
import numpy as np
import sounddevice as sd


class Recorder:
    def __init__(self, max_seconds, microphone=""):
        self.max_seconds = max_seconds
        self.microphone = microphone or None
        self.stream = None
        self.lock = threading.Lock()
        self.chunks = []
        self.levels = [0.0] * 36
        self.samples = 0
        self.overflow = False
        self.rate = 16000

    def start(self):
        self.chunks = []
        self.samples = 0
        self.overflow = False
        self.levels = [0.0] * 36
        # Native device rate avoids assuming every PipeWire source accepts 16 kHz.
        self.rate = int(sd.query_devices(self.microphone, "input")["default_samplerate"])
        self.stream = sd.InputStream(device=self.microphone, samplerate=self.rate,
            channels=1, dtype="float32", blocksize=max(1, self.rate // 50), callback=self.callback)
        try:
            self.stream.start()
        except Exception:
            self.stream.close()
            self.stream = None
            raise

    def callback(self, data, frames, time_info, status):
        with self.lock:
            self.overflow |= bool(status.input_overflow)
            remaining = self.max_seconds * self.rate - self.samples
            if remaining <= 0:
                return
            chunk = data[:remaining, 0].copy()
            self.chunks.append(chunk)
            self.samples += len(chunk)
            rms = float(np.sqrt(np.mean(chunk ** 2))) if len(chunk) else 0.0
            self.levels = self.levels[1:] + [min(1.0, rms * 9)]

    def snapshot(self):
        with self.lock:
            return self.levels[:], self.samples / self.rate

    def stop(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        with self.lock:
            audio = np.concatenate(self.chunks) if self.chunks else np.zeros(0, dtype=np.float32)
            self.chunks = []
        return audio, self.rate
