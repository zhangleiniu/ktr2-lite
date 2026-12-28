#!/usr/bin/env python3
"""Tests rootfs-lite-overlay/usr/bin/ktr2-settings without a display, nmcli or wpctl. Run with tests/run.sh."""
import importlib.machinery
import importlib.util
import os
import struct
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SHARE = Path(__file__).resolve().parents[1] / 'rootfs-lite-overlay/usr/share/ktr2-lite'
PROGRAM = Path(__file__).resolve().parents[1] / 'rootfs-lite-overlay/usr/bin/ktr2-settings'
loader = importlib.machinery.SourceFileLoader('settings', str(PROGRAM))
settings = importlib.util.module_from_spec(importlib.util.spec_from_loader('settings', loader))
loader.exec_module(settings)
settings.SHARE = SHARE


class Values(unittest.TestCase):
    def test_step(self):
        self.assertEqual([settings.step(v, 1, 5) for v in (5, 42, 80, 98, 100)], [10, 45, 85, 100, 100])
        self.assertEqual([settings.step(v, -1, 5) for v in (5, 42, 80, 98, 100)], [5, 40, 75, 95, 95])
        self.assertEqual(settings.step(3, -1, 0), 0)

    def test_volume(self):
        self.assertEqual(settings.parse_volume('Volume: 0.40\n'), (40, False))
        self.assertEqual(settings.parse_volume('Volume: 0.00 [MUTED]\n'), (0, True))
        self.assertIsNone(settings.parse_volume('Translate ID error'))

    def test_brightness(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / 'brightness').write_text('1637\n')
            (folder / 'max_brightness').write_text('2047\n')
            saved = folder / 'new/brightness'
            with mock.patch.multiple(settings, BACKLIGHT=folder, BRIGHTNESS_FILE=saved):
                self.assertEqual(settings.get_brightness(), 80)
                for percent in range(5, 101, 5):
                    self.assertIsNone(settings.set_brightness(percent))
                    self.assertEqual(settings.get_brightness(), percent)
                self.assertEqual(saved.read_text(), '100\n')


class Networks(unittest.TestCase):
    def test_fields(self):
        self.assertEqual(settings.fields(r'*:54:WPA2 WPA3:a\:b\\c'), ['*', '54', 'WPA2 WPA3', r'a:b\c'])
        self.assertEqual(settings.fields(' :54::'), [' ', '54', '', ''])

    def test_merge(self):
        scan = ' :90:WPA2:Strong\n :30:WPA2:Home\n*:20:WPA2:Home\n :95::Open\n :99:WPA2:\n :40:WPA2:Known\n'
        found = settings.merge(scan, {'Home': ['1'], 'Known': ['2'], 'Away': ['3', '4']})
        self.assertEqual([n['ssid'] for n in found], ['Home', 'Known', 'Open', 'Strong', 'Away'])
        self.assertEqual((found[0]['active'], found[0]['signal']), (True, 30))
        self.assertEqual((found[-1]['signal'], found[-1]['saved']), (None, ['3', '4']))

    def test_failed_connection_is_forgotten(self):
        with mock.patch.object(settings, 'saved_networks', side_effect=[{}, {'Net': ['new']}]), \
                mock.patch.object(settings, 'run', side_effect=[(False, 'Error: Secrets were required'), (True, '')]) as run:
            self.assertIn('password', settings.connect_new('Net', 'wrong password'))
        self.assertEqual(run.call_args.args, ('nmcli', 'connection', 'delete', 'uuid', 'new'))

    def test_password_problem(self):
        self.assertTrue(settings.password_problem('WPA2', 'short'))
        self.assertIsNone(settings.password_problem('WPA2 WPA3', 'long enough'))
        self.assertIsNone(settings.password_problem('WPA3', 'short'))
        self.assertIsNone(settings.password_problem('WPA2', 'a' * 64))
        self.assertTrue(settings.password_problem('WPA2', 'z' * 64))


class Buttons(unittest.TestCase):
    def test_fn_and_start_quit(self):
        pad = settings.Input(None)

        def press(button):
            pad.event = mock.Mock(raw=struct.pack('IIiB', 0x651, 0, 0, button).ljust(64, b'\0'))
            return pad.translate()
        self.assertEqual([press(4), press(6)], [['select'], ['start']])
        self.assertEqual(press(15), ['quit'])


class Navigation(unittest.TestCase):
    def setUp(self):
        found = settings.merge(' :90:WPA2:New\n*:50:WPA2:Home\n :10:WPA2 802.1X:Work\n', {'Home': ['1']})
        self.connect = mock.Mock(return_value=None)
        for name, value in dict(networks=lambda rescan: (found, None), get_volume=lambda: (0, True),
                                get_brightness=lambda: 80, connect_new=self.connect).items():
            patch = mock.patch.object(settings, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.app = settings.App(None, None)
        self.settle()
        self.press('a')  # opens Wi-Fi
        self.settle()

    def settle(self):
        deadline = time.monotonic() + 0.3
        while time.monotonic() < deadline:
            self.app.finish_jobs()
            time.sleep(0.01)

    def press(self, *names):
        for name in names:
            self.app.stack[-1].press(name)

    def type(self, text):
        keyboard = self.app.stack[-1]
        for char in text:
            for layer in keyboard.LAYERS:
                rows = [r for r, row in enumerate(keyboard.LAYERS[layer]) if char in row]
                if rows:
                    while keyboard.layer != layer:
                        self.press({'upper': 'l1', 'symbols': 'r1'}.get(layer) or
                                   {'upper': 'l1', 'symbols': 'r1'}[keyboard.layer])
                    while keyboard.row != rows[0]:
                        self.press('down')
                    while keyboard.keys()[keyboard.row][keyboard.column][0] != char:
                        self.press('right')
                    self.press('a')
                    break

    def test_every_character_can_be_typed(self):
        text = ''.join(chr(c) for c in range(33, 127))
        self.press('down', 'a')
        self.assertIsInstance(self.app.stack[-1], settings.Keyboard)
        self.type(text[:60])
        self.assertEqual(self.app.stack[-1].password, text[:60])
        self.app.stack[-1].password = ''
        self.type(text[60:])
        self.assertEqual(self.app.stack[-1].password, text[60:])

    def test_wrong_password_returns_to_the_keyboard(self):
        self.press('down', 'a')
        self.type('Password')
        self.connect.return_value = 'The password was not accepted'
        self.press('start')
        self.assertTrue(self.app.busy)
        self.settle()
        self.assertIsNone(self.app.busy)
        keyboard = self.app.stack[-1]
        self.assertEqual((keyboard.password, keyboard.message), ('Password', 'The password was not accepted'))
        self.connect.return_value = None
        self.press('start')
        self.settle()
        self.assertIsInstance(self.app.stack[-1], settings.Wifi)
        self.connect.assert_called_with('New', 'Password')

    def test_enterprise_network_is_refused(self):
        self.press('down', 'down', 'a')
        self.assertIsInstance(self.app.stack[-1], settings.Wifi)
        self.assertIn('802.1X', self.app.stack[-1].message)

    def test_leaving(self):
        self.press('a')
        self.assertIsInstance(self.app.stack[-1], settings.Network)
        self.press('b', 'b', 'b')
        self.assertEqual(self.app.stack, [])

    def test_copy_games(self):
        self.press('b', 'up', 'up', 'a')
        screen = self.app.stack[-1]
        self.assertIsInstance(screen, settings.Transfer)
        self.press('b')
        self.assertIsInstance(self.app.stack[-1], settings.Main)
        if screen.server:
            self.assertEqual(screen.server.socket.fileno(), -1)
        self.assertFalse(self.app.reload)

    def test_names_and_covers(self):
        with mock.patch.object(settings, 'run', return_value=(True, "x\n3 names, 2 covers, not found: ['a', 'b']\n")):
            self.assertEqual(settings.find_names(), 'New: 3 names, 2 covers. Not found for 2 games.')
        with mock.patch.object(settings, 'run', return_value=(False, 'x')):
            self.assertIn('No internet', settings.find_names())
        with mock.patch.object(settings, 'run', return_value=(True, '0 names, 0 covers, not found: []\n')):
            self.assertEqual(settings.find_names(), 'No new names or covers.')
        self.press('b', 'up')
        for outdated, message in ((False, 'New'), (True, 'New The menu restarts when you leave.')):
            with mock.patch.multiple(settings, find_names=lambda: 'New', menu_outdated=lambda: outdated):
                self.press('a')
                self.settle()
            self.assertEqual((self.app.reload, self.app.stack[-1].message), (outdated, message))

    def test_menu_outdated(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict('os.environ', HOME=home):
            home = Path(home)
            game, covers, cache = home / 'ROMs/gba/a.gba', home / 'ES-DE/downloaded_media/gba/covers', home / '.cache/ktr2-games'
            for folder in (game.parent, covers, cache):
                folder.mkdir(parents=True)

            def start():
                time.sleep(0.02)
                (cache / 'started').write_text('')
                time.sleep(0.02)
                self.assertFalse(settings.menu_outdated())
            self.assertTrue(settings.menu_outdated())  # unknown
            start()
            game.touch()
            os.utime(game.parent, (1, 1))  # as rsync does
            self.assertTrue(settings.menu_outdated())
            start()
            game.write_text('x')  # the same list of games
            self.assertFalse(settings.menu_outdated())
            game.unlink()
            self.assertTrue(settings.menu_outdated())
            start()
            (covers / 'a.png').touch()
            self.assertTrue(settings.menu_outdated())
            start()
            (cache / 'names.json').touch()
            self.assertTrue(settings.menu_outdated())


if __name__ == '__main__':
    unittest.main()
