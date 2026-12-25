# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Integration check with synthetic English speech, without using the microphone."""
import subprocess
import sys
from PySide6.QtCore import QCoreApplication, QTimer
import numpy as np
from whisper_transcriber.core import Settings
from whisper_transcriber.engine import Engine

app = QCoreApplication([])
engine = Engine(Settings())
result_code = 1

def loaded(description):
    print('Model loaded:', description, flush=True)
    wave = subprocess.run(['espeak-ng', '-v', 'en-us', '--stdout', 'This is a test of English speech transcription.'], capture_output=True, check=True).stdout
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-f', 'f32le', '-ar', '48000', '-ac', '1', 'pipe:1'], input=wave, capture_output=True, check=True).stdout
    engine.transcribe(np.frombuffer(pcm, dtype='<f4').copy(), 48000)

def result(text):
    global result_code
    print('Transcript:', text, flush=True)
    result_code = 0 if 'test' in text.lower() and 'english' in text.lower() else 1
    app.quit()

def failed(message):
    print(message, flush=True)
    app.quit()

engine.loaded.connect(loaded)
engine.result.connect(result)
engine.failed.connect(failed)
QTimer.singleShot(0, engine.load)
app.exec()
engine.close()
sys.exit(result_code)
