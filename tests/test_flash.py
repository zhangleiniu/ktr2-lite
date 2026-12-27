#!/usr/bin/env python3
"""Tests flash-userdata.py on a loop device with a mounted file system. Run with tests/run.sh."""
import hashlib
import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / 'tools/on-device/flash-userdata.py'
MIB = 1 << 20


def shell(*command):
    return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout.strip()


class Flash(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.disk, self.image, self.mount = folder / 'disk', folder / 'new.simg', folder / 'mnt'
        with open(self.disk, 'wb') as file:
            file.truncate(5 << 30)
        shell('mkfs.ext4', '-q', '-L', 'OLD', str(self.disk))
        with open(self.disk, 'r+b') as file:
            file.seek(4 << 30)
            file.write(b'data' * 1000)
        self.device = shell('losetup', '--find', '--show', '--direct-io=on', str(self.disk))
        self.mount.mkdir()
        shell('mount', self.device, str(self.mount))
        (self.mount / 'sleep').write_bytes(Path('/usr/bin/sleep').read_bytes())
        (self.mount / 'sleep').chmod(0o755)
        shell('umount', str(self.mount))
        shell('mount', '-o', 'ro,noload', self.device, str(self.mount))
        self.program = subprocess.Popen([str(self.mount / 'sleep'), '100'])
        # Data at the start, across the end of the first block group, and at the end.
        chunks, self.expected, blocks = [], [], 0
        for mib, data in ((1, True), (126, False), (3, True), (3965, False), (1, True)):
            if data:
                content = os.urandom(mib * MIB)
                chunks.append(struct.pack('<HHII', 0xCAC1, 0, mib * 256, 12 + len(content)) + content)
                self.expected.append((blocks * 4096, content))
            else:
                chunks.append(struct.pack('<HHIII', 0xCAC2, 0, mib * 256, 16, 0))
            blocks += mib * 256
        self.assertEqual(blocks * 4096, 4 << 30)
        self.image.write_bytes(struct.pack('<IHHHHIIII', 0xED26FF3A, 1, 0, 28, 12, 4096, blocks, len(chunks), 0) + b''.join(chunks))

    def tearDown(self):
        self.program.kill()
        self.program.wait()
        shell('umount', str(self.mount))
        shell('losetup', '-d', self.device)
        self.folder.cleanup()

    def flash(self, mode, digest=None):
        digest = digest or hashlib.sha256(self.image.read_bytes()).hexdigest()
        return subprocess.run(['python3', '-I', str(TOOL), str(self.image), digest, self.device, mode], text=True,
                              capture_output=True, env={**os.environ, 'NO_RESTART': '1'})

    def read(self, offset, length):
        with open(self.disk, 'rb') as file:
            file.seek(offset)
            return file.read(length)

    def test_refuses_without_writing(self):
        before = self.read(0, MIB)
        self.assertIn('wrong hash', self.flash('write', '0' * 64).stderr)
        data = self.image.read_bytes()
        self.image.write_bytes(data[:-4096])
        self.assertIn('incomplete image', self.flash('write').stderr)
        self.image.write_bytes(data)
        result = self.flash('check')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('nothing was written', result.stdout)
        self.assertRegex(result.stdout, r'; [1-9]\d* files')
        self.assertEqual(self.read(0, MIB), before)

    def test_writes_under_a_mounted_system(self):
        result = self.flash('write')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('WRITTEN-AND-VERIFIED', result.stdout)
        for offset, content in self.expected:
            self.assertEqual(self.read(offset, len(content)), content, offset)
        self.assertEqual(self.read(64 * MIB, MIB), bytes(MIB))
        self.assertEqual(self.read(4 << 30, 4000), b'data' * 1000)  # the data area
        self.assertIsNone(self.program.poll())  # still running


if __name__ == '__main__':
    unittest.main()
