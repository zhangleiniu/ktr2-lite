import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'rootfs-lite-overlay/usr/share/ktr2-lite'))
import game_id
import game_names as g


class GameNames(unittest.TestCase):
    table = g.read_table([('Legend of Zelda, The - The Wind Waker (USA, Canada)', '塞尔达传说 - 风之杖'),
                          ('Golden Sun (USA, Europe)', '黄金太阳'), ('Unknown (USA)', '')])

    def test_spellings(self):
        for name in ('The Legend of Zelda The Wind Waker', 'Legend of Zelda, The - The Wind Waker (Japan)'):
            self.assertIn(g.key(name), self.table)
        self.assertNotIn(g.key('Golden Sun - The Lost Age'), self.table)
        self.assertNotIn(g.key('Unknown'), self.table)

    def test_rename_keeps_other_data_and_can_be_repeated(self):
        root = g.parse('<?xml version="1.0"?>\n<alternativeEmulator><label>mGBA</label></alternativeEmulator>\n'
                       '<gameList><game><path>./Golden Sun.gba</path><name>Golden Sun</name>'
                       '<playcount>3</playcount></game></gameList>')
        files = ['Golden Sun.gba', 'Homebrew & more.gba', 'The Legend of Zelda The Wind Waker.gba']
        first = None
        for _ in range(2):
            named, unmatched = g.new_names(root, files, self.table)
            first = first or named
            g.rename(root, named)
            text = g.serialize(root)
            root = g.parse(text)
        self.assertEqual(first['Golden Sun.gba'], ['黄金太阳 / Golden Sun', 'Golden Sun'])
        self.assertEqual(named, {})
        self.assertEqual(unmatched, ['Homebrew & more.gba'])
        self.assertEqual(text.count('<game>'), 2)
        for part in ('<playcount>3</playcount>', '<sortname>Golden Sun</sortname>', '<label>mGBA</label>'):
            self.assertIn(part, text)

    def test_missing_list(self):
        self.assertEqual(len(g.parse('').findall('gameList')), 1)

    def test_name_by_code(self):
        titles = {'slps_123.iso': ['Golden Sun (Japan)'], '黄金[简].iso': ['Zelda no X, The (Japan)'], 'My_Game (USA).iso': ['Z']}
        named, unmatched = g.new_names(g.parse(''), list(titles), self.table, titles)
        self.assertEqual([n[0] for n in named.values()], ['黄金太阳 / Golden Sun', 'The Zelda no X', 'My Game'])
        self.assertEqual(len(unmatched), 2)

    def test_codes(self):
        found = g.read_codes('game (\n\tname "A (Japan)"\n\tregion "Japan"\n\tserial "DL-DOL-GABJ-JPN"\n\trom ( name "A" serial "z" )\n)\n'
                             'game (\n\tname "B (USA)"\n\tserial "SLPS-01160-0"\n)\ngame (\n\tname "C"\n\tserial "BZ4E"\n)\n')
        self.assertEqual(found, {'GABJ': ['A (Japan)'], 'SLPS-01160': ['B (USA)'], 'BZ4E': ['C']})

    def test_covers(self):
        covers = {'Tom _ Co (Japan)', 'Tom _ Co (USA)', 'Muramasa_ The Blade (Europe)'}
        self.assertEqual(g.find_cover(covers, ['Tom & Co (Japan)'], 'x'), 'Tom _ Co (Japan)')
        self.assertEqual(g.find_cover(covers, [], 'Tom & Co'), 'Tom _ Co (USA)')
        self.assertEqual(g.find_cover(covers, [], 'Muramasa The Blade'), 'Muramasa_ The Blade (Europe)')
        self.assertIsNone(g.find_cover(covers, [], 'Other'))

    def test_folders_of_discs_are_skipped(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for name in ('A.m3u', 'A/A (Disc 1).cue', 'A/noload.txt', 'B/B.cue', 'B/B.txt'):
                (t / name).parent.mkdir(exist_ok=True)
                (t / name).touch()
            self.assertEqual([p.name for p in g.game_files(t)], ['A.m3u', 'B.cue'])

    def test_discs(self):
        raw = b'\0' + b'\xff' * 10 + b'\0\0\0\0\2'
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            folder = home / 'psx'
            for name in ('X (Japan) (Disc 1).bin', 'X (Japan) (Disc 2).bin', 'Old Disc A.bin', 'Old Disc B.bin', 'One (Disc 2).bin',
                         'Single.bin', 'T (Track 2).bin', 'saves/PCSX/Old Disc A.srm'):
                (folder / name).parent.mkdir(exist_ok=True, parents=True)
                (folder / name).write_bytes(raw)
            (folder / 'data.bin').write_bytes(b'no disc image')
            for _ in range(2):
                g.add_cues(folder)
                g.group_discs(folder, folder / 'saves')
            self.assertEqual((folder / 'X.m3u').read_text(), 'X/X (Japan) (Disc 1).cue\nX/X (Japan) (Disc 2).cue\n')
            self.assertEqual(sorted(p.name for p in (folder / 'X').iterdir()), [
                'X (Japan) (Disc 1).bin', 'X (Japan) (Disc 1).cue', 'X (Japan) (Disc 2).bin', 'X (Japan) (Disc 2).cue', 'noload.txt'])
            self.assertEqual([p.name for p in g.game_files(folder)],  # games with saves stay where they are
                             ['Old Disc A.cue', 'Old Disc B.cue', 'One (Disc 2).cue', 'Single.cue', 'X.m3u'])

    def test_new_files_are_sorted(self):
        ps1 = disc(b'SYSTEM.CNF;1', b'BOOT = cdrom:\\SLPS_015.10;1', True)
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            new = home / g.NEW
            new.mkdir(parents=True)
            files = {'生化 A.bin': ps1, '生化 A.cue': 'FILE "生化 A.BIN" BINARY\n'.encode('gbk'), 'a.gba': b'', 'b.iso': disc(b'UMD_DATA.BIN;1', b'ULJM-05292|', False),
                     'c.chd': b'MComprHD', 'd.iso': disc(b'SYSTEM.CNF;1', b'BOOT2 = cdrom0:\\SLPS_250.01;1', False), 'e.gba': b'new',
                     'f.gdi': b'1\n3 45000 4 2352 "track 03.bin" 0\n', 'track 03.bin': dreamcast(1, 1)}
            for name, data in files.items():
                (new / name).write_bytes(data)
            (home / 'ROMs/gba').mkdir(parents=True)
            (home / 'ROMs/gba/e.gba').write_bytes(b'old')
            self.assertEqual(g.sort_new(home), ['c.chd', 'e.gba'])  # nothing is replaced
            self.assertEqual(sorted(str(p.relative_to(home / 'ROMs')) for p in (home / 'ROMs').glob('*/*')),
                             ['dreamcast/f.gdi', 'dreamcast/track 03.bin', 'gba/a.gba', 'gba/e.gba', 'ps2/d.iso', 'psp/b.iso',
                              'psx/生化 A.bin', 'psx/生化 A.cue'])
            self.assertEqual((home / 'ROMs/psx/生化 A.cue').read_text(encoding='utf-8'), 'FILE "生化 A.bin" BINARY\n')

    def test_discs_by_content(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            for name, number in (('one.cdi', 1), ('two.cdi', 2), ('half.cdi', 1)):
                (folder / name).write_bytes(dreamcast(number, 2))
            titles = {n: ['X - Y (Japan) (Disc 1)'] for n in ('one.cdi', 'two.cdi')} | {'half.cdi': ['Z (Japan) (Disc 1)']}
            g.group_by_content(folder, folder / 'saves', titles)
            self.assertEqual((folder / 'X - Y.m3u').read_text(), 'X - Y/one.cdi\nX - Y/two.cdi\n')
            self.assertTrue((folder / 'half.cdi').exists())

    def test_one_story_per_disc(self):
        titles = {f'{n}.cue': [f'Biohazard 2 (Japan) (Disc {n}) (X-hen)'] for n in (1, 2)}
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            options, saves = home / '.config/retroarch/config/PCSX-ReARMed', home / '.config/retroarch/saves/PCSX-ReARMed'
            for folder in (options, saves):
                folder.mkdir(parents=True)
            (options / 'PCSX-ReARMed.opt').write_text('a = "b"\npcsx_rearmed_memcard1 = "libretro"\n')
            (saves / '2.srm').touch()  # its saves would be out of reach
            g.share_cards(home, titles)
            self.assertEqual((options / '1.opt').read_text(), 'a = "b"\npcsx_rearmed_memcard1 = "shared"\npcsx_rearmed_memcard2 = "shared"\n')
            self.assertFalse((options / '2.opt').exists())
        named, _ = g.new_names(g.parse(''), list(titles), g.read_table([('Biohazard 2 (Japan)', '生化危机 2')]), titles)
        self.assertEqual([n[0] for n in named.values()], ['生化危机 2 (里昂) / Biohazard 2 (Leon)', '生化危机 2 (克蕾儿) / Biohazard 2 (Claire)'])

    def test_chinese_file_names(self):
        found = g.titles_by_chinese([('Sakura Taisen 1 & 2 (Japan)', '樱花大战 1&2')])
        self.assertEqual(found.get(g.chinese_key('樱花大战1&2 (1代汉化)[简]')), ['Sakura Taisen 1 & 2 (Japan)'])

    def test_wii_controls(self):
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            for name, code in ('Kirby', b'RK5E01'), ('Other', b'RMGJ01'):
                (home / (name + '.wbfs')).write_bytes(b'WBFS'.ljust(0x200, b'\0') + code + bytes(0x400))
            g.set_wii_controls(home, home, ['Kirby.wbfs', 'Other.wbfs'])
            remap = home / '.config/retroarch/config/remaps/dolphin-emu/Kirby.rmp'
            self.assertEqual([p.name for p in remap.parent.iterdir()], ['Kirby.rmp'])
            self.assertIn('input_libretro_device_p1 = "513"\ninput_player1_btn_b = "8"\n', remap.read_text())
            remap.write_text('mine')
            g.set_wii_controls(home, home, ['Kirby.wbfs'])
            self.assertEqual(remap.read_text(), 'mine')

    def test_prepare_and_apply(self):
        def download(source, *_):
            return b'\x89PNG' + source.encode()
        with tempfile.TemporaryDirectory() as t:
            home, cache = Path(t), Path(t) / '.cache/ktr2-games'
            (home / 'ROMs/gba').mkdir(parents=True)
            (home / 'ROMs/gba/Golden Sun.gba').write_bytes(bytes(0xac) + b'AGSE' + bytes(0x400))
            cache.mkdir(parents=True)
            name = 'Nintendo - Game Boy Advance'
            (cache / (name + '.csv')).write_text('Name EN,Name CN\nGolden Sun (USA),黄金太阳\n')
            (cache / (name + '.dat')).write_text('game (\n\tname "Golden Sun (USA)"\n\tserial "AGSE"\n)\n')
            (cache / (name.replace(' ', '_') + '.json')).write_text(json.dumps({'tree': [{'path': 'Named_Boxarts/Golden Sun (USA).png'}]}))
            with mock.patch.object(g, 'download_cover', download):
                self.assertEqual(g.prepare(home), (1, 1, []))
            g.apply(home)
            g.apply(home)
            self.assertIn('黄金太阳 / Golden Sun', (home / 'ES-DE/gamelists/gba/gamelist.xml').read_text())
            self.assertTrue((home / 'ES-DE/downloaded_media/gba/covers/Golden Sun.png').exists())
            self.assertEqual(g.prepare(home), (0, 0, []))


def disc(file, content, raw):
    """A disc image with one file in its root folder."""
    def record(name, sector, length):
        r = bytearray(33) + name + (b'' if len(name) % 2 else b'\0')
        r[0], r[32] = len(r), len(name)
        r[2:6], r[10:14] = struct.pack('<I', sector), struct.pack('<I', length)
        return bytes(r)
    sectors = [b''] * 20
    sectors[16] = (b'\1CD001'.ljust(156, b'\0') + record(b'\0', 18, 2048))
    sectors[18] = record(b'\0', 18, 2048) + record(file, 19, len(content))
    sectors[19] = content
    head = b'\0' + b'\xff' * 10 + b'\0\0\0\0\2' + bytes(8) if raw else b''
    return b''.join(head + s.ljust(2048, b'\0') + bytes(280 if raw else 0) for s in sectors)


def dreamcast(number, count):
    return bytes(5000) + (b'SEGA SEGAKATANA SEGA ENTERPRISES'.ljust(37) + b'GD-ROM%d/%d' % (number, count)).ljust(64) + b'T1240M    V1.003' + bytes(300)


class GameId(unittest.TestCase):
    def test_formats(self):
        gamecube = b'GM8J01'.ljust(0x1c, b'\0') + b'\xc2\x33\x9f\x3d' + bytes(0x4000)
        packed = zlib.compress(gamecube)
        ps1 = b'BOOT = cdrom:\\MGS\\SLPM_862.47;1\r\n'
        files = {'a.gba': (bytes(0xac) + b'AMTE' + bytes(0x400), 'AMTE'), 'b.iso': (gamecube, 'GM8J'),
                 'c.gcz': (struct.pack('<IIQQII', 0xb10bc001, 0, len(packed), len(gamecube), 0x4000, 1)
                           + struct.pack('<QI', 0, 0) + packed, 'GM8J'),
                 'd.wbfs': (b'WBFS'.ljust(0x200, b'\0') + b'RK5E01' + bytes(0x400), 'RK5E'),
                 'e.iso': (disc(b'UMD_DATA.BIN;1', b'ULJM-05086|1', False), 'ULJM-05086'),
                 'f.bin': (disc(b'SYSTEM.CNF;1', ps1, True), 'SLPM-86247'),
                 'g.cue': (b'FILE "f.bin" BINARY\n', 'SLPM-86247'), 'h.m3u': (b'g.cue\n', 'SLPM-86247'),
                 'l.cdi': (dreamcast(1, 2), 'T-1240M'), 'i.iso': (b'', None), 'j.iso': (bytes(0x9000), None), 'k.m3u': (b'missing.cue\n', None)}
        with tempfile.TemporaryDirectory() as t:
            for name, (data, _) in files.items():
                Path(t, name).write_bytes(data)
            for name, (_, code) in files.items():
                self.assertEqual(game_id.read(Path(t, name)), code, name)


if __name__ == '__main__':
    unittest.main()
