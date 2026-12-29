#!/usr/bin/env python3
"""Tests ktr2-osd and its messages from ktr2-volumed, without a display. Run with tests/run.sh."""
import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(REPO / path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


osd = load('osd', 'rootfs-lite-overlay/usr/bin/ktr2-osd')
volumed = load('volumed', 'rootfs-overlay/usr/sbin/ktr2-volumed')


class Messages(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home = Path(folder.name)
        (home / 'max_brightness').write_text('2047\n')
        (home / 'brightness').write_text('1330\n')
        self.saved = home / 'saved/brightness'
        for owner, name, value in ((osd, 'FN_USED', home / 'fn'), (osd.K, 'BACKLIGHT', home), (osd.K, 'BRIGHTNESS_FILE', self.saved)):
            patch = mock.patch.object(owner, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_volume(self):
        self.assertEqual(osd.handle(volumed.osd_volume('Volume: 0.45').encode()), ('volume', 45, False))
        self.assertEqual(osd.handle(volumed.osd_volume('Volume: 0.29 [MUTED]').encode()), ('volume', 29, True))
        self.assertIsNone(volumed.osd_volume('error'))

    def test_brightness_is_saved_and_never_dark(self):
        self.assertEqual(osd.handle(b'brightness 1'), ('brightness', 70, False))
        self.assertEqual(self.saved.read_text(), '70\n')
        for _ in range(30):
            state = osd.handle(b'brightness -1')
        self.assertEqual(state, ('brightness', 5, False))
        for _ in range(30):
            state = osd.handle(b'brightness 1')
        self.assertEqual(state, ('brightness', 100, False))
        self.assertTrue(osd.FN_USED.exists())

    def test_wrong_messages_are_ignored(self):
        for message in b'', b'volume', b'volume x 0', b'\xff', b'other 1':
            with mock.patch('sys.stderr'):
                self.assertIsNone(osd.handle(message))

    def test_fn_changes_the_brightness_only(self):
        with mock.patch.object(volumed, 'tell_osd') as tell, mock.patch.object(volumed, 'run_wpctl') as wpctl:
            volumed.apply_key(volumed.KEY_VOLUMEDOWN, [], mock.Mock(), True)
        tell.assert_called_once_with('brightness -1')
        wpctl.assert_not_called()


if __name__ == '__main__':
    unittest.main()
