"""GlobalShortcuts portal; all D-Bus work stays on its own asyncio thread."""
import asyncio
import threading
import uuid
from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus
from PySide6.QtCore import QObject, Signal
from .core import APP_ID

DEST = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.GlobalShortcuts"


class Shortcuts(QObject):
    activated = Signal()
    deactivated = Signal()
    ready = Signal(str)
    failed = Signal(str)

    def __init__(self, trigger):
        super().__init__()
        self.trigger = trigger
        self.loop = None
        self.bus = None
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
            self.failed.emit(f"Atalho indisponível: {exc}")
        finally:
            if self.bus:
                self.bus.disconnect()
            self.loop.close()

    async def call(self, path, interface, member, signature="", body=None):
        reply = await self.bus.call(Message(destination=DEST, path=path,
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
            reply = await self.call(PATH, IFACE, member, signature, body)
            if reply.body[0] != path:
                raise RuntimeError("O portal retornou um caminho inesperado")
            code, data = await asyncio.wait_for(future, timeout=180)
            if code:
                raise RuntimeError("Configuração cancelada ou recusada pelo sistema")
            return data
        except asyncio.TimeoutError:
            await self.call(path, "org.freedesktop.portal.Request", "Close")
            raise RuntimeError("Tempo esgotado ao configurar o atalho") from None
        finally:
            self.responses.pop(path, None)

    def message(self, msg):
        if msg.message_type != MessageType.SIGNAL:
            return
        if msg.interface == "org.freedesktop.portal.Request" and msg.member == "Response":
            future = self.responses.get(msg.path)
            if future and not future.done():
                future.set_result(msg.body)
        elif msg.interface == IFACE and self.session and msg.body[0] == self.session:
            if msg.member == "Activated" and msg.body[1] == "dictate":
                self.activated.emit()
            elif msg.member == "Deactivated" and msg.body[1] == "dictate":
                self.deactivated.emit()
        elif msg.interface == "org.freedesktop.portal.Session" and msg.path == self.session and msg.member == "Closed":
            self.deactivated.emit()
            self.failed.emit("Sessão de atalhos encerrada. Reinicie o aplicativo para reconectar.")

    async def connect(self):
        self.bus = await MessageBus().connect()
        self.bus.add_message_handler(self.message)
        # Host applications must identify this D-Bus connection separately from Qt.
        registration = await self.bus.call(Message(destination=DEST, path=PATH,
            interface="org.freedesktop.host.portal.Registry", member="Register",
            signature="sa{sv}", body=[APP_ID, {}]))
        if registration.message_type == MessageType.ERROR and registration.error_name not in {
            "org.freedesktop.DBus.Error.UnknownMethod", "org.freedesktop.DBus.Error.UnknownInterface"
        }:
            raise RuntimeError(f"Não foi possível registrar o aplicativo: {registration.body}")
        reply = await self.bus.call(Message(destination="org.freedesktop.DBus",
            path="/org/freedesktop/DBus", interface="org.freedesktop.DBus", member="AddMatch",
            signature="s", body=[f"type='signal',sender='{DEST}'"]))
        if reply.message_type == MessageType.ERROR:
            raise RuntimeError("Não foi possível ouvir o portal")
        data = await self.request("CreateSession", "a{sv}", [{"session_handle_token": Variant("s", "session_" + uuid.uuid4().hex)}])
        self.session = data["session_handle"].value
        data = await self.request("BindShortcuts", "oa(sa{sv})sa{sv}", [self.session,
            [["dictate", {"description": Variant("s", "Gravar ditado com Whisper"),
                          "preferred_trigger": Variant("s", self.trigger)}]], "", {}])
        bound = data.get("shortcuts")
        if not bound or not bound.value:
            raise RuntimeError("Nenhum atalho foi autorizado")
        description = bound.value[0][1].get("trigger_description")
        self.ready.emit(description.value if description else self.trigger)

    def close(self):
        if self.loop and self.loop.is_running():
            self.loop.call_soon_threadsafe(self.loop.stop)
