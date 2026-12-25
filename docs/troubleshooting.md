# Troubleshooting

## GPU not detected

Run `nvidia-smi` in a normal terminal in your session. Restricted execution environments may hide NVIDIA devices even when the GPU works on the desktop. This happened during the initial project setup; a query outside the restriction detected the RTX 5090 normally.

To check the application's environment:

```sh
.venv/bin/python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

The RTX 5090 requires a Blackwell-compatible build. The installer uses PyTorch with CUDA 12.8. If CUDA remains unavailable on the desktop, check the driver and Python environment. CPU can be selected in preferences, with different performance; there is no silent fallback.

## Shortcut unavailable

Check that `xdg-desktop-portal` and your compositor's backend are running. On KDE, the installer assumes `xdg-desktop-portal-kde`. Accept the system request and open **Shortcuts…** from the tray to inspect the actual assignments. **Not assigned** means no key combination is active: use **Configure system shortcuts…** to assign one. Preferred combinations in the configuration file do not replace KDE’s saved choices. If Super alone is rejected or reserved, use a combination such as `CTRL+ALT+space`.

“An app id is required” indicates a portal identification failure. The implementation registers the D-Bus connection before making calls and depends on the installed `.desktop` entry. Run `.venv/bin/whisper-transcriber --install-desktop` if you are running a checkout without desktop integration.

If the shortcut session closes or setup times out, open **Shortcuts… → Reconnect shortcuts** after dictation finishes. **Refresh assignments** checks the current system choices. The new Start/Stop and Show Dictation Controls actions are separate from the original dictation action. Manual recording from the tray remains available when a shortcut is not assigned.

## No microphone audio or capture failures

Check the default device and levels in KDE's audio panel. Select another microphone in preferences and restart. An audio loss message indicates capture overflow; output may contain gaps. Disconnecting the source during capture may end the recording.

A test that hangs while importing sounddevice in a restricted environment may be waiting for the audio backend. Validate in a terminal in the real session; `core.py` tests can run independently without audio.

## Text not copied

Install `wl-clipboard` and check that `wl-copy` is in the application's PATH. When copying fails, the text remains available in “Last transcript”. There is no automatic key injection: use the target application's paste command.

## Unexpected capsule placement

Wayland allows the compositor to decide placement and stacking. Qt flags do not guarantee an overlay or exact position. A KDE window rule may help. The implemented transparency does not provide background blur.

## Model loading is slow or fails

The first load downloads large weights. Check the connection and available space in the user's cache. Errors appear in a notification and the transcript window. To observe startup messages, open the application from a terminal:

```sh
.venv/bin/whisper-transcriber
```

Operational logs record state and errors, not normal transcript text. Before sharing logs, check whether error messages contain paths or other local information.


## Dictation controls take keyboard focus

On KDE/Wayland the capsule prepares a temporary, process-scoped KWin focus guard before showing. Clicking Start/Stop restores the immediately preceding active window. An error from this integration leaves the capsule hidden; use the global shortcut or tray, and verify that `qdbus6` and the KDE session bus are available. Preferences, Shortcuts, and Last transcript are ordinary dialogs: return to the target text field before dictating. The app refuses to type into its own focused windows and retains the last result for recovery.


## Keyboard permission appears at every launch

The first launch after updating to persistent authorization still needs approval. The app requests that the desktop remember keyboard access and saves its returned authorization privately. A desktop may decline persistence or ask again after revocation, an expired token, a backend change, or an unsuccessful restore. Check for a notification saying authorization could not be read or saved. Ensure the application's state directory is writable by your user. Do not attach `keyboard-permission.json` to bug reports. Older RemoteDesktop portals use a temporary session and cannot remember this permission through this mechanism.
