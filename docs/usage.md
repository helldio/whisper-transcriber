# Usage and configuration

1. Open the application and accept/configure the shortcut in the KDE dialog.
2. Wait for “Ready to listen”. The default is **Ctrl+Alt+Space**, held for at least **350 ms**.
3. Keep holding while speaking. The translucent capsule displays the microphone's actual level and recording duration.
4. Release to transcribe into the focused text field. New configurations default to direct typing; grant KDE keyboard permission first. Explicitly saved clipboard preferences are preserved.
5. Use the tray icon to open **Dictation controls**, record manually, or adjust preferences.

Toggle mode is also available: hold the shortcut for the minimum duration to start, release it, and press again to finish. Set 0 ms for immediate toggling. The default recording limit is five minutes, configurable up to thirty minutes.

Preferences include the model (large-v3, large-v3-turbo, or medium), CUDA/CPU, language, microphone, vocabulary context, and autostart. Use the separate **Shortcuts…** area for keyboard assignments and recording shortcut behavior. Restart after changing preferences. New configurations default to English; automatic language detection, Portuguese, and Spanish are also available. Existing saved language choices are preserved.

By default, a primary click on the tray icon opens preferences. Set **Tray icon click** to **Start / stop recording** to start recording directly and click again to stop and transcribe. This setting applies immediately after saving, independently of the keyboard shortcut mode and minimum press duration. The model must be ready and no transcription may be in progress. The recording limit still applies. Right-click the tray icon to access **Preferences**, **Dictation controls**, and the other menu actions.

Set **On startup** to **Minimized to tray** (default), **Show dictation controls (idle)**, or **Open preferences in foreground**. Opening the transcription window never starts recording; press **Start** when ready. You can also open it at any time through the tray’s **Dictation controls** action, or set **Tray icon click** to **Toggle dictation controls**. This applies the next time the application starts, including automatic startup at login. Minimized startup hides the preferences and loading/ready capsule; recording indicators and errors still appear normally. If no system tray is available, the transcription window opens so the application remains accessible (foreground-preferences mode also opens preferences). The system may still show the shortcut confirmation dialog. Wayland controls focus and whether a window appears above others.

## Dictation controls and text output

The discreet 328 × 88 px capsule is the main dictation interface. It contains **Start / Stop**, audio levels, and status. Drag the status or waveform area to move the capsule; Start/Stop remains a separate click target. On KDE/Wayland the capsule moves when you release the mouse button. The application keeps its chosen position between shows during the current run. Its button does not request keyboard focus, so the destination text field can remain active. Manual Start/Stop bypasses the shortcut's minimum press delay. Loading and processing disable Start. Opening **Dictation controls** never opens the microphone. When explicitly opened from the tray or at startup, the capsule stays available after each dictation.

While recording, transcribing, or inserting text, the capsule stays visible and rejects closing/minimizing. On KDE/Wayland, KWin places the capsule in its overlay layer and keeps keyboard focus in the destination application. Other environments use Qt window hints.

**Last transcript** is a separate, optional tray action for inspecting or copying the most recent result. This window never opens automatically during recording, inference, delivery, or output errors. It has no recording controls and can be closed at any time. The last result is held only in memory, even if this window is never opened.

**Text output → Type into the focused application** is the default for new configurations. Existing explicit clipboard selections are preserved: select direct typing once in Preferences and save. Text output changes apply immediately, without restarting. KDE requests keyboard-control permission through the RemoteDesktop portal. Only keyboard access is requested, without screen capture. Wait for the ready notification, then focus the destination text field. Use the capsule's Start/Stop or the global shortcut. Text is inserted after recording ends; it is not streamed while speaking.

Delivery waits for shortcut release and a brief delay. Keep the target field focused until insertion finishes. Preferences and Last transcript accept focus: close them or return to the destination field before output. If Preferences, Shortcuts, or Last transcript has focus, or keyboard permission fails, a notification reports the error and the result remains recoverable through **Last transcript**. No window opens automatically and there is no automatic clipboard fallback. A partial failure may insert part of the text; inspect the destination before retrying. Whitespace is sent as spaces and other control characters are skipped.

Clipboard output remains an explicit alternative. **Last transcript → Copy text** is also available when needed. The app requests persistent keyboard authorization when the system supports it. Approve the first request; subsequent launches reuse the saved authorization when the desktop permits it. If permission is revoked or cannot be restored, the system asks again. Older portals and desktops that decline persistence continue to ask on each launch. Unicode delivery depends on the compositor and destination application.

### Local transcript formatting

In **Preferences → Text delivery**, enable **Format transcript with Ollama** and select an installed model from **Ollama model**. Preferences discovers models at `127.0.0.1:11434` when it opens. Click **Refresh** after starting Ollama or installing a model. You can also type the model name and tag. Use a lightweight text model. Formatting is off by default.

Enable formatting only if you trust the local service on this port. It receives the transcript and formatting instructions when formatting is enabled. The app filters out cloud tags and models marked as remote by that service. To disable cloud features in Ollama itself, set [`OLLAMA_NO_CLOUD=1`](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) for the Ollama server and restart it.

Click **Edit formatting prompt…** to set your copyediting preferences. The default cleans up punctuation, capitalization, and spacing while preserving the original language, tone, facts, and meaning. The app always instructs Ollama to copyedit dictated commands and questions as text. **Restore default** or an empty editor restores the default preferences. Click **OK**, then **Save** in Preferences. Formatting changes apply to the next recording submitted for transcription.

The formatted result goes to the selected output and **Last transcript**. Paragraph breaks are available in clipboard output and Last transcript. Direct typing sends whitespace as spaces. Review important text because a model can change wording or details.

The app shows a notification and delivers the original Whisper result if Ollama is unavailable, returns an invalid result, or changes too much of the wording. Only installed local models are eligible.

## Shortcuts and Wayland

Open **Shortcuts…** from the tray menu, or **Preferences → Manage shortcuts…**. This dedicated area shows the combinations actually assigned by the desktop for three independent actions:

| Action | Initial suggestion | Behavior |
| --- | --- | --- |
| Show Dictation Controls | Ctrl+Alt+D | Show the idle or active capsule without starting capture or requesting focus |
| Start / stop dictation | Ctrl+Alt+R | Hold for the minimum press duration to start, release, then press again to stop |
| Dictation (hold or toggle) | Ctrl+Alt+Space | Existing configurable hold-to-talk or toggle behavior |

Suggestions do not override the desktop's saved assignments. **Not assigned** means the action has no active combination, even if a preferred combination exists in the application settings. Click **Configure system shortcuts…**, assign the desired combinations in the desktop editor, and apply them there. Changes are reported through the portal immediately. **Refresh assignments** queries the current assignments again. **Reconnect shortcuts** closes and recreates the shortcut session if it was interrupted; wait until recording and text delivery finish before reconnecting. Neither action requires restarting the model.

The **Dictation shortcut behavior** and **Minimum press duration** controls are in this area. Click **Apply recording behavior** to save them immediately. The minimum duration applies when starting with either recording shortcut, and early release cancels a pending start. Repeated activation events while held are ignored. The dedicated Start/Stop action always toggles, regardless of the legacy dictation shortcut behavior. Showing controls never records. Manual capsule/tray buttons bypass the minimum duration. The recording limit remains enforced.

The application uses `org.freedesktop.portal.GlobalShortcuts`, with its registered application identity, without capturing all keyboard events or requiring root. A portal version 2 implementation supports opening its editor from the application; on older implementations, use the system's shortcut settings. **Super alone is not guaranteed**: the compositor may reserve individual modifiers. The desktop makes the final assignment; do not infer it from a suggestion in the configuration file.

The capsule uses the KDE/Wayland overlay layer with keyboard interactivity disabled before it appears. It accepts pointer clicks for Start/Stop, and the destination text field keeps keyboard focus. If the layer-shell module cannot load, controls stay hidden and a notification directs you to the global shortcut or tray. Lock-screen stacking and behavior on other compositors are outside this validation.

## Privacy and limitations

- Audio stays in RAM; there is no disk history. Only the last transcript remains in memory.
- In clipboard mode, text is copied automatically and may be retained by KDE's clipboard history. Direct typing leaves the clipboard unchanged unless you click **Copy text**.
- Weights and preferences use the usual local directories; network access is needed for installation and weight downloads, not transcription.
- The graph follows audio in real time; text is produced **after** recording ends.
- Silence filtering uses energy, rather than a neural speech detector. Whisper may make mistakes or invent words in noise; review important results.
- Unavailable CUDA produces an explicit error; there is no silent switch to CPU. The first load can take time.
- Exiting during inference waits for the GPU task to finish before the process fully terminates.

## Configuration fields

| Field | Default | Values / meaning |
| --- | --- | --- |
| `model` | `large-v3` | `large-v3`, `large-v3-turbo`, `medium` |
| `device` | `cuda` | `cuda` or `cpu` |
| `language` | `en` | `en`, `pt`, `es`, `auto` |
| `shortcut` | `CTRL+ALT+space` | Initial suggestion for the legacy dictation action |
| `toggle_shortcut` | `CTRL+ALT+r` | Initial suggestion for Start/Stop |
| `controls_shortcut` | `CTRL+ALT+d` | Initial suggestion for showing the capsule |
| `mode` | `hold` | `hold` to hold; `toggle` to toggle |
| `hold_ms` | `350` | Minimum press duration, from 0 to 3000 ms |
| `max_seconds` | `300` | Recording limit, from 5 to 1800 seconds |
| `microphone` | empty string | Default device or device name |
| `prompt` | empty string | Vocabulary context for Whisper |
| `autostart` | `true` | Autostart at graphical login |
| `tray_click_action` | `preferences` | `preferences` to open preferences; `record` to start/stop recording; `transcription` to show/hide the idle capsule |
| `startup_mode` | `minimized` | `minimized` to start in the tray; `foreground` to open preferences; `transcription` to show the idle capsule |
| `output_mode` | `type` | `clipboard` to copy; `type` to insert through the keyboard portal |
| `ollama_enabled` | `false` | Format nonempty transcripts before text delivery |
| `ollama_model` | empty string | Name and tag of an installed local Ollama model |
| `ollama_prompt` | Copyediting instructions | System prompt for Ollama transcript formatting |

Preferences are stored at `$XDG_CONFIG_HOME/io.github.whisper_transcriber/settings.json` (default `~/.config/io.github.whisper_transcriber/settings.json`). The file includes your vocabulary context and formatting instructions. It is private to your user from the first write. Keep it out of bug reports. Prefer the graphical dialog. An invalid configuration prevents normal startup and displays an error.


## Remembered keyboard authorization

The application stores only the portal's private authorization token at `$XDG_STATE_HOME/io.github.whisper_transcriber/keyboard-permission.json` (normally `~/.local/state/io.github.whisper_transcriber/keyboard-permission.json`). It is separate from preferences, readable only by your user, and replaced after each successful authorization. It contains no recordings or transcripts. Do not share this file in bug reports.

To make the application ask again, close it and remove this file before relaunching. Removing the local file forgets the saved authorization; it does not revoke a session that is already running. You can also revoke access using the desktop's permission controls where available. Saving ordinary preferences does not reset keyboard authorization. Persistent access still requests only keyboard control, without screen capture or pointer control.

## Interface controls

Preferences opens at 960 × 730 with Recognition and Recording on the left and Text delivery and Startup and tray on the right. Smaller windows keep the fields scrollable and Save/Cancel visible. Login startup is a reversible checkbox. Text delivery offers direct typing and clipboard output, with guidance for the selected mode. Reopening Preferences preserves saved values, including changes awaiting restart. Opening it again while editing preserves the current draft.

Right-click the main capsule to open the same actions available from the tray. **Keep controls visible** is a checked toggle: enable it to show and pin the capsule, or disable it to hide idle controls. During recording or processing, disabling it removes the pin but keeps the activity indicator visible until the operation completes. **Hide controls** is available when idle and a tray is available. The recording action reflects readiness and changes to **Stop recording** during capture. Preferences, Shortcuts, Last transcript, and Quit are accessible from this menu. Focus behavior of the new popup still needs manual KDE/Wayland validation; return to the destination field before text delivery.

Last transcript disables **Copy text** when empty and provides a Close button. These UI changes do not change recording limits, shortcut timing, or local processing.

The **Tray icon click → Toggle dictation controls** option alternates between showing and hiding the idle capsule, including controls that are still waiting to appear. While recording or processing, it toggles the idle pin without hiding the activity indicator. Shortcut assignments and shortcut-service errors appear in the tray icon tooltip instead of occupying a context-menu row; use **Shortcuts…** to edit assignments.
