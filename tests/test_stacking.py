"""Scoped KDE scripting and cleanup without changing a compositor."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from whisper_transcriber.stacking import KWinStacking


class StackingTests(unittest.TestCase):
    def controller(self):
        c = SimpleNamespace(title='Whisper · Transcription', plugin=None, failed=Mock(), prepared=Mock())
        c.unload = Mock()
        return c

    def test_script_only_changes_own_process_and_window(self):
        c = self.controller()
        scripts = []
        def call(path, method, *args):
            if method.endswith('.loadScript'):
                scripts.append(Path(args[0]).read_text())
                return '42'
            return ''
        c.call = Mock(side_effect=call)
        KWinStacking.load_script(c)
        self.assertIn(f'const ownPid = {os.getpid()}', scripts[0])
        self.assertIn('window.pid !== ownPid', scripts[0])
        self.assertIn('window.caption !== title && window.caption !== activeTitle', scripts[0])
        self.assertIn('window.keepAbove = window.caption === activeTitle', scripts[0])
        self.assertIn('workspace.windowAdded.connect(attach)', scripts[0])
        self.assertIsNotNone(c.plugin)
        c.unload.assert_not_called()
        c.failed.emit.assert_not_called()

    def test_shutdown_unloads_only_its_own_script(self):
        c = self.controller()
        c.plugin = 'own_plugin'
        KWinStacking.release(c)
        c.unload.assert_called_once_with('own_plugin')
        self.assertIsNone(c.plugin)

    def test_failed_run_unloads_script_and_reports_error(self):
        c = self.controller()
        c.call = Mock(side_effect=['44', RuntimeError('failure')])
        KWinStacking.load_script(c)
        c.unload.assert_called_once()
        c.failed.emit.assert_called_once()


    def test_repeated_recordings_reuse_script_and_restore_idle_title(self):
        parent = Mock()
        parent.windowTitle.return_value = 'Whisper · Transcription'
        c = SimpleNamespace(closed=False, enabled=False, command='qdbus6',
                            submitted=False, parent=lambda: parent, executor=Mock(),
                            load_script=Mock(), title='Whisper · Transcription')
        for enabled in (True, False, True, False):
            KWinStacking.set_enabled(c, enabled)
        c.executor.submit.assert_called_once_with(c.load_script)
        self.assertEqual(parent.setWindowTitle.call_args.args, ('Whisper · Transcription',))
