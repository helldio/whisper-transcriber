# Agent guidelines

## Context

Whisper Transcriber is a local dictation application for Linux/Wayland, focused on KDE Plasma and modern NVIDIA GPUs. Keep the interface and user documentation in English. Read `README.md` and `docs/architecture.md` before changing behavior.

English is the project's default language, regardless of the language used in prompts. Write project content, including interface text, documentation, code comments, and messages, in English unless explicitly instructed otherwise.

## Structure

- `src/whisper_transcriber/`: Python application, Qt interface, audio, inference, and portal.
- `tests/`: unittest tests for logic, audio, and simulated portal integration.
- `scripts/install.sh`: Python environment, CUDA dependencies, and desktop integration.
- `scripts/smoke_gpu.py`: integration check with synthetic speech and a real GPU.
- `docs/`: installation, usage, architecture, development, and validation documentation.
- `artifacts/`: shareable visual previews; do not store personal recordings.

## Implementation principles

- Preserve local processing. Do not send audio or transcripts to external services.
- Keep audio callbacks short and inference outside the UI thread.
- Use GlobalShortcuts and the identity registered with the portal; do not capture all keys or require root for everyday use.
- Do not promise support for Super alone, exact placement, overlays, or blur without compositor validation.
- Preserve the minimum press duration, autorepeat suppression, early-release cancellation, and recording limit.
- Never silently switch from CUDA to CPU. Show useful errors to the user.
- Do not write audio, transcripts, or personal context to test files or logs.
- Update relevant documentation and tests when changing behavior or configuration.
- Avoid unnecessary dependency changes; the reference installer uses Python 3.12 and PyTorch CUDA 12.8.

## Verification

Use the project environment when available:

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src
bash -n scripts/install.sh
```

The GPU test is `.venv/bin/python scripts/smoke_gpu.py`; it may download large weights and needs espeak-ng/ffmpeg. Run it for relevant inference changes or hardware validation. Do not use the real microphone as an automatic test; prefer synthetic speech.

For the interface, use `--preview` and inspect the rendering. Preview enumerates audio sources but does not record. Distinguish visual inspection from manual compositor validation. Environment restrictions may hide the GPU or block audio; investigate before concluding that hardware failed.

## Git and delivery

Do not commit virtual environments, downloaded interpreters, caches, weights, credentials, local logs, or personal data. Keep source code, tests, documentation, and relevant previews. Before committing, review staged files and run `git diff --check`. Do not change files outside the project or user preferences unrelated to the requested task.

Record changes, tests performed, and remaining limitations. `docs/validation.md` is an evidence record, not a list of assumed capabilities.
