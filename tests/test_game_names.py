import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/on-device'))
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
        for _ in range(2):
            named, unmatched = g.rename(root, files, self.table)
            text = g.serialize(root)
            root = g.parse(text)
        self.assertEqual(named[0], '黄金太阳 / Golden Sun')
        self.assertEqual(unmatched, ['Homebrew & more.gba'])
        self.assertEqual(text.count('<game>'), 2)
        for part in ('<playcount>3</playcount>', '<sortname>Golden Sun</sortname>', '<label>mGBA</label>'):
            self.assertIn(part, text)

    def test_missing_list(self):
        self.assertEqual(len(g.parse('').findall('gameList')), 1)


if __name__ == '__main__':
    unittest.main()
