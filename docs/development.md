# Development

## Setup

Follow [Installation](installation.md). The project uses a `src/` layout and an editable installation. The code requires Python 3.11–3.13; the reference installation uses 3.12. Do not commit `.venv/`, `.python/`, caches, weights, audio, or personal transcripts.

## Automated tests

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src
bash -n scripts/install.sh
```

`test_core.py` covers settings and trigger transitions. `test_audio.py` covers capture limits, levels, audio loss, and cleanup after failures. `test_portal.py` covers identity registration, response ordering, and event isolation. Tests do not need a model or GPU, but importing sounddevice may initialize the system audio backend.

To test only logic independent of the desktop:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p test_core.py -v
```

## Visual preview

```sh
.venv/bin/whisper-transcriber --preview
```

The preview does not record audio or load Whisper. The preferences dialog enumerates input devices, so it still needs a working audio backend. Waves in this mode are illustrative. Check transparency, text, dimensions, and focus in a real Wayland session; offscreen rendering does not validate compositor behavior.

## GPU integration test

Requires `espeak-ng`, ffmpeg, the NVIDIA driver, and a CUDA build of PyTorch:

```sh
.venv/bin/python scripts/smoke_gpu.py
```

The script loads large-v3 and transcribes synthetic English speech without using the microphone. It may download several GB of weights. Audio is generated and resampled in memory. The process succeeds when the output contains the expected terms. This checks the execution path; it does not establish an accuracy metric for real speech. The initial Portuguese test is retained as historical evidence in the validation record.

## Changes

Keep audio access and inference outside the UI thread. Do not bypass the portal with global keyboard capture. When changing shortcuts, preserve short-press cancellation and repeat handling. Preference changes must update validation, the interface, and documentation together.

When reporting validation, distinguish automated tests, visual rendering, real inference, and manual desktop interaction. Update [the validation record](validation.md) with evidence, without turning pending checks into passing results.
