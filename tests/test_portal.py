# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from dbus_next import MessageType, Variant
from whisper_transcriber.portal import Shortcuts, IFACE, PATH


class PortalTests(unittest.IsolatedAsyncioTestCase):
    async def test_host_identity_is_registered_before_using_portals(self):
        events = []
        bus = SimpleNamespace(add_message_handler=lambda callback: None)

        async def call(message):
            events.append(message.member)
            if message.member == 'CreateSession':
                self.assertEqual(message.destination, ':1.9')
            if message.member == 'AddMatch':
                self.assertIn("sender=':1.9'", message.body[0])
            return SimpleNamespace(message_type=MessageType.METHOD_RETURN, sender=':1.9')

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
        self.assertEqual(portal.portal_owner, ':1.9')
        await portal.call(PATH, IFACE, 'CreateSession')
        self.assertEqual(events[-1], 'CreateSession')

    async def test_response_arriving_before_method_reply_is_not_lost(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.loop = asyncio.get_running_loop()
        portal.bus = SimpleNamespace(unique_name=':1.42')
        portal.portal_owner = ':1.9'

        async def call(path, interface, member, signature='', body=None):
            token = body[-1]['handle_token'].value
            response_path = f'/org/freedesktop/portal/desktop/request/1_42/{token}'
            portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, sender=':1.8',
                interface='org.freedesktop.portal.Request', member='Response',
                path=response_path, body=[1, {}]))
            self.assertFalse(portal.responses[response_path].done())
            portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, sender=':1.9',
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
        portal.portal_owner = ':1.9'
        for sender, path in [(':1.8', PATH), (None, PATH), (':1.9', '/other')]:
            portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, interface=IFACE,
                sender=sender, member='Activated', path=path, body=['/ours', 'dictate', 0, {}]))
        for session, shortcut in [('/other', 'dictate'), ('/ours', 'other'), ('/ours', 'dictate')]:
            portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, interface=IFACE,
                sender=':1.9', member='Activated', path=PATH, body=[session, shortcut, 0, {}]))
        self.assertEqual(events, ['pressed'])


class TextInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_keyboard_only_authorization_precedes_ready(self):
        from whisper_transcriber.portal import TextInput
        portal = TextInput()
        portal.connect_bus = AsyncMock()
        portal.call = AsyncMock(return_value=SimpleNamespace(body=[Variant("u", 2)]))
        portal.token_store = Mock()
        portal.token_store.take.return_value = None
        portal.request = AsyncMock(side_effect=[
            {'session_handle': Variant('o', '/typing')}, {}, {'devices': Variant('u', 1)},
        ])
        await portal.connect()
        self.assertTrue(portal.authorized)
        calls = portal.request.call_args_list
        self.assertEqual([call.args[0] for call in calls], ['CreateSession', 'SelectDevices', 'Start'])
        self.assertEqual(calls[1].args[2][1]['types'].value, 1)

    async def test_denied_keyboard_is_not_authorized(self):
        from whisper_transcriber.portal import TextInput
        portal = TextInput()
        portal.connect_bus = AsyncMock()
        portal.call = AsyncMock(return_value=SimpleNamespace(body=[Variant("u", 2)]))
        portal.token_store = Mock()
        portal.token_store.take.return_value = None
        portal.request = AsyncMock(side_effect=[
            {'session_handle': Variant('o', '/typing')}, {}, {'devices': Variant('u', 2)},
        ])
        with self.assertRaises(RuntimeError):
            await portal.connect()
        self.assertFalse(portal.authorized)

    async def test_unicode_press_release_and_no_control_actions(self):
        from whisper_transcriber.portal import TextInput
        portal = TextInput()
        portal.session = '/typing'
        portal.authorized = True
        portal.call = AsyncMock()
        completed = []
        portal.completed.connect(lambda: completed.append(True))
        await portal.send_text('Aé中\n\t\x1b')
        events = [call.args[-1][2:] for call in portal.call.call_args_list]
        self.assertEqual(events, [[65, 1], [65, 0], [233, 1], [233, 0],
                                  [0x01004e2d, 1], [0x01004e2d, 0],
                                  [32, 1], [32, 0], [32, 1], [32, 0]])
        self.assertEqual(completed, [True])

    async def test_revoked_session_rejects_output(self):
        from whisper_transcriber.portal import TextInput
        portal = TextInput()
        portal.session = '/typing'
        portal.authorized = True
        portal.portal_owner = ':1.9'
        portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, sender=':1.8',
            interface='org.freedesktop.portal.Session', member='Closed',
            path='/typing', body=[]))
        self.assertTrue(portal.authorized)
        portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, sender=':1.9',
            interface='org.freedesktop.portal.Session', member='Closed',
            path='/typing', body=[]))
        self.assertFalse(portal.authorized)
        with self.assertRaises(RuntimeError):
            portal.type_text('Synthetic example')

    async def test_typing_failure_is_reported_without_text(self):
        from whisper_transcriber.portal import TextInput
        portal = TextInput()
        portal.authorized = True
        portal.call = AsyncMock(side_effect=RuntimeError('Synthetic private text'))
        errors = []
        portal.failed.connect(errors.append)
        await portal.send_text('Synthetic example')
        self.assertEqual(len(errors), 1)
        self.assertNotIn('Synthetic private text', errors[0])

    async def test_authorization_error_does_not_echo_request_details(self):
        from whisper_transcriber.portal import TextInput
        portal = TextInput()
        errors = []
        portal.failed.connect(errors.append)
        await portal.report_operation(AsyncMock(side_effect=RuntimeError('synthetic-token'))())
        self.assertEqual(len(errors), 1)
        self.assertNotIn('synthetic-token', errors[0])
        self.assertIn('keyboard permissions', errors[0])

class ShortcutActionsTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_three_actions_are_bound_and_actual_assignments_reported(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.request = AsyncMock(side_effect=[
            {'session_handle': Variant('s', '/ours')},
            {'shortcuts': Variant('a(sa{sv})', [
                ['dictate', {'trigger_description': Variant('s', '')}],
                ['toggle', {'trigger_description': Variant('s', 'Ctrl+Alt+R')}],
                ['controls', {}]])},
        ])
        reported = []
        portal.bindings_changed.connect(reported.append)
        await portal.bind_shortcuts()
        actions = portal.request.call_args_list[1].args[2][1]
        self.assertEqual([action[0] for action in actions], ['dictate', 'toggle', 'controls'])
        self.assertEqual(reported[-1], {'dictate': 'Not assigned', 'toggle': 'Ctrl+Alt+R', 'controls': 'Not assigned'})

    async def test_action_routing_autorepeat_and_changed_assignments(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.session = '/ours'
        activated, deactivated, assignments = [], [], []
        portal.action_activated.connect(activated.append)
        portal.action_deactivated.connect(deactivated.append)
        portal.bindings_changed.connect(assignments.append)
        portal.portal_owner = ':1.9'
        def send(member, body):
            portal.message(SimpleNamespace(message_type=MessageType.SIGNAL, interface=IFACE,
                sender=':1.9', member=member, path=PATH, body=body))
        for action in ('controls', 'toggle', 'dictate'):
            for _ in range(2):
                send('Activated', ['/ours', action, 0, {}])
            send('Deactivated', ['/ours', action, 0, {}])
        send('Activated', ['/other', 'toggle', 0, {}])
        send('Activated', ['/ours', 'unknown', 0, {}])
        self.assertEqual(activated, ['controls', 'toggle', 'dictate'])
        self.assertEqual(deactivated, activated)
        send('ShortcutsChanged', ['/ours', [['toggle', {'trigger_description': Variant('s', 'Meta+R')}]]])
        self.assertEqual(assignments[-1]['toggle'], 'Meta+R')

    async def test_system_editor_uses_portal_version_two(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.session = '/ours'
        portal.call = AsyncMock(side_effect=[SimpleNamespace(body=[Variant('u', 2)]), SimpleNamespace(body=[])])
        await portal.configure_shortcuts()
        self.assertEqual(portal.call.call_args.args[2:], ('ConfigureShortcuts', 'osa{sv}', ['/ours', '', {}]))

    async def test_version_one_reports_how_to_configure_without_rebinding(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.session = '/ours'
        portal.call = AsyncMock(return_value=SimpleNamespace(body=[Variant('u', 1)]))
        with self.assertRaisesRegex(RuntimeError, 'system shortcut settings'):
            await portal.configure_shortcuts()
        self.assertEqual(portal.call.await_count, 1)

    async def test_reconnect_closes_previous_session_before_binding(self):
        portal = Shortcuts('CTRL+ALT+space')
        portal.session = '/ours'
        portal.pressed_actions.add('toggle')
        order = []
        async def close(*args):
            self.assertIsNone(portal.session)
            order.append('close')
        async def bind():
            order.append('bind')
        portal.call = close
        portal.bind_shortcuts = bind
        await portal.rebind()
        self.assertEqual(order, ['close', 'bind'])
        self.assertFalse(portal.pressed_actions)
