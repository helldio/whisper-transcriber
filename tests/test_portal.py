import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from dbus_next import MessageType, Variant
from whisper_transcriber.portal import Shortcuts, IFACE


class PortalTests(unittest.IsolatedAsyncioTestCase):
    async def test_host_identity_is_registered_before_using_portals(self):
        events = []
        bus = SimpleNamespace(add_message_handler=lambda callback: None)

        async def call(message):
            events.append(message.member)
            return SimpleNamespace(message_type=MessageType.METHOD_RETURN)

        async def request(member, signature, body):
            events.append(member)
            if member == 'CreateSession':
                return {'session_handle': Variant('s', '/ours')}
            return {'shortcuts': Variant('a(sa{sv})', [['dictate', {}]])}

        bus.call = call
        portal = Shortcuts('CTRL+ALT+space')
        portal.request = request
        with patch('whisper_transcriber.portal.MessageBus') as factory:
            factory.return_value.connect = AsyncMock(return_value=bus)
            await portal.connect()
        self.assertEqual(events, ['Register', 'AddMatch', 'CreateSession', 'BindShortcuts'])

    async def test_response_arriving_before_method_reply_is_not_lost(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.loop = asyncio.get_running_loop()
        portal.bus = SimpleNamespace(unique_name=':1.42')

        async def call(path, interface, member, signature='', body=None):
            token = body[-1]['handle_token'].value
            response_path = f'/org/freedesktop/portal/desktop/request/1_42/{token}'
            portal.message(SimpleNamespace(message_type=MessageType.SIGNAL,
                interface='org.freedesktop.portal.Request', member='Response',
                path=response_path, body=[0, {'session_handle': Variant('s', '/session')}]))
            return SimpleNamespace(body=[response_path])

        portal.call = call
        result = await portal.request('CreateSession', 'a{sv}', [{}])
        self.assertEqual(result['session_handle'].value, '/session')
        self.assertFalse(portal.responses)

    async def test_signals_only_apply_to_our_session_and_shortcut(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.session = '/ours'
        events = []
        portal.activated.connect(lambda: events.append('pressed'))
        for session, shortcut in [('/other', 'dictate'), ('/ours', 'other'), ('/ours', 'dictate')]:
            portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, interface=IFACE,
                member='Activated', path='/portal', body=[session, shortcut, 0, {}]))
        self.assertEqual(events, ['pressed'])
