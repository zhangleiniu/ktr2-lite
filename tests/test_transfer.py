#!/usr/bin/env python3
"""Tests the web page for copying games. Run with tests/run.sh."""
import http.client
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'rootfs-lite-overlay/usr/share/ktr2-lite'))
import transfer


class Transfer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.server = transfer.Server(self.home, 0)
        self.addCleanup(self.server.stop)

    def ask(self, method, path, body=None, cookie=True, **headers):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        if cookie:
            headers['Cookie'] = 'a=b; session=' + self.server.session
        connection.request(method, path, body, headers)
        answer = connection.getresponse()
        text = answer.read().decode()
        connection.close()
        return answer, text

    def test_code(self):
        self.assertIn('Code shown', self.ask('GET', '/', cookie=False)[1])
        self.assertEqual(self.ask('POST', '/login', 'code=x', cookie=False)[0].status, 403)
        answer, _ = self.ask('POST', '/login', 'code=' + self.server.code, cookie=False)
        self.assertEqual(answer.status, 303)
        self.assertIn(self.server.session, answer.headers['Set-Cookie'])
        self.assertIn('id="drop"', self.ask('GET', '/')[1])

    def test_too_many_wrong_codes(self):
        for _ in range(transfer.MAX_WRONG_CODES):
            self.assertFalse(self.server.accept('wrong'))
        self.assertFalse(self.server.accept(self.server.code))

    def test_nothing_works_without_the_code(self):
        for method, path in (('GET', '/files/gba'), ('PUT', '/files/gba/a.gba'), ('DELETE', '/files/gba/a.gba')):
            self.assertEqual(self.ask(method, path, b'x', cookie=False)[0].status, 403)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_move_to_a_system(self):
        self.ask('PUT', '/files/auto/a%3F.chd', b'x')
        self.assertEqual(self.ask('POST', '/files/auto/a%3F.chd?to=psp', cookie=False)[0].status, 403)
        for system in ('bios', '../x', ''):
            self.assertEqual(self.ask('POST', '/files/auto/a%3F.chd?to=' + system)[0].status, 404)
        self.assertEqual(self.ask('POST', '/files/auto/a%3F.chd?to=psp')[0].status, 200)
        self.assertEqual((self.home / 'ROMs/psp/a?.chd').read_bytes(), b'x')
        self.ask('PUT', '/files/auto/a%3F.chd', b'y')
        self.assertEqual(self.ask('POST', '/files/auto/a%3F.chd?to=psp')[0].status, 409)

    def test_copy_list_delete(self):
        data = bytes(range(256)) * 10000
        for _ in range(2):  # the second one replaces the first
            self.assertEqual(self.ask('PUT', '/files/gba/%E6%B8%B8%20a%26b.gba', data)[0].status, 201)
        file = self.home / 'ROMs/gba/游 a&b.gba'
        self.assertEqual(file.read_bytes(), data)
        self.assertEqual(json.loads(self.ask('GET', '/files/gba')[1])['files'], [['游 a&b.gba', len(data)]])
        self.assertEqual(self.ask('DELETE', '/files/gba/%E6%B8%B8%20a%26b.gba')[0].status, 200)
        self.assertEqual(list(file.parent.iterdir()), [])
        self.ask('PUT', '/files/bios-ps2/x.bin', b'1')
        self.assertTrue((self.home / '.config/retroarch/system/pcsx2/bios/x.bin').exists())

    def test_names_cannot_leave_the_folder(self):
        for name in ('..%2Fx', '%2Fetc%2Fx', '..', '.x', 'a%5Cb', 'a%00', '', 'x' * 300):
            self.assertEqual(self.ask('PUT', '/files/gba/' + name, b'x')[0].status, 400, name)
        for path in ('/files/other/x', '/files/gba/a/b', '/files/../x'):
            self.assertEqual(self.ask('PUT', path, b'x')[0].status, 404, path)
        self.assertEqual(list(self.home.rglob('*')), [])

    def test_too_large(self):
        self.server.free = lambda: 3
        self.assertEqual(self.ask('PUT', '/files/gba/x', b'1234')[0].status, 507)

    def test_interrupted_copy_leaves_nothing(self):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        connection.putrequest('PUT', '/files/gba/x.gba')
        connection.putheader('Cookie', 'session=' + self.server.session)
        connection.putheader('Content-Length', '1000')
        connection.endheaders(b'12345')
        connection.close()
        for _ in range(50):
            if self.server.status.startswith('Failed'):
                break
            time.sleep(0.05)
        time.sleep(0.1)
        self.assertEqual(list((self.home / 'ROMs/gba').iterdir()), [])


if __name__ == '__main__':
    unittest.main()
