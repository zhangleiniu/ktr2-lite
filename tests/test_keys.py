#!/usr/bin/env python3
"""Tests what ktr2-keys shows for a game, without a display or controller. Run with tests/run.sh."""
import importlib.machinery
import importlib.util
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

OVERLAY = Path(__file__).resolve().parents[1] / 'rootfs-lite-overlay'
loader = importlib.machinery.SourceFileLoader('keys', str(OVERLAY / 'usr/bin/ktr2-keys'))
keys = importlib.util.module_from_spec(importlib.util.spec_from_loader('keys', loader))
loader.exec_module(keys)


class Descriptions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.remaps = self.home / 'remaps'
        shutil.copytree(OVERLAY / 'etc/ktr2-lite/remaps', self.remaps)
        for name, value in dict(HOME=self.home, OURS=self.home / 'ours', REMAPS=self.remaps).items():
            patch = mock.patch.object(keys, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def dos(self, mapping):
        rom = self.home / 'Game [1996].zip'
        with zipfile.ZipFile(rom, 'w') as z:
            z.writestr('DOS.YML' if mapping else 'GAME.EXE', mapping or '')
        return keys.describe(str(rom), 'dos')

    def test_remap_files_are_followed(self):
        gba = keys.describe('/r/gba/Game.gba', 'gba')
        self.assertEqual((gba['keys']['a'], gba['keys']['b']), ('A', 'B'))
        self.assertNotIn('x', gba['keys'])
        self.assertFalse(gba['special'])
        snes = keys.describe('/r/snes/Game.sfc', 'snes')
        self.assertEqual([snes['keys'][k] for k in 'abxy'], ['B', 'A', 'Y', 'X'])
        gc = keys.describe('/r/gc/Game.iso', 'gc')
        self.assertEqual([gc['keys'][k] for k in ('a', 'b', 'x', 'y', 'r1', 'l2', 'rs')], ['A', 'B', 'X', 'Y', 'Z', 'L', 'C-stick'])

    def test_wii_remote_of_a_game(self):
        self.assertEqual(keys.describe('/r/wii/Game.iso', 'wii')['keys']['x'], 'C')
        (self.remaps / 'dolphin-emu/Game.rmp').write_text('input_libretro_device_p1 = "513"\ninput_player1_btn_b = "8"\n'
                                                          'input_player1_btn_a = "0"\ninput_player1_btn_x = "-1"\n')
        info = keys.describe('/r/wii/Game.iso', 'wii')['keys']
        self.assertEqual((info['a'], info['b'], info.get('y')), ('2', '1', None))

    def test_dos_mapping(self):
        info = self.dos('# comment\ninput_pad_up: up\ninput_pad_down: down\ninput_pad_b: enter Confirm\ninput_pad_y: leftctrl\n'
                        'input_pad_l: mouse_left_click Left_click\ninput_pad_lstick_left: mouse_move_left\n')
        self.assertEqual({k: info['keys'][k] for k in ('a', 'x', 'l1', 'ls', 'dpad')},
                         dict(a='Confirm', x='leftctrl', l1='Left click', ls='Mouse', dpad='Arrow keys'))
        self.assertTrue(info['special'])
        self.assertIn('l3', info['keys'])

    def test_unknown_games_get_a_note(self):
        self.assertTrue(self.dos(None)['notes'])
        self.assertTrue(keys.describe('/r/saturn/Game.cue', 'saturn')['notes'])

    def test_own_file(self):
        file = keys.OURS / 'keys/windows/game.txt'
        file.parent.mkdir(parents=True)
        file.write_text('# x: no\nshortcuts: own\nA: 确认: 对话\nFn + R1: 备份\nnote: 说明\n', encoding='utf-8')
        info = keys.describe('/r/windows/game.sh', 'windows')
        self.assertEqual((info['keys'], info['notes']), ({'a': '确认: 对话'}, ['说明']))
        self.assertEqual(list(info['shortcuts']), ['fn+start', 'fn+x', 'fn+r1'])
        self.assertEqual((info['language'], info['retroarch'], info['special']), (1, False, True))

    def test_shown_again_only_after_a_change(self):
        info = self.dos(None)
        new, confirm = keys.is_new('/r/dos/a.zip', 'dos', info)
        self.assertTrue(new)
        confirm()
        self.assertFalse(keys.is_new('/r/dos/a.zip', 'dos', info)[0])
        self.assertTrue(keys.is_new('/r/dos/a.zip', 'dos', {**info, 'notes': []})[0])
        self.assertTrue(keys.is_new('/r/dos/b.zip', 'dos', info)[0])

    def test_uses_what_the_settings_program_has(self):
        settings = keys.load_settings()
        for name in ('Display', 'libraries', 'rgb'):
            self.assertTrue(hasattr(settings, name))
        self.assertTrue(hasattr(settings.Display, 'open_fonts'))


if __name__ == '__main__':
    unittest.main()
