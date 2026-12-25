# Validation — November 11, 2026

## Initial validation

- RTX 5090 detected: 32,607 MiB, driver 620.70.06.
- PyTorch 2.11.0+cu128, CUDA 12.8: GPU kernel executed successfully.
- Whisper large-v3 downloaded and loaded on the GPU.
- Integration test with synthetic Portuguese speech (espeak-ng), including resampling from 48 kHz to 16 kHz: passed.
- Output, translated from Portuguese: “This is a test of speech transcription in Portuguese.”
- 13 automated tests passed: settings, trigger, bounded capture, microphone failures, application registration, and portal events.
- Interface rendered and inspected: capsule.png and preferences.png.
- Application menu and autostart entries installed.
- Application started; log confirmed the model was ready.

Shortcut confirmation through the KDE dialog and a physical press/release test with the user's microphone still need to be performed. Super alone depends on compositor acceptance. The synthetic speech test does not measure accuracy on real speech.

## Reproduction

Run the tests and synthetic check as described in [Development](development.md). The record above describes the initial validation on this computer; it does not guarantee compatibility with all compositors or microphones. The current smoke test uses English speech.

## Pending manual checks

1. Confirm the shortcut in the portal and check its description in the tray menu.
2. Check that a press shorter than the threshold does not open the microphone.
3. Hold the shortcut, speak, and confirm that the graph follows the voice without taking focus.
4. Release, wait for processing, and paste the result into another application.
5. Test toggle mode and automatic stopping at the duration limit.
6. Test a new graphical login and disabling autostart in preferences.
7. Check capsule placement and visibility in the compositor being used.

## English migration — November 11, 2026

- Translated the interface, notifications, errors, command-line help, installer, desktop entry description, package metadata, documentation, and agent guidelines to English.
- Renamed documentation files to English and updated internal links.
- New configurations default to English speech recognition; saved language preferences remain unchanged, including Portuguese.
- 15 automated tests passed, including coverage of the English default and preservation of a saved language.
- Python compilation, installer shell syntax, and `git diff --check` passed.
- Synthetic English GPU test passed on the RTX 5090 with large-v3. Output: “This is a test of English speech transcription.” Audio was generated in memory; no microphone was used.
- Regenerated and visually inspected `artifacts/capsule.png` and `artifacts/preferences.png` using preview mode with offscreen rendering. Text fits the rendered layout. This does not validate focus, placement, or stacking in KDE.
- The restricted environment hid CUDA and blocked audio backend initialization. Tests, device enumeration for preview, and GPU inference succeeded when run outside that restriction.
- Existing desktop entries were not rewritten during validation. Run `--install-desktop` to refresh their description; the installer also does this.
- The manual compositor and shortcut checks listed above remain pending.

## Configurable tray click — November 11, 2026

- Added a persisted tray primary-click action, defaulting to preferences for new and existing configurations. The recording option starts/stops manual capture and applies immediately on save.
- 21 automated tests passed, including tray routing, start/stop, readiness/busy/preview guards, immediate application, configuration compatibility, and persistence.
- Python compilation, installer shell syntax, and `git diff --check` passed.
- Rendered the preview and visually inspected the updated `artifacts/preferences.png`; the new control and explanatory text fit. Audio-device enumeration required running outside the restricted environment. No microphone recording or GPU inference was performed.
- Physical tray clicks and context-menu access in KDE remain to be validated manually.

## Configurable startup mode — November 11, 2026

- Added **On startup** with minimized-to-tray and foreground-preferences options, persisted as `startup_mode`. Existing configurations default to minimized. Minimized startup suppresses loading and ready indicators; errors and recording indicators remain available.
- Without a system tray, preferences and the transcript window open in either mode. Preview still displays the interface.
- 22 automated tests passed, including both startup modes with and without a tray, model-ready visibility, configuration compatibility, validation, and persistence.
- Python compilation, installer shell syntax, and `git diff --check` passed.
- Regenerated and visually inspected `artifacts/preferences.png` in preview mode. The startup control and text fit. Tests and preview required running outside the restriction blocking audio-backend initialization. No microphone recording or GPU inference was performed.
- Foreground focus, tray behavior, and startup at login still require manual KDE validation.

## Main window and direct typing — November 11, 2026

- Added a main transcription window with status, guarded Start/Stop, copy, and preferences. Recording and processing keep it visible, reject close/minimize requests, and request stay-on-top without activation. Completion leaves it open.
- Added idle transcription-window choices for startup and tray click, plus an always-available tray menu action. Opening the window does not start capture.
- Added persisted `output_mode` (`clipboard` by default, or `type`). Direct typing requests only keyboard permission through RemoteDesktop, sends Unicode keysyms on a separate portal thread, waits for shortcut release, and keeps inference/start guarded until insertion completes. Failures retain text in the window without an automatic clipboard fallback.
- 36 automated tests passed, including startup visibility, idle opening, close/minimize protection, output routing, own-window focus refusal, shortcut-release waiting, keyboard-only authorization, permission denial/revocation, Unicode events, and errors without transcript data.
- Python compilation, installer shell syntax, and `git diff --check` passed.
- Rendered preview mode offscreen and visually inspected `artifacts/preferences.png` and `artifacts/transcription.png`. Preferences now scroll on shorter displays. Audio-source enumeration and the final test run required execution outside the restriction blocking audio-backend initialization. No microphone recording, real keyboard injection, or GPU inference was performed.
- Pending manual KDE validation: keep-above and focus behavior while switching applications; Start/Stop with real capture; idle startup at login; keyboard permission grant/deny/revoke; direct typing of accented and non-Latin text in target applications; clipboard remaining unchanged in typing mode. Qt offscreen tests and simulated D-Bus responses do not establish compositor support.

## Real KDE/Wayland validation and keep-above fix — November 11, 2026

- Ran dedicated temporary sender and receiver applications in the actual KDE Wayland session, outside the restricted execution environment, as the ordinary user (UID 1000). No root access, administrative authentication, microphone capture, or GPU inference was needed.
- The RemoteDesktop portal granted keyboard-only access. Direct insertion into the separate focused receiver matched the complete 31-character synthetic test phrase, including accented Latin and Chinese characters. The sender had no focus during insertion.
- The initial real test exposed a failure hidden by offscreen tests: KWin ignored Qt's keep-above hint (`keepAbove=false`), leaving the target above the transcription window.
- Added a runtime KWin integration scoped to this process and each Whisper window, using `qdbus6` on a worker. Scripts are reused across recordings, watch window title changes, and unload on normal exit. No global KDE preferences, packaged scripts, or persistent window rules were changed. Other environments retain the Qt fallback.
- After the fix, KWin reported the main window's `keepAbove=true` and a position above the active receiver in its actual stacking order; the capsule also had `keepAbove=true`. Returning to idle cleared the main window's keep-above state. A separate transition check confirmed the receiver retained focus when processing finished without a manual window interaction.
- Real close and minimize attempts during the active state left the main window visible and restored. Temporary validation windows were closed after testing.
- 40 automated tests passed. Added tests for process/title scoping, script reuse across recordings, unloading only the application's own script, and failure reporting. Python compilation, installer shell syntax, and `git diff --check` passed.
- These checks establish behavior on this KDE session with dedicated Qt windows. They do not establish stacking over fullscreen applications, lock screens, virtual desktop transitions, every target application, or other compositors. Permission denial/revocation remains covered by simulated portal tests rather than a real revocation exercise. Clipboard preservation was not measured in this session. Real microphone and physical shortcut checks remain pending.
- An additional full rerun after the final focus refinement waited for another keyboard authorization and timed out before input. The earlier real insertion results and the final overlay-only focus/idle transition check are the evidence reported above; the timed-out repeat is not counted as a pass.


## Dictation capsule correction — 2026-11-11

- Supersedes the main-window interaction described above: Start/Stop now lives inside the 328 × 88 capsule. Its button has no keyboard focus and the capsule keeps its non-activating window flags. Active close/minimize protection now belongs to the capsule.
- The separate Last transcript window is read-only, has no recording controls, and opens only through its explicit tray action. Normal results and output failures retain text in memory without opening it.
- New configurations default to direct keyboard output. Existing explicit clipboard choices remain preserved; changing Text output applies immediately on save, starting the keyboard portal when needed.
- Updated interface preview was rendered with the application's preview controller, without microphone capture or model loading, and visually inspected. The Stop button, waveform, and elapsed time fit inside the original capsule dimensions.
- 44 automated tests passed, including capsule lifecycle and focus flags, optional transcript visibility, direct-output routing, and applying output preferences immediately. Source compilation, installer shell syntax, and whitespace checks passed.
- The restricted environment stalled during audio enumeration/import; checks completed with access to the local session. This revision's visual check used offscreen rendering. Real KDE mouse-click focus retention and target-application delivery have not been revalidated after moving the button; earlier portal/stacking evidence above applies to the previous UI revision.

## Capsule focus and separate global shortcuts — 2026-11-11

- The user reported that the capsule stole focus. Qt's non-focus flags alone were insufficient. The KWin helper now installs its process/caption-scoped activation guard before the capsule is mapped, remembers the previously active window, and restores it if the capsule activates. A failed helper setup leaves controls hidden with a notification. No persistent focus policy or window rule was changed.
- A real KDE/Wayland test granted temporary keyboard and pointer access to a disposable test client. It moved the pointer to the actual capsule button and clicked twice. Both Start and Stop callbacks fired; KWin reported the dedicated receiver active and the capsule inactive and above it after each click. The sender's Qt focusWindow was empty. Direct typing then delivered the complete 31-character synthetic phrase, including accented Latin and Chinese characters, with an exact match in the still-focused receiver. No microphone, model, or personal transcript was used. The shipping application still requests keyboard-only permission; pointer access was limited to this test client.
- Inspection of KDE's effective app-specific assignment showed the legacy `dictate` action disabled (`none`) despite its preferred trigger. Preferred triggers are now never displayed as confirmed assignments. Added independent `controls` and `toggle` actions, a dedicated Shortcuts area, the portal's ConfigureShortcuts editor, ListShortcuts refresh, ShortcutsChanged updates, and explicit session reconnection. Shortcut and minimum-press behavior changes apply immediately.
- The actual portal reported `controls=Ctrl+Alt+D`, `toggle=Ctrl+Alt+R`, and the preserved legacy action as Not assigned. System action invocation delivered both new action IDs. A separate real keyboard test used the keyboard portal to send Ctrl+Alt+D once and Ctrl+Alt+R twice while a disposable receiver had focus. All six expected Activated/Deactivated events arrived in order through GlobalShortcuts. These were injected keyboard events through the compositor, not physical key presses, and did not record audio.
- 56 automated tests passed, covering independent actions, minimum duration, early release, repeated activation suppression, changed and missing assignments, editor version compatibility, reconnection order, mapping only after focus protection, cancellation of pending mapping, and explicit Quit during active-state close protection. Source compilation, installer shell syntax, and `git diff --check` passed.
- Regenerated and visually inspected Preferences and Shortcuts previews. The Qt preview does not record audio or load the model. Checks that initialize the audio backend needed access to the local session.
- Remaining limits: no real microphone/inference exercise was performed for this UI/portal change. Fullscreen applications, lock screens, other compositors, and every destination app remain unvalidated. KDE's legacy unassigned shortcut is preserved and can be assigned through the new system editor.

## Draggable Dictation Controls — 2026-11-11

- Left-dragging the capsule's status/waveform area requests a native compositor move with QWindow.startSystemMove. Start/Stop retains its own click target and focus policy. Initial placement is requested once per run, so later status updates and shows do not explicitly recenter a moved capsule.
- 57 automated tests passed, including a background-drag/button interaction check. Source compilation, installer shell syntax, and `git diff --check` passed.
- In the actual KDE/Wayland session, a temporary keyboard/pointer portal test positioned the pointer over the capsule background, held the left button, moved, and released. KWin reported the capsule moving 100 logical pixels right and 40 up, remaining above the dedicated receiver while the receiver retained focus. Subsequent Start and Stop clicks worked at the new position; the full 31-character synthetic phrase was then inserted into the still-focused receiver with an exact match. No microphone or inference was used. An earlier uncalibrated pointer attempt did not establish a drag and is not counted as a pass.
- Other compositors, fullscreen applications, cross-monitor movement, and position persistence across application restarts remain unvalidated. Placement continues to be controlled by the compositor.

## Persistent keyboard authorization — 2026-11-12

- TextInput now checks RemoteDesktop's interface version. Version 2+ requests keyboard-only access with `persist_mode=2`, consumes a saved single-use restore token before restoring, and atomically stores the replacement returned after keyboard authorization. The state file is separate from settings, created with mode 0600 in an application directory created with mode 0700. Empty or relative XDG_STATE_HOME values use the standard home state directory. Tokens are not logged, included in notifications, or stored in the repository.
- Older portals retain temporary keyboard authorization. Invalid local state is discarded, storage failures produce generic notifications without disabling otherwise authorized typing, and absent replacement tokens leave no consumed token to reuse. Denial does not authorize typing or trigger an application retry loop. Desktop revocation or an unrestorable token can cause a normal system confirmation again.
- The actual KDE RemoteDesktop portal reported version 2. Ran two separate temporary test processes with the application's registered identity and normal private state store. The first requested keyboard access and saved a persistent authorization after approval (10.219 seconds). After closing that session and exiting the process, the second restored authorization and stored its replacement in 0.033 seconds without a new confirmation. Both reported keyboard authorization; no audio, model, pointer access, or keyboard injection was used. Only booleans and elapsed time were printed, never the tokens.
- 66 automated tests passed, including private atomic storage, one-time token consumption, two-launch renewal, older portal compatibility, denied access, corrupt state, missing replacement tokens, and sanitized storage warnings. Source compilation, installer shell syntax, and whitespace checks passed.
- No session logout/reboot or real system-level revocation was exercised. These results establish restoration across process launches in this KDE session, not an unconditional guarantee across desktop upgrades, permission revocation, or other portal backends.

## 2026-11-13 — Interface usability revision

- 71 unittest checks passed, including reversible pinning, active-operation hide guards, no-tray accessibility, context-menu dispatch without recording, empty transcript copy, and preference save/layout checks.
- Python compilation, installer shell syntax, and `git diff --check` passed.
- Inspected the preview controller with Qt offscreen at 960 × 680 and 720 × 480. All preference fields fit without vertical scrolling at the default size; smaller windows scroll with Save/Cancel visible. Inspected the shared context menu as well.
- Preview artifacts: `artifacts/preferences-ux.png` and `artifacts/context-menu.png`. Audio device enumeration stalled in this environment; visual inspection substituted an empty device list. No microphone capture or model loading occurred.
- This is offscreen visual and automated validation, not compositor validation. The new popup's real KDE/Wayland focus, placement, and keyboard navigation remain to be checked manually. No GPU test was run because inference did not change.

### Tray toggle and compact menu follow-up

- Tray click now toggles idle control visibility (including pending display), while active-operation indicators remain protected. The option is labeled “Toggle dictation controls”.
- Shortcut assignments, waiting status, and errors moved from a disabled menu row to the tray tooltip. Assignments use separate lines.
- All 74 tests passed; compilation, installer syntax, and diff whitespace checks passed. Updated offscreen preview artifacts and inspected the compact context menu. Real desktop tooltip rendering and popup focus remain manual validation items.

## Native KDE/Wayland overlay — 2026-11-24

- Tested on KDE/Wayland with KWin 6.8.2, LayerShellQt 6.8.2, and PySide6 6.12.0. The Wayland trace showed the capsule using the overlay layer with keyboard interactivity disabled on both shows. KWin reported the capsule stacked above a fullscreen Qt text field and inactive on both shows. The field kept keyboard focus through the overlay's display, position update, hide, and reappearance.
- A position update reached KWin and was reused when the capsule reappeared. Automated tests cover drag-release handling, the Start/Stop button's focus policy, non-activating display, and hiding the capsule when the overlay module is unavailable.
- All 73 automated tests passed. Source compilation, installer shell syntax, and diff whitespace checks passed. The capsule was also rendered and visually inspected through `--preview` offscreen. The compositor test used synthetic UI states. It did not use a microphone, physical hotkey, or real dictation. Other compositors and lock screens were outside this check.

## Local Ollama formatting — 2026-11-24

- Verified with an already installed 4.5B Qwen model on the local Ollama server. Synthetic Portuguese and English inputs kept their language and details while gaining punctuation and capitalization.
- Ran the GPU smoke flow with formatting enabled. Whisper large-v3 transcribed synthetic English speech on the RTX 5090, and the formatted result returned through the normal result signal without a fallback warning.
- All 78 automated tests passed, covering preference persistence, local-model selection, invalid formatting output, and original-text fallback. Source compilation, installer shell syntax, and diff whitespace checks passed.

## Ollama preferences — 2026-11-29

- All 81 automated tests passed with Qt offscreen and audio-device discovery stubbed. Tests covered editable model selection, an unavailable server, custom system prompts, resetting the prompt, and preference persistence.
- Inspected the Preferences and Formatting prompt windows in `--preview` with simulated model discovery. Source compilation, installer shell syntax, and diff whitespace checks passed.
- The execution sandbox blocked connections to the local Ollama socket. Live model discovery and formatting with the revised default prompt remain unverified.

## Copyediting task and response validation — 2026-11-29

- All 83 automated tests passed with Qt offscreen and audio-device discovery stubbed. Mocked Ollama replies covered dictated commands, normal corrections, malformed or incomplete results, and the original-text fallback through the inference worker.
- The execution sandbox blocked connections to the local Ollama socket. Model behavior with the revised instructions and schema remains unverified.
- Inspected the enabled controls in the offscreen `--preview` window with audio enumeration stubbed. This round exercised no microphone capture or physical text insertion into a focused Wayland application.

## Parakeet Ultra feasibility test — 2026-12-05

- Tested the standalone Moondream Photon 2.6.1 client with `moondream/parakeet-ultra` on the GeForce RTX 5090 using the project's Python 3.12.16 and PyTorch 2.11.0+cu128. Photon dependencies and downloaded weights were isolated in a temporary environment. CUDA was accessible outside the execution sandbox. Neither application inference nor preferences were changed.
- The model loaded successfully in 34.3 seconds with the initial download and in 3.6 seconds with cached weights and `HF_HUB_OFFLINE=1`. The process used approximately 2.4–2.6 GiB of GPU memory during the first run, while the existing application remained running. Both raw mono float32 PCM at 48 kHz and in-memory WAV bytes worked. No microphone or external transcription service was used.
- Compared the same four Brazilian Portuguese synthetic utterances (eSpeak NG, 9.7–50.1 seconds) with Parakeet Ultra using automatic language recognition and Whisper large-v3 using Portuguese, CUDA FP16, beam size 5, temperature zero, and no previous-text context. The word error rate ignores punctuation and case but counts spelling, accents, and number-format differences. The aggregate was 17/150 words (11.3%) for Ultra and 4/150 (2.7%) for Whisper. The three short utterances had 14/55 and 3/55 errors respectively; the long sample had 3/95 and 1/95 errors. Ultra returned the final sentence of the long sample in full.
- Comparison-run inference times in sample order (9.7 s, 10.6 s, 10.3 s, 50.1 s) were 3.477, 0.083, 0.115, and 2.943 s for Ultra; 0.975, 0.449, 0.407, and 1.991 s for Whisper. Ultra's first run in a fresh process included initialization overhead, and its 50-second latency varied between 0.361 and 2.943 s across processes. Repeated identical audio can benefit from caching and is excluded from the comparison figures. These are individual measurements with other GPU workloads present, not a controlled performance benchmark.
- This establishes standalone local compatibility, including audio longer than 30 seconds. The small synthetic sample does not establish accuracy on natural speech, and the application-level integration and full recording limit have not been tested.

## Privacy and publication review — 2026-12-24

- The original 83 tests passed. All 88 passed after adding checks for private preference creation, cleanup after a failed write, invalid configuration directories, and error redaction. The portal tests also verify sender and object path checks. Source compilation, installer shell syntax and Git whitespace checks passed.
- In the running KDE session, GlobalShortcuts and RemoteDesktop both reported version 2. The registration sender matched subsequent replies. A shortcut session opened and closed without binding any actions. No keyboard permission was requested and no keystrokes were sent.
- Whisper large-v3 passed the English synthetic speech test on an RTX 5090 with PyTorch 2.11.0+cu128. The cached model matched the digest in Whisper's model list. No microphone was used. Inspected the offscreen preview with simulated device and model discovery. Physical shortcut presses, focus changes and direct insertion were outside this check.
- The existing environment passed `uv pip check`. Compared the 52 third-party distributions against PyPI advisory records using the upstream version for the CUDA wheel. Findings concerned filelock 4.2.4, setuptools 78.1.0 and PyTorch 2.11.0. The application uses Qt for its instance lock and does not directly invoke setuptools package downloads or `torch.jit.script`.
- In a disposable Python 3.12 environment, the revised installer prerequisites resolved to filelock 4.7.0 and setuptools 81.0.0. A CUDA 12.8 dry run selected PyTorch 2.11.0+cu128. The isolated editable build succeeded. This check did not reinstall the GPU stack or change desktop entries. Existing environments retain their installed packages until updated.
- The installer minimums address the [filelock advisories](https://pypi.org/pypi/filelock/4.2.4/json) and [setuptools package download advisory](https://github.com/advisories/GHSA-5rjg-fvgr-3xxf). PyTorch 2.11 requires runtime setuptools below 82, which still has advisories for [macOS source packaging](https://github.com/advisories/GHSA-h35f-9h28-mq5c) and [legacy Windows installation](https://github.com/advisories/GHSA-xmj3-9gf7-h52w). The isolated build uses setuptools 84.1 or later. The [PyTorch JIT advisory](https://github.com/advisories/GHSA-rrmf-rvhw-rf47) lists a fix in 2.13.0, outside the tested CUDA 12.8 wheel series. The app accepts only the built-in Whisper model choices. Reassess these findings before adding support for custom checkpoints or user-supplied code.
