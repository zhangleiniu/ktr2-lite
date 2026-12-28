"""Tests the parts of tools/on-device/play.py that need no handheld."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('play', Path(__file__).parents[1] / 'tools/on-device/play.py')
play = importlib.util.module_from_spec(spec)
spec.loader.exec_module(play)


def screen(box):
    """A grey screen with a white box, as play.cells() returns it."""
    w, h = 180, 120
    data = bytearray(b'\x40' * (w * h * 3))
    for y in range(40, 60):
        data[(y * w + box) * 3:(y * w + box + 20) * 3] = b'\xff' * 60
    return play.cells(b'P6 %d %d 255\n' % (w, h) + data)


def step(n, keys, box):
    return dict(n=n, keys=keys, screen=screen(box))


class Play(unittest.TestCase):
    def test_keys_per_step(self):
        self.assertEqual(play.check_keys(['a', 'wait2', 'left', 'a', 'change9', 'a']), ['a', 'wait2', 'left', 'a', 'change9', 'a'])
        with self.assertRaises(play.Refused):
            play.check_keys(['a'] * 5)

    def test_moving_a_cursor_is_a_change(self):
        self.assertEqual(play.advice([step(1, [], 20)], ['left'], screen(40)), [])

    def test_nothing_changed(self):
        self.assertIn('NOTHING CHANGED after a', play.advice([step(1, [], 20)], ['a'], screen(20))[0])

    def test_circle(self):
        steps = [step(1, [], 20), step(2, ['a'], 60)]
        text = play.advice(steps, ['b'], screen(20))[0]
        self.assertIn('SAME SCREEN as after step 1', text)
        self.assertIn('Already tried here: a.', text)

    def test_empty_screen_is_no_circle(self):
        empty = bytes(play.CELLS_X * play.CELLS_Y)
        text = play.advice([dict(n=1, keys=[], screen=empty), step(2, ['a'], 20)], ['a'], empty)
        self.assertEqual(len(text), 1)
        self.assertIn('EMPTY', text[0])

    def test_no_key_reaches_an_ended_game(self):
        with self.assertRaises(play.Refused):
            play.press(['a'], lambda: False)


if __name__ == '__main__':
    unittest.main()
