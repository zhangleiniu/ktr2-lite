#!/usr/bin/env python3
"""Tests ktr2-storage on a file that plays the userdata partition. Run with tests/run.sh."""
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE = (REPO / 'rootfs-overlay/usr/sbin/ktr2-storage').read_text().split("<<'PY'\n")[1].rsplit('\nPY\n')[0]
# The device is a loop device here instead of a partition of the internal storage.
STUB = '''
def discover_userdata_device():
    device = os.environ['USERDATA']
    size = int(command('/usr/sbin/blockdev', '--getsize64', device))
    return device, os.stat(device).st_rdev, size, (size - ROOT_BYTES) // 4096 * 4096


try:
    main()'''
MOUNT = Path('/run/media/steam')


def shell(*command):
    return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout.strip()


class Storage(unittest.TestCase):
    def setUp(self):
        os.umask(0o077)  # as in ktr2-rcS
        self.folder = tempfile.TemporaryDirectory()
        image = Path(self.folder.name, 'userdata')
        with open(image, 'wb') as file:
            file.truncate((4 << 30) + (5 << 30))
        shell('mkfs.ext4', '-q', '-L', 'KTR2_LINUX', str(image), '4G')
        self.device = shell('losetup', '--find', '--show', str(image))
        self.marker = Path(self.folder.name, 'marker')
        self.marker.touch()
        self.assertEqual(SOURCE.count('\ntry:\n    main()'), 1)
        self.script = SOURCE.replace('\ntry:\n    main()', STUB).replace('/etc/ktr2/auto-format-data', str(self.marker))

    def tearDown(self):
        self.unmount()
        shell('losetup', '-d', self.device)
        self.folder.cleanup()

    def unmount(self):
        if os.path.ismount(MOUNT):
            loop = shell('findmnt', '-no', 'SOURCE', str(MOUNT))
            shell('umount', str(MOUNT))
            shell('losetup', '-d', loop)

    def run_script(self):
        result = subprocess.run(['python3', '-I', '-'], input=self.script, text=True, capture_output=True,
                                env={**os.environ, 'USERDATA': self.device})
        return result.returncode, result.stderr

    def label_old_data(self):
        loop = shell('losetup', '--find', '--show', '--offset', str(4 << 30), self.device)
        shell('mkfs.ext4', '-q', '-F', '-L', 'KTR2-STEAM', loop)
        shell('losetup', '-d', loop)

    def test_formats_once_and_keeps_data(self):
        self.label_old_data()  # left by the Steam system
        self.assertEqual(self.run_script(), (0, ''))
        self.assertIn('formatted=1', Path('/run/ktr2/storage.status').read_text())
        self.assertEqual((MOUNT / '.ktr2/mmqos-state').read_text(), 'new\n')
        home = (MOUNT / 'lite/home').stat()
        self.assertEqual((home.st_uid, stat.S_IMODE(home.st_mode)), (1000, 0o755))
        self.assertEqual(stat.S_IMODE((MOUNT / 'lite').stat().st_mode), 0o755)
        (MOUNT / 'lite/home/save').write_text('mine')
        (MOUNT / '.ktr2/mmqos-state').write_text('ok\n')
        self.assertEqual(self.run_script(), (0, ''))  # already mounted
        self.unmount()
        shell('mkfs.ext4', '-q', '-F', '-L', 'KTR2_LINUX', self.device, '4G')  # a newer image is flashed
        self.assertEqual(self.run_script(), (0, ''))
        self.assertIn('formatted=0', Path('/run/ktr2/storage.status').read_text())
        self.assertEqual((MOUNT / 'lite/home/save').read_text(), 'mine')
        self.assertEqual((MOUNT / '.ktr2/mmqos-state').read_text(), 'ok\n')

    def test_does_not_format_without_marker(self):
        self.label_old_data()
        self.marker.unlink()
        self.assertEqual(self.run_script(), (1, 'storage: tail-not-formatted\n'))
        self.assertFalse(os.path.ismount(MOUNT))

    def test_size_matches_the_image(self):
        image = (REPO / 'tools/build/image.py').read_text()
        self.assertEqual(re.search(r'^SIZE = (.*?)  #', image, re.M)[1], re.search(r'^ROOT_BYTES = (.*?)  #', SOURCE, re.M)[1])


if __name__ == '__main__':
    unittest.main()
