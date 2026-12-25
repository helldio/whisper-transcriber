# Architecture

## Components

| File in `src/whisper_transcriber/` | Responsibility |
| --- | --- |
| `app.py` | Lifecycle, tray, recording state, text output, and coordination |
| `core.py` | Preferences, validation, persistence, and trigger semantics |
| `permissions.py` | Private, atomic storage of the keyboard portal restore token, separate from preferences |
| `portal.py` | Application identification and GlobalShortcuts and keyboard-only RemoteDesktop sessions over D-Bus |
| `audio.py` | Capture with sounddevice/PortAudio and audio level history |
| `engine.py` | Whisper loading, resampling, and serialized inference |
| `formatter.py` | Optional transcript cleanup through the local Ollama API |
| `ui.py` | Translucent capsule, preferences, and optional last-transcript window |
| `overlay.py` | Capsule-only layer-shell setup and placement on KDE/Wayland |
| `desktop.py` | Application menu and autostart entries |

## Flow

1. The application checks for an existing instance with `QLockFile`, reads preferences, and creates the tray icon.
   The startup mode defaults to minimized in the tray, suppressing the initial loading/ready capsule. Foreground mode opens preferences; transcription mode opens the idle capsule without capture. Without a tray, the capsule opens regardless of this setting. Preview always shows the interface. Startup mode takes effect on the next launch, and errors remain visible in either mode.
2. The portal registers its D-Bus connection with `org.freedesktop.host.portal.Registry` before creating the session and binding three actions: `dictate`, `toggle`, and `controls`. Preferred combinations are suggestions; the UI displays only portal-reported assignments. Versions without this interface are tolerated.
3. The model loads outside the UI thread. CUDA is checked with a computation before allocating the model; errors never cause a silent switch to CPU.
4. An Activated event starts the minimum press timer. Repeated events from the same key are ignored. Early release cancels the recording intent.
5. Capture uses the device's native sample rate, mono, and float32. The callback accumulates audio in memory up to the limit and updates 36 RMS levels for the interface.
6. Releasing in hold mode, pressing again in toggle mode, or reaching the limit closes the audio stream and sends the data to the executor.
7. If needed, ffmpeg resamples in memory to 16 kHz. Whisper uses transcription, temperature zero, beam size 5, FP16 on CUDA, and no context carried between segments.
8. When formatting is enabled and Whisper returns text, the worker checks that the selected model is installed locally. It sends the copyediting rules and custom preferences as a system message and the dictation as a JSON string field in the user message to Ollama over loopback. The model and preferences are captured when the recording is submitted for transcription. The worker requires a complete response matching the edited transcript schema and checks that it retains most of the original wording. On failure, it emits a sanitized warning and continues with the original text. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
9. Text returns to the UI thread through a Qt signal. On Wayland, `wl-copy` updates the clipboard without depending on window focus. Alternatively, a keyboard-only RemoteDesktop portal session types through NotifyKeyboardKeysym on its asyncio thread, after keyboard permission, shortcut release, and a short delay. It does not modify the clipboard or capture the screen. The controller refuses delivery while one of its own windows has focus, remains busy through insertion, and reports failures without silently changing output modes. The last transcript remains available in the application.

## Concurrency and state

The interface and its timers run on the main Qt thread. Separate Trigger instances and minimum-press timers handle the legacy dictation action and the dedicated toggle action; output waits for both recording shortcuts to be released. The portal has a dedicated thread with an asyncio loop and forwards events through signals. Model loading and transcription share a single-worker `ThreadPoolExecutor`. The audio callback protects its buffers with a lock.

Preferences discovers installed Ollama models in a Qt pool worker and populates the editable model list on the main thread. Discovery shares the local-model check used before sending a transcript.

`Trigger` controls pressing, waiting, and recording; the controller prevents recording until the model is ready or while a transcription is in progress. The UI timer also checks elapsed time using a monotonic clock and detects an inactive audio stream. Only one recording and one inference can run at a time.

The tray's primary click opens preferences by default, toggles the idle capsule, or starts/stops recording according to the saved preference. The context menu exposes Dictation controls, Last transcript, and Preferences separately. Dragging the capsule background updates its layer-shell margins on release on KDE/Wayland. Other platforms use QWindow.startSystemMove. Initial placement is requested only once per run, and button clicks stay separate. The capsule's focusless Start/Stop button bypasses the keyboard press delay while retaining readiness, inference, and duration guards. The capsule is the only UI automatically shown while recording, inference, or insertion is active; it rejects close/minimize requests. Explicitly opening the controls pins the capsule between dictations. The optional, read-only last-transcript window never opens automatically, including on errors, and has no recording controls. Preferences scroll on shorter displays. Text output and tray action changes apply immediately on save. Selecting typing starts the keyboard portal if necessary; an explicitly saved clipboard choice is preserved, while new configurations default to typing.

The application records the unique D-Bus sender of the portal registration reply. It addresses subsequent calls to that connection and checks the sender of every signal, including directed signals that bypass broadcast match rules. It registers each expected response path before making the request so an early response is not lost. Shortcut events must also match the desktop object path, active session, and action.

The dedicated Shortcuts dialog opens the version 2 portal editor, refreshes assignments with ListShortcuts, handles ShortcutsChanged, and provides explicit reconnection without restarting inference. Reconnection closes the previous portal session before rebinding. Shutdown closes the session before stopping the event loop.

On KDE/Wayland, `CapsuleOverlay` uses the LayerShellQt QML bindings to assign the overlay layer with keyboard interactivity disabled before showing the capsule. Pointer input remains available for Start/Stop and dragging. The overlay reserves no screen space. If the module cannot be loaded, the capsule stays hidden and a tray notification reports the failure. Preferences, Shortcuts, and Last transcript use normal Qt windows. [LayerShellQt implementation](https://github.com/KDE/layer-shell-qt/blob/master/src/interfaces/window.cpp)

## Persistence and limitations

Preferences and keyboard tokens use separate files. Each write starts with a unique temporary file created with mode 0600 in the destination directory. The application flushes and syncs the data before atomically replacing the destination. New application directories use mode 0700. Empty or relative XDG configuration, data and state paths fall back to the corresponding directories under the user's home.

Model weights use the Whisper cache. The application does not save audio or transcripts, but the system clipboard may keep its own history. The model remains resident until the process exits. Ongoing inference is not forcibly interrupted on exit.

The interface uses translucent Qt windows. There is no guaranteed blur, neural voice activity detector, persistent history, or incremental transcription. Direct typing uses Unicode keysyms, normalizes whitespace to spaces, and discards other control characters. For RemoteDesktop version 2 or newer, the app requests `persist_mode=2` and restores keyboard authorization with a saved `restore_token`. Single-use tokens are consumed before restoration and replaced immediately with the token returned by Start, only after keyboard permission is granted. Tokens are stored separately from preferences at `$XDG_STATE_HOME/io.github.whisper_transcriber/keyboard-permission.json` (default `~/.local/state`), atomically replaced with mode 0600 in an application directory created with mode 0700. No token is logged or included in notifications. A malformed state file is discarded; an unreadable or unwritable state file produces a generic warning while ordinary keyboard authorization remains available. Portals older than version 2 use temporary authorization. If persistence is declined, revoked, or no replacement token is returned, the next launch may prompt again. Restoration failures use the portal’s normal authorization flow rather than an application retry loop. Access to the microphone, GPU, portals, and compositor must be validated in a real graphical session.

### Interface revision (2026-11-13)

The capsule emits a context-menu request to the controller, which shares its tray menu and refreshes action states before opening it. Pinning is reversible and hiding is guarded during recording/processing. Preferences uses two grouped columns inside a scroll area, with a fixed action footer. The controller retains saved preferences separately from active inference settings so reopening the dialog does not discard restart-pending values. An already visible preferences window is reused to preserve edits. Transcript copy availability follows its text content.
