"""Integration check with synthetic Portuguese speech, without using the microphone."""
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
    print('Modelo carregado:', description, flush=True)
    wave = subprocess.run(['espeak-ng', '-v', 'pt-br', '--stdout', 'Este é um teste de transcrição de voz em português.'], capture_output=True, check=True).stdout
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-f', 'f32le', '-ar', '48000', '-ac', '1', 'pipe:1'], input=wave, capture_output=True, check=True).stdout
    engine.transcribe(np.frombuffer(pcm, dtype='<f4').copy(), 48000)

def result(text):
    global result_code
    print('Transcrição:', text, flush=True)
    result_code = 0 if 'teste' in text.lower() and 'português' in text.lower() else 1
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
