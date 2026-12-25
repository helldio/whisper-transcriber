# SPDX-FileCopyrightText: 2026 helldio
# SPDX-License-Identifier: GPL-3.0-only

"""Authorization persistence with synthetic tokens and isolated state files."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from dbus_next import Variant
from whisper_transcriber.permissions import KeyboardPermission
from whisper_transcriber.portal import TextInput


class KeyboardPermissionTests(unittest.TestCase):
    def test_empty_or_relative_state_home_does_not_store_tokens_in_working_directory(self):
        for state in ('', 'relative-state'):
            with self.subTest(state=state), patch.dict('os.environ', {'XDG_STATE_HOME': state}):
                self.assertEqual(KeyboardPermission().path.parent.parent, Path.home() / '.local/state')

    def test_private_file_replacement_and_single_use(self):
        with tempfile.TemporaryDirectory() as directory:
            store = KeyboardPermission(Path(directory) / 'state' / 'permission.json')
            self.assertIsNone(store.take())
            store.save('synthetic-old')
            store.save('synthetic-new')
            self.assertEqual(store.path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(store.path.parent.stat().st_mode & 0o777, 0o700)
            self.assertEqual(list(store.path.parent.iterdir()), [store.path])
            self.assertEqual(store.take(), 'synthetic-new')
            self.assertIsNone(store.take())

    def test_corrupted_state_is_discarded_without_exposing_content(self):
        with tempfile.TemporaryDirectory() as directory:
            store = KeyboardPermission(Path(directory) / 'permission.json')
            for data in ('invalid', '[]', '{"restore_token": 42}'):
                store.path.write_text(data)
                with self.assertRaises(ValueError):
                    store.take()
                self.assertFalse(store.path.exists())


class PersistentTypingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = KeyboardPermission(Path(directory.name) / 'permission.json')

    def portal(self, token=None, version=2, devices=1):
        portal = TextInput(token_store=self.store)
        portal.connect_bus = AsyncMock()
        portal.call = AsyncMock(return_value=SimpleNamespace(body=[Variant('u', version)]))
        result = {'devices': Variant('u', devices)}
        if token is not None:
            result['restore_token'] = Variant('s', token)
        portal.request = AsyncMock(side_effect=[
            {'session_handle': Variant('s', '/typing')}, {}, result,
        ])
        return portal

    async def test_two_launches_restore_and_rotate_authorization(self):
        first = self.portal('synthetic-first')
        await first.connect()
        first_options = first.request.call_args_list[1].args[2][1]
        self.assertEqual(first_options['types'].value, 1)
        self.assertEqual(first_options['persist_mode'].value, 2)
        self.assertNotIn('restore_token', first_options)
        self.assertTrue(first.permission_remembered)
        second = self.portal('synthetic-second')
        await second.connect()
        second_options = second.request.call_args_list[1].args[2][1]
        self.assertEqual(second_options['restore_token'].value, 'synthetic-first')
        self.assertEqual(second_options['persist_mode'].value, 2)
        self.assertTrue(second.authorized)
        self.assertTrue(second.restore_attempted)
        self.assertEqual(self.store.take(), 'synthetic-second')

    async def test_no_replacement_token_does_not_reuse_consumed_authorization(self):
        self.store.save('synthetic-old')
        portal = self.portal()
        await portal.connect()
        self.assertTrue(portal.authorized)
        self.assertFalse(portal.permission_remembered)
        self.assertIsNone(self.store.take())

    async def test_denial_discards_used_token_without_authorizing_or_retrying(self):
        self.store.save('synthetic-old')
        portal = self.portal('synthetic-new', devices=2)
        with self.assertRaisesRegex(RuntimeError, 'not granted'):
            await portal.connect()
        self.assertFalse(portal.authorized)
        self.assertIsNone(self.store.take())
        self.assertEqual(portal.request.await_count, 3)

    async def test_version_one_uses_temporary_keyboard_permission(self):
        portal = self.portal(version=1)
        await portal.connect()
        options = portal.request.call_args_list[1].args[2][1]
        self.assertEqual(set(options), {'types'})
        self.assertEqual(options['types'].value, 1)
        self.assertTrue(portal.authorized)
        self.assertFalse(portal.permission_remembered)

    async def test_storage_failure_keeps_typing_available_and_sanitizes_warning(self):
        portal = self.portal('synthetic-new')
        portal.token_store = Mock()
        portal.token_store.take.return_value = None
        portal.token_store.save.side_effect = OSError('synthetic-private-detail')
        warnings = []
        portal.warning.connect(warnings.append)
        await portal.connect()
        self.assertTrue(portal.authorized)
        self.assertFalse(portal.permission_remembered)
        self.assertEqual(len(warnings), 1)
        self.assertNotIn('synthetic-private-detail', warnings[0])
        self.assertNotIn('synthetic-new', warnings[0])

    async def test_bad_state_allows_normal_authorization_and_replacement(self):
        self.store.path.write_text(json.dumps({'restore_token': False}))
        portal = self.portal('synthetic-replacement')
        warnings = []
        portal.warning.connect(warnings.append)
        await portal.connect()
        self.assertTrue(portal.authorized)
        self.assertNotIn('restore_token', portal.request.call_args_list[1].args[2][1])
        self.assertEqual(len(warnings), 1)
        self.assertEqual(self.store.take(), 'synthetic-replacement')
