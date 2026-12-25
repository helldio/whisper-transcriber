# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""GlobalShortcuts portal; all D-Bus work stays on its own asyncio thread."""
import asyncio
import threading
import uuid
from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus
from PySide6.QtCore import QObject, Signal
from .core import APP_ID
from .permissions import KeyboardPermission

DEST = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.GlobalShortcuts"


class Shortcuts(QObject):
    interface = IFACE
    failure_label = "Shortcut unavailable"
    action_activated = Signal(str)
    action_deactivated = Signal(str)
    bindings_changed = Signal(object)
    activated = Signal()
    deactivated = Signal()
    ready = Signal(str)
    failed = Signal(str)

    def __init__(self, trigger, toggle_trigger="CTRL+ALT+r", controls_trigger="CTRL+ALT+d"):
        super().__init__()
        self.trigger = trigger
        self.shortcuts = {
            "dictate": ("Dictation (hold or toggle)", trigger),
            "toggle": ("Start / stop dictation", toggle_trigger),
            "controls": ("Show Dictation Controls", controls_trigger),
        }
        self.bindings = {}
        self.pressed_actions = set()
        self.loop = None
        self.bus = None
        self.portal_owner = None
        self.session = None
        self.responses = {}
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()

    def run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self.connect())
            self.loop.run_forever()
        except Exception as exc:
            self.report_failure(exc)
        finally:
            pending = asyncio.all_tasks(self.loop)
            for task in pending:
                task.cancel()
            if pending:
                self.loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            if self.bus:
                self.bus.disconnect()
            self.loop.close()

    def report_failure(self, exc):
        self.failed.emit(f"{self.failure_label}: {exc}")

    async def call(self, path, interface, member, signature="", body=None):
        reply = await self.bus.call(Message(destination=self.portal_owner, path=path,
            interface=interface, member=member, signature=signature, body=body or []))
        if reply.message_type == MessageType.ERROR:
            raise RuntimeError(str(reply.body[0]) if reply.body else reply.error_name)
        return reply

    async def request(self, member, signature, body):
        token = "whisper_" + uuid.uuid4().hex
        sender = self.bus.unique_name[1:].replace(".", "_")
        path = f"{PATH}/request/{sender}/{token}"
        body[-1]["handle_token"] = Variant("s", token)
        future = self.loop.create_future()
        self.responses[path] = future
        try:
            reply = await self.call(PATH, self.interface, member, signature, body)
            if reply.body[0] != path:
                raise RuntimeError("The portal returned an unexpected path")
            code, data = await asyncio.wait_for(future, timeout=180)
            if code:
                raise RuntimeError("Setup was canceled or denied by the system")
            return data
        except asyncio.TimeoutError:
            await self.call(path, "org.freedesktop.portal.Request", "Close")
            raise RuntimeError("Portal setup timed out") from None
        finally:
            self.responses.pop(path, None)

    def message(self, msg):
        # D-Bus delivers directed signals even when they do not match AddMatch.
        if (msg.message_type != MessageType.SIGNAL or not self.portal_owner
                or msg.sender != self.portal_owner):
            return
        if msg.interface == "org.freedesktop.portal.Request" and msg.member == "Response":
            future = self.responses.get(msg.path)
            if future and not future.done():
                future.set_result(msg.body)
        elif (msg.interface == self.interface == IFACE and msg.path == PATH
              and self.session and msg.body and msg.body[0] == self.session):
            if msg.member == "ShortcutsChanged":
                self.publish_bindings(msg.body[1])
            elif len(msg.body) > 1 and msg.body[1] in self.shortcuts:
                action = msg.body[1]
                if msg.member == "Activated":
                    if action in self.pressed_actions:
                        return
                    self.pressed_actions.add(action)
                    self.action_activated.emit(action)
                    if action == "dictate":
                        self.activated.emit()
                elif msg.member == "Deactivated":
                    self.pressed_actions.discard(action)
                    self.action_deactivated.emit(action)
                    if action == "dictate":
                        self.deactivated.emit()
        elif (msg.interface == "org.freedesktop.portal.Session"
              and self.session and msg.path == self.session and msg.member == "Closed"):
            self.session = None
            self.session_closed()

    def session_closed(self):
        for action in tuple(self.pressed_actions):
            self.action_deactivated.emit(action)
        self.pressed_actions.clear()
        self.deactivated.emit()
        self.bindings = {}
        self.bindings_changed.emit({})
        self.failed.emit("Shortcut session closed. Open Shortcuts and use Reconnect shortcuts.")

    async def connect_bus(self):
        self.bus = await MessageBus().connect()
        self.bus.add_message_handler(self.message)
        # Host applications must identify this D-Bus connection separately from Qt.
        registration = await self.bus.call(Message(destination=DEST, path=PATH,
            interface="org.freedesktop.host.portal.Registry", member="Register",
            signature="sa{sv}", body=[APP_ID, {}]))
        if registration.message_type == MessageType.ERROR and registration.error_name not in {
            "org.freedesktop.DBus.Error.UnknownMethod", "org.freedesktop.DBus.Error.UnknownInterface"
        }:
            raise RuntimeError(f"Could not register the application: {registration.body}")
        if not registration.sender or not registration.sender.startswith(":"):
            raise RuntimeError("Could not identify the desktop portal")
        self.portal_owner = registration.sender
        reply = await self.bus.call(Message(destination="org.freedesktop.DBus",
            path="/org/freedesktop/DBus", interface="org.freedesktop.DBus", member="AddMatch",
            signature="s", body=[f"type='signal',sender='{self.portal_owner}'"]))
        if reply.message_type == MessageType.ERROR:
            raise RuntimeError("Could not listen for portal events")

    async def connect(self):
        await self.connect_bus()
        await self.bind_shortcuts()

    async def bind_shortcuts(self):
        data = await self.request("CreateSession", "a{sv}", [{"session_handle_token": Variant("s", "session_" + uuid.uuid4().hex)}])
        self.session = data["session_handle"].value
        data = await self.request("BindShortcuts", "oa(sa{sv})sa{sv}", [self.session,
            [[ident, {"description": Variant("s", description), "preferred_trigger": Variant("s", trigger)}]
             for ident, (description, trigger) in self.shortcuts.items()], "", {}])
        self.bindings = {}
        bound = data.get("shortcuts")
        self.publish_bindings(bound.value if bound else [])

    def publish_bindings(self, shortcuts):
        for ident, details in shortcuts:
            if ident in self.shortcuts:
                description = details.get("trigger_description")
                value = description.value.strip() if description else ""
                self.bindings[ident] = value if value.lower() not in {"", "none"} else "Not assigned"
        bindings = {ident: self.bindings.get(ident, "Not assigned") for ident in self.shortcuts}
        self.bindings_changed.emit(bindings)
        self.ready.emit(" · ".join(f"{self.shortcuts[ident][0]}: {value}" for ident, value in bindings.items()))

    def configure(self):
        self.submit(self.configure_shortcuts())

    def reconnect(self):
        self.submit(self.rebind())

    def submit(self, coroutine):
        if not self.loop or not self.loop.is_running():
            coroutine.close()
            raise RuntimeError("Shortcut service is disconnected. Use Reconnect shortcuts.")
        asyncio.run_coroutine_threadsafe(self.report_operation(coroutine), self.loop)

    async def report_operation(self, coroutine):
        try:
            await coroutine
        except Exception as exc:
            self.report_failure(exc)

    async def configure_shortcuts(self):
        if not self.session:
            raise RuntimeError("Shortcuts are not connected. Use Reconnect shortcuts.")
        version = await self.call(PATH, "org.freedesktop.DBus.Properties", "Get", "ss", [IFACE, "version"])
        if version.body[0].value < 2:
            raise RuntimeError("This portal cannot open its shortcut editor. Configure Whisper Transcriber in system shortcut settings.")
        await self.call(PATH, IFACE, "ConfigureShortcuts", "osa{sv}", [self.session, "", {}])

    async def rebind(self):
        self.pressed_actions.clear()
        if self.session:
            session, self.session = self.session, None
            await self.call(session, "org.freedesktop.portal.Session", "Close")
        await self.bind_shortcuts()

    async def refresh(self):
        if self.session:
            data = await self.request("ListShortcuts", "oa{sv}", [self.session, {}])
            bound = data.get("shortcuts")
            self.bindings = {}
            self.publish_bindings(bound.value if bound else [])

    async def shutdown(self):
        try:
            if self.session:
                session, self.session = self.session, None
                await self.call(session, "org.freedesktop.portal.Session", "Close")
        finally:
            self.loop.stop()

    def close(self):
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.shutdown(), self.loop)


class TextInput(Shortcuts):
    """Keyboard-only portal session; never capture the screen or clipboard."""
    interface = "org.freedesktop.portal.RemoteDesktop"
    failure_label = "Direct typing unavailable"
    completed = Signal()
    warning = Signal(str)

    def __init__(self, token_store=None):
        super().__init__("")
        self.authorized = False
        self.token_store = token_store if token_store is not None else KeyboardPermission()
        self.permission_remembered = False
        self.restore_attempted = False

    async def connect(self):
        await self.connect_bus()
        version = await self.call(PATH, "org.freedesktop.DBus.Properties", "Get", "ss",
                                  [self.interface, "version"])
        persistent = version.body[0].value >= 2
        options = {"types": Variant("u", 1)}
        if persistent:
            options["persist_mode"] = Variant("u", 2)
            try:
                token = self.token_store.take()
            except (OSError, ValueError):
                token = None
                self.warning.emit("Saved keyboard permission could not be read. Allow keyboard access again when requested.")
            if token:
                options["restore_token"] = Variant("s", token)
                self.restore_attempted = True
        data = await self.request("CreateSession", "a{sv}", [
            {"session_handle_token": Variant("s", "typing_" + uuid.uuid4().hex)}])
        self.session = data["session_handle"].value
        await self.request("SelectDevices", "oa{sv}", [self.session, options])
        data = await self.request("Start", "osa{sv}", [self.session, "", {}])
        if not data.get("devices") or not data["devices"].value & 1:
            raise RuntimeError("Keyboard permission was not granted")
        token = data.get("restore_token") if persistent else None
        if token and isinstance(token.value, str) and token.value:
            try:
                # The previous token is single-use; always save the replacement.
                self.token_store.save(token.value)
                self.permission_remembered = True
            except OSError:
                self.warning.emit("Keyboard access works, but its authorization could not be saved. The system may ask again next launch.")
        self.authorized = True
        self.ready.emit("Direct typing ready · authorization remembered" if self.permission_remembered
                        else "Direct typing ready · the system may ask again next launch")

    def report_failure(self, exc):
        # Portal errors may include the authorization request, including its token.
        self.failed.emit("Direct typing unavailable. Check desktop keyboard permissions and restart to authorize it again.")

    def session_closed(self):
        self.authorized = False
        self.failed.emit("Direct typing permission ended. Restart to authorize it again.")

    def type_text(self, text):
        if not self.authorized or not self.loop or not self.loop.is_running():
            raise RuntimeError("Direct typing is not authorized. Restart and allow keyboard access.")
        asyncio.run_coroutine_threadsafe(self.send_text(text), self.loop)

    async def send_text(self, text):
        try:
            # Drop control characters: transcripts must not submit a form or invoke shortcuts.
            for char in text:
                if not self.authorized:
                    raise RuntimeError("Keyboard permission ended")
                if not char.isprintable() and not char.isspace():
                    continue
                code = ord(" " if char.isspace() else char)
                keysym = code if code <= 0xff else 0x01000000 | code
                await self.call(PATH, self.interface, "NotifyKeyboardKeysym", "oa{sv}iu",
                                [self.session, {}, keysym, 1])
                try:
                    await asyncio.sleep(0.005)
                finally:
                    await self.call(PATH, self.interface, "NotifyKeyboardKeysym", "oa{sv}iu",
                                    [self.session, {}, keysym, 0])
            self.completed.emit()
        except Exception:
            # Do not include text or D-Bus payloads in errors or logs.
            self.failed.emit("Could not finish direct typing. Some text may already be inserted; review the target field. The full text remains in Last transcript.")
