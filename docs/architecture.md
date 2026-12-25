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
| `ui.py` | Translucent capsule, preferences, and optional last-transcript window |
| `stacking.py` | Scoped runtime keep-above integration with KWin on KDE/Wayland |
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
8. Text returns to the UI thread through a Qt signal. On Wayland, `wl-copy` updates the clipboard without depending on window focus. Alternatively, a keyboard-only RemoteDesktop portal session types through NotifyKeyboardKeysym on its asyncio thread, after keyboard permission, shortcut release, and a short delay. It does not modify the clipboard or capture the screen. The controller refuses delivery while one of its own windows has focus, remains busy through insertion, and reports failures without silently changing output modes. The last transcript remains available in the application.

## Concurrency and state

The interface and its timers run on the main Qt thread. Separate Trigger instances and minimum-press timers handle the legacy dictation action and the dedicated toggle action; output waits for both recording shortcuts to be released. The portal has a dedicated thread with an asyncio loop and forwards events through signals. Model loading and transcription share a single-worker `ThreadPoolExecutor`. The audio callback protects its buffers with a lock.

`Trigger` controls pressing, waiting, and recording; the controller prevents recording until the model is ready or while a transcription is in progress. The UI timer also checks elapsed time using a monotonic clock and detects an inactive audio stream. Only one recording and one inference can run at a time.

The tray's primary click opens preferences by default, shows the idle capsule, or starts/stops recording according to the saved preference. The context menu exposes Dictation controls, Last transcript, and Preferences separately. Dragging the capsule background requests a compositor-managed move through QWindow.startSystemMove, leaving button clicks separate and preserving the existing focus guard. Initial placement is requested only once per run. The capsule's focusless Start/Stop button bypasses the keyboard press delay while retaining readiness, inference, and duration guards. The capsule is the only UI automatically shown while recording, inference, or insertion is active; it rejects close/minimize requests. Explicitly opening the controls pins the capsule between dictations. The optional, read-only last-transcript window never opens automatically, including on errors, and has no recording controls. Preferences scroll on shorter displays. Text output and tray action changes apply immediately on save. Selecting typing starts the keyboard portal if necessary; an explicitly saved clipboard choice is preserved, while new configurations default to typing.

Portal responses are associated with the expected path before the call to avoid losing a response that arrives before the method returns. The session only accepts events for its own shortcut. The dedicated Shortcuts dialog opens the version 2 portal editor, refreshes assignments with ListShortcuts, handles ShortcutsChanged, and provides explicit reconnection without restarting inference. Reconnection closes the previous portal session before rebinding. Shutdown closes the session before stopping the event loop.

On KDE/Wayland, `KWinStacking` loads a small runtime script through the session bus on a worker, scoped by the current process ID and each window’s title. The active title marks the keep-above state; the script watches caption changes and newly mapped windows. The script is prepared before the capsule is mapped, so it can remember the previously active window before a click or show steals focus. It watches window activation and restores that previous, still-existing window only when this process’s capsule becomes active. It does not redirect focus from Preferences, Shortcuts, or Last transcript. The same script is reused across recordings. If installation fails, the capsule is left hidden rather than mapped without protection. The capsule keeps its stacking request while visible, without remapping the Wayland window or taking focus. Normal exit unloads the runtime scripts. No desktop preference files or global window rules are changed. The integration uses the [KWin scripting API](https://develop.kde.org/docs/plasma/kwin/api/).

## Persistence and limitations

Preferences are persisted by replacing a temporary file. Model weights use the Whisper cache. The application does not save audio or transcripts, but the system clipboard may keep its own history. The model remains resident until the process exits; ongoing inference is not forcibly interrupted on exit.

The interface uses translucent Qt windows. There is no layer-shell integration, guaranteed blur, neural voice activity detector, persistent history, or incremental transcription. Direct typing uses Unicode keysyms, normalizes whitespace to spaces, and discards other control characters. For RemoteDesktop version 2 or newer, the app requests `persist_mode=2` and restores keyboard authorization with a saved `restore_token`. Single-use tokens are consumed before restoration and replaced immediately with the token returned by Start, only after keyboard permission is granted. Tokens are stored separately from preferences at `$XDG_STATE_HOME/io.github.whisper_transcriber/keyboard-permission.json` (default `~/.local/state`), atomically replaced with mode 0600 in an application directory created with mode 0700. No token is logged or included in notifications. A malformed state file is discarded; an unreadable or unwritable state file produces a generic warning while ordinary keyboard authorization remains available. Portals older than version 2 use temporary authorization. If persistence is declined, revoked, or no replacement token is returned, the next launch may prompt again. Restoration failures use the portal’s normal authorization flow rather than an application retry loop. Access to the microphone, GPU, portals, and compositor must be validated in a real graphical session.

### Interface revision (2026-11-13)

The capsule emits a context-menu request to the controller, which shares its tray menu and refreshes action states before opening it. Pinning is reversible and hiding is guarded during recording/processing. Preferences uses two grouped columns inside a scroll area, with a fixed action footer. The controller retains saved preferences separately from active inference settings so reopening the dialog does not discard restart-pending values. An already visible preferences window is reused to preserve edits. Transcript copy availability follows its text content.
