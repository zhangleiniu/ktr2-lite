#!/usr/bin/env python3
"""Tests tools/device/ktr2.py against a simulated handheld. Run with tests/run.sh.

The console is a pseudo-terminal with a login prompt; the shell behind it runs in a small root
on a tmpfs, so that remounting and installing behave as on the device.
"""
import contextlib
import importlib.util
import io
import os
import pty
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ktr2', REPO / 'tools/device/ktr2.py')
ktr2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ktr2)

ROOT = Path('/fake')
LITE = ROOT / 'run/media/steam/lite'
CONSOLE = r'''import getpass, os, sys
while True:
    user = ''
    while not user: user = input('q10 login: ')
    if getpass.getpass('Password: ') == 'secret' and user == 'root': break
    print('Login incorrect')
os.chroot('/fake'); os.chdir('/')
os.environ.update(PS1='# ', HOME='/root', PATH='/usr/sbin:/usr/bin:/sbin:/bin')
os.execv('/bin/bash', ['bash', '--norc', '--noprofile', '-i'])
'''


def setUpModule():
    ROOT.mkdir()
    subprocess.run('''set -e
        mount -t tmpfs tmpfs /fake
        cp -a /bin /sbin /lib /usr /etc /fake/ && rm -rf /fake/usr/share/doc
        mkdir -p /fake/proc /fake/run /fake/tmp /fake/root /fake/dev
        mount -t proc proc /fake/proc; mount -t tmpfs tmpfs /fake/run; mount --bind /dev /fake/dev
        mkdir -p /fake/run/ktr2 /fake/run/media/steam/lite/rootfs /fake/etc/init.d
        echo old > /fake/etc/init.d/ktr2-rcS
        mount -o remount,ro /fake''', shell=True, check=True, executable='/bin/bash')


class Console(unittest.TestCase):
    def setUp(self):
        pid, self.master = pty.fork()
        if pid == 0:
            os.execv(sys.executable, [sys.executable, '-c', CONSOLE])
        self.pid = pid
        # Relays to a second pseudo-terminal, whose name plays the serial port.
        self.wire, slave = pty.openpty()
        self.port = os.ttyname(slave)
        self.slave = slave
        ktr2.tty.setraw(slave)
        for a, b in ((self.master, self.wire), (self.wire, self.master)):
            threading.Thread(target=self.relay, args=(a, b), daemon=True).start()
        self.passwords = tempfile.NamedTemporaryFile('w', suffix='.txt')
        self.set_password('secret')
        os.environ['KTR2_PASSWORD_FILE'] = self.passwords.name

    def set_password(self, text):
        self.passwords.seek(0)
        self.passwords.truncate()
        self.passwords.write(text + '\n')
        self.passwords.flush()

    @staticmethod
    def relay(source, target):
        with contextlib.suppress(OSError):
            while data := os.read(source, 65536):
                while data:
                    data = data[os.write(target, data):]

    def tearDown(self):
        with contextlib.suppress(ProcessLookupError):
            os.kill(self.pid, 9)
        os.waitpid(self.pid, 0)
        self.passwords.close()

    def main(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = ktr2.main(['--port', self.port, *arguments])
        return status, out.getvalue(), err.getvalue()

    def test_exec(self):
        self.assertEqual(ktr2.execute('echo "a  \'b\' $((1+1))"; echo 中文; echo e >&2; exit 23', port=self.port),
                         ("a  'b' 2\n中文\ne\n", 23))
        self.assertEqual(ktr2.execute('printf x', port=self.port), ('x', 0))  # already logged in
        output, status = ktr2.execute('seq 200000', port=self.port)
        self.assertEqual((len(output.split()), status), (200000, 0))

    def test_errors(self):
        with self.assertRaises(ktr2.ConsoleError) as caught:
            ktr2.execute('sleep 5', timeout=1, port=self.port)
        self.assertEqual(caught.exception.status, 6)

    def test_wrong_password(self):
        self.set_password('wrong')
        status, out, err = self.main('exec', 'true')
        self.assertEqual(status, 4)
        self.assertNotIn('wrong', out + err)

    def test_run(self):
        with tempfile.TemporaryDirectory() as t:
            script = Path(t, 's.sh')
            script.write_text('cat /run/ktr2/tools/d/f; echo "$V"\r\necho "FILE:r.bin:$(printf "\\1\\2" | base64):END"\n')
            Path(t, 'd').mkdir()
            Path(t, 'd/f').write_text('uploaded\n')
            status, out, _ = self.main('run', str(script), '--upload', f'{t}/d', '--var', "V=it's $HOME",
                                       '--out', f'{t}/out')
            self.assertEqual((status, out), (0, "uploaded\nit's $HOME\n[r.bin]\n"))
            self.assertEqual(Path(t, 'out/r.bin').read_bytes(), b'\1\2')

    def test_deploy_lite(self):
        status, out, _ = self.main('deploy-lite')
        self.assertEqual(status, 0, out)
        overlay = REPO / 'rootfs-lite-overlay'
        for source in (p for p in overlay.rglob('*') if p.is_file()):
            target = LITE / 'rootfs' / source.relative_to(overlay)
            self.assertEqual(target.read_bytes(), source.read_bytes())
            script = source.read_bytes().startswith(b'#!')
            self.assertEqual((target.stat().st_mode & 0o7777, target.stat().st_uid), (0o755 if script else 0o644, 0))
        self.assertTrue((LITE / 'lite-mount.sh').exists())
        self.assertEqual((LITE / 'home').stat().st_uid, 1000)
        self.assertFalse(list(LITE.rglob('*.new')))

    def test_deploy_lite_without_trial_root(self):
        (LITE / 'rootfs').rename(LITE / 'moved')
        try:
            status, out, _ = self.main('deploy-lite')
        finally:
            (LITE / 'moved').rename(LITE / 'rootfs')
        self.assertEqual(status, 0, out)
        name = 'usr/sbin/ktr2-lite-client'
        self.assertEqual((ROOT / name).read_bytes(), (REPO / 'rootfs-lite-overlay' / name).read_bytes())
        self.assertTrue(os.statvfs(ROOT).f_flag & os.ST_RDONLY)

    def test_install_root(self):
        def read(name):
            return (LITE / name / 'version').read_text()

        def install(url, sums):
            return ktr2.run_script(ktr2.ON_DEVICE / 'install-root.sh', port=self.port, variables={
                'MODE': 'install', 'URL': url, 'SUMS': sums, 'MIN_KB': '1', 'LITE_DIR': str(LITE)[len(str(ROOT)):]})
        names = ('lite-rootfs.tar.gz', 'lite-mount.sh')
        (LITE / 'rootfs/version').write_text('old')
        client = LITE / 'rootfs/usr/sbin/ktr2-lite-client'
        client.parent.mkdir(parents=True, exist_ok=True)
        client.touch()
        client.chmod(0o755)
        (LITE / 'home').mkdir(exist_ok=True)
        (LITE / 'home/save').write_text('mine')
        with tempfile.TemporaryDirectory() as t:
            subprocess.run("""set -e
                mkdir -p rootfs/usr/sbin; printf new > rootfs/version
                echo '#!/bin/sh' > rootfs/usr/sbin/ktr2-lite-client; chmod 755 rootfs/usr/sbin/ktr2-lite-client
                tar -czf lite-rootfs.tar.gz rootfs; echo : > lite-mount.sh
                sha256sum lite-* > SHA256SUMS""", shell=True, check=True, cwd=t)
            sums = Path(t, 'SHA256SUMS').read_text().strip()
            with ktr2.serve(t, names, '127.0.0.1') as url:
                output, status = install(url, sums.replace(sums[:64], '0' * 64))
                self.assertNotEqual(status, 0, output)
                self.assertEqual(read('rootfs'), 'old')
                output, status = install(url, sums)
                self.assertEqual(status, 0, output)
        self.assertEqual((read('rootfs'), read('rootfs.prev')), ('new', 'old'))
        self.assertEqual((LITE / 'home/save').read_text(), 'mine')
        self.assertFalse((LITE / 'incoming').exists())
        self.assertEqual(self.main('rollback-root')[0], 0)
        self.assertEqual((read('rootfs'), read('rootfs.prev')), ('old', 'new'))
        # Without a previous root, the system's own session is used, if it has one.
        subprocess.run(['rm', '-r', LITE / 'rootfs.prev'], check=True)

        def rollback(client):
            return ktr2.run_script(ktr2.ON_DEVICE / 'install-root.sh', port=self.port,
                                   variables={'MODE': 'rollback', 'SYSTEM_CLIENT': client})[1]
        self.assertNotEqual(rollback('/missing'), 0)
        self.assertEqual(read('rootfs'), 'old')
        self.assertEqual(rollback('/bin/true'), 0)
        self.assertFalse((LITE / 'rootfs').exists())
        self.assertEqual(rollback('/bin/true'), 0)
        self.assertEqual(read('rootfs'), 'old')

    def test_deploy_base(self):
        files = ['etc/init.d/ktr2-rcS', 'etc/mdev.conf']
        for _ in range(2):  # the second time must keep the first backup
            status, out, _ = self.main('deploy-base', 'test', *files)
            self.assertEqual(status, 0, out)
        for file in files:
            self.assertEqual((ROOT / file).read_bytes(), (REPO / 'rootfs-overlay' / file).read_bytes())
        self.assertEqual((ROOT / files[0]).stat().st_mode & 0o7777, 0o755)
        backup = ROOT / 'run/media/steam/.ktr2/debug/before-test' / files[0]
        self.assertEqual(backup.read_text(), 'old\n')
        self.assertTrue(os.statvfs(ROOT).f_flag & os.ST_RDONLY)

    def test_deploy_base_refuses(self):
        for arguments in (['n', 'etc/ktr2-local-login'], ['n', 'etc/./ktr2-local-login'], ['n', '../README.md'],
                          ['n', '/etc/passwd'], ['a b', 'etc/mdev.conf'], ['..', 'etc/mdev.conf'], ['n', 'etc']):
            self.assertEqual(self.main('deploy-base', *arguments)[0], 2, arguments)

    def test_boot_watch(self):
        start = time.monotonic()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            # Present, then gone for a moment, then back with a login prompt.
            found = ktr2.boot_watch(10, lambda: None if 0.5 < time.monotonic() - start < 1 else self.port)
        self.assertTrue(found, out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(ktr2.boot_watch(1, lambda: self.port))


if __name__ == '__main__':
    unittest.main()
