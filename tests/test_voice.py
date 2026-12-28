#!/usr/bin/env python3
"""Tests that ktr2-voice finds what it uses of ktr2-settings, without a display. Run with tests/run.sh."""
import ast
import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('settings', str(REPO / 'rootfs-lite-overlay/usr/bin/ktr2-settings'))
settings = importlib.util.module_from_spec(importlib.util.spec_from_loader('settings', loader))
loader.exec_module(settings)
TREE = ast.parse((REPO / 'src/voice/ktr2-voice').read_text(encoding='utf-8'))


def attributes(tree, name):
    """Those used of a variable, split into read and assigned ones."""
    found = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == name]
    return {n.attr for n in found if isinstance(n.ctx, ast.Load)}, {n.attr for n in found if isinstance(n.ctx, ast.Store)}


class SettingsProgram(unittest.TestCase):
    def test_has_the_names_that_are_used(self):
        used, _ = attributes(TREE, 'K')
        self.assertLessEqual({'Display', 'libraries', 'rgb'}, used)
        for name in sorted(used):
            self.assertTrue(hasattr(settings, name), name)

    def test_display_has_what_the_bar_inherits(self):
        bar = next(n for n in ast.walk(TREE) if isinstance(n, ast.ClassDef) and n.name == 'Bar')
        read, assigned = attributes(bar, 'self')
        inherited = read - assigned - {n.name for n in bar.body if isinstance(n, ast.FunctionDef)}
        self.assertLessEqual({'open_fonts', 'text', 'box'}, inherited)
        # "fonts" is assigned by open_fonts, and the drawing of Display needs the other two.
        self.assertLessEqual({'cache', 'colors'}, assigned)
        for name in sorted(inherited):
            self.assertTrue(hasattr(settings.Display, name), name)


if __name__ == '__main__':
    unittest.main()
