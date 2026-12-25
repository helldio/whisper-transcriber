# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""One persistent model, serialized inference, no cloud APIs or audio files."""
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QObject, Signal
import numpy as np
from .formatter import FormattingError, format_transcript


class Engine(QObject):
    loaded = Signal(str)
    result = Signal(str)
    failed = Signal(str)
    formatting = Signal()
    formatting_failed = Signal(str)

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="whisper")
        self.model = None

    def load(self):
        self.pool.submit(self._load)

    def _load(self):
        try:
            import torch
            import whisper
            if self.settings.device == "cuda":
                if not torch.cuda.is_available():
                    raise RuntimeError("CUDA is unavailable. Check the driver and PyTorch installation, or select CPU in preferences.")
                capability = torch.cuda.get_device_capability()
                if capability[0] >= 12 and (not torch.version.cuda or tuple(map(int, torch.version.cuda.split('.')[:2])) < (12, 8)):
                    raise RuntimeError("The RTX 5090 requires PyTorch with CUDA 12.8 or later.")
                # Actually execute a kernel before allocating the full model.
                (torch.ones(8, device="cuda") * 2).sum().item()
            self.model = whisper.load_model(self.settings.model, device=self.settings.device)
            device = torch.cuda.get_device_name() if self.settings.device == "cuda" else "CPU"
            self.loaded.emit(f"{self.settings.model} · {device}")
        except Exception as exc:
            self.failed.emit(f"Could not load the model: {exc}")

    def transcribe(self, audio, rate):
        ollama_model = self.settings.ollama_model if self.settings.ollama_enabled else ""
        self.pool.submit(self._transcribe, audio, rate, ollama_model, self.settings.ollama_prompt)

    def _transcribe(self, audio, rate, ollama_model, ollama_prompt):
        try:
            import torch
            import whisper
            if len(audio) < rate * 0.25 or float(np.sqrt(np.mean(audio ** 2))) < 0.001:
                self.result.emit("")
                return
            if rate != 16000:
                # Whisper already requires ffmpeg; use its antialiased resampler in memory.
                import subprocess
                result = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(rate),
                    "-ac", "1", "-i", "pipe:0", "-f", "f32le", "-ar", "16000", "pipe:1"],
                    input=audio.astype("<f4").tobytes(), capture_output=True, check=True, timeout=60)
                audio = np.frombuffer(result.stdout, dtype="<f4").copy()
            if self.model is None:
                raise RuntimeError("Model has not loaded yet")
            with torch.inference_mode():
                output = self.model.transcribe(audio, language=None if self.settings.language == "auto" else self.settings.language,
                    task="transcribe", fp16=self.settings.device == "cuda", beam_size=5,
                    temperature=0, condition_on_previous_text=False, verbose=None,
                    initial_prompt=self.settings.prompt or None)
            text = output["text"].strip()
        except Exception:
            # Inference exceptions can include prompt text or decoded tokens.
            self.failed.emit("Transcription failed. Check available memory and ffmpeg, then try a shorter recording.")
            return
        if text and ollama_model:
            self.formatting.emit()
            try:
                text = format_transcript(text, ollama_model, ollama_prompt)
            except FormattingError as exc:
                self.formatting_failed.emit(f"{exc} Using the original transcript.")
        self.result.emit(text)

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
