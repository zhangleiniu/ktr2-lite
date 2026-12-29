"""Tests rootfs-lite-overlay/usr/sbin/ktr2-lite-config. Run with tests/run.sh."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

OVERLAY = Path(__file__).resolve().parents[1] / 'rootfs-lite-overlay'


class Config(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home, self.ours = Path(folder.name, 'home'), Path(folder.name, 'ours')
        shutil.copytree(OVERLAY / 'etc/ktr2-lite', self.ours)
        self.cfg = self.home / '.config/retroarch/retroarch.cfg'
        self.override = self.home / '.config/retroarch/config/dolphin-emu/dolphin-emu.cfg'
        self.remap = self.home / '.config/retroarch/config/remaps/dolphin-emu/gc.rmp'

    def run_it(self):
        subprocess.run(['busybox', 'sh', OVERLAY / 'usr/sbin/ktr2-lite-config', self.ours, self.home], check=True)
        return self.cfg.read_text().splitlines()

    def test_new_home(self):
        self.assertEqual(self.run_it(), (self.ours / 'retroarch.cfg').read_text().splitlines())
        self.assertEqual(self.remap.read_bytes(), (self.ours / 'remaps/dolphin-emu/gc.rmp').read_bytes())
        self.assertEqual(self.override.read_text(), 'video_max_swapchain_images = "4"\n')

    def test_home_from_before(self):
        self.cfg.parent.mkdir(parents=True)
        self.cfg.write_text('input_enable_hotkey_btn = "4"\ninput_enable_hotkey_btn_x = "4"\nother = "a b"\n')
        lines = self.run_it()
        self.assertEqual(lines[:3], ['input_enable_hotkey_btn = "15"', 'input_enable_hotkey_btn_x = "4"', 'other = "a b"'])
        self.assertIn('menu_driver = "ozone"', lines)

    def test_changes_of_the_user_stay(self):
        self.run_it()
        self.cfg.write_text(self.cfg.read_text().replace('menu_driver = "ozone"', 'menu_driver = "rgui"'))
        self.remap.write_text('mine')
        self.override.write_text('mine')
        self.assertIn('menu_driver = "rgui"', self.run_it())
        ours = self.ours / 'retroarch.cfg'
        ours.write_text(ours.read_text().replace('audio_latency = "64"', 'audio_latency = "80"'))
        lines = self.run_it()
        self.assertIn('menu_driver = "rgui"', lines)
        self.assertIn('audio_latency = "80"', lines)
        self.assertNotIn('audio_latency = "64"', lines)
        self.assertEqual(self.remap.read_text(), 'mine')
        self.assertEqual(self.override.read_text(), 'mine')
