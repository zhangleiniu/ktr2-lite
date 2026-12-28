"""Tests tools/build/es_systems.py: games must start with a core that is installed. Run with tests/run.sh."""
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / 'downloads/es-de-3.5.0-source.tar.gz'
INSTALLED = {f'{c}_libretro.so' for c in json.loads((REPO / 'downloads.lock.json').read_text())['cores']['sha256']}


def commands(xml):
    """The cores of each system in ES-DE's order; None for other emulators."""
    systems = {}
    for system in re.findall(r'<system>.*?</system>', xml, re.S):
        found = re.findall(r'<command.*?>(.*?)</command>', system)
        cores = [re.search(r'%CORE_RETROARCH%/([\w-]+\.so)', c) for c in found]
        systems[re.search('<name>(.*?)</name>', system)[1]] = [m and m[1] for m in cores]
    return systems


def generate(theirs, installed):
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / 'cores').mkdir()
        for core in installed:
            (folder / 'cores' / core).touch()
        (folder / 'in.xml').write_text(theirs)
        subprocess.run([sys.executable, REPO / 'tools/build/es_systems.py', folder / 'in.xml', folder / 'cores',
                        folder / 'out.xml'], check=True, stdout=subprocess.DEVNULL)
        return (folder / 'out.xml').read_text()


def system(name, *cores):
    lines = ''.join(f'        <command label="{c}">%EMULATOR_RETROARCH% -L %CORE_RETROARCH%/{c}_libretro.so %ROM%</command>\n'
                    for c in cores)
    return (f'    <system>\n        <name>{name}</name>\n        <extension>.a .bin</extension>\n{lines}'
            '    </system>\n')


class Rules(unittest.TestCase):
    def test_only_systems_that_need_it(self):
        out = commands(generate('<systemList>\n' + system('default_missing', 'no', 'yes') + system('default_there', 'yes', 'no')
                                + system('none_there', 'no') + '</systemList>\n', ['yes_libretro.so']))
        self.assertEqual(out.pop('default_missing'), ['yes_libretro.so'])
        self.assertEqual(set(out), {'settings', 'ps2'})  # ES-DE's own entries are used for the others


@unittest.skipUnless(SOURCE.exists(), 'needs the source of ES-DE in downloads/')
class RealList(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        used = re.search(r'^systems=(systems/\S+)$', (REPO / 'tools/build/lite-root.sh').read_text(), re.M)
        cls.used, files = used and used[1], {}
        with tarfile.open(SOURCE) as tar:
            for member in tar:
                name = member.name.partition('/')[2]
                if name == 'es-app/src/SystemData.cpp' or re.fullmatch(r'resources/systems/\w+/es_systems.xml', name):
                    files[name] = tar.extractfile(member).read().decode()
        # The file that ES-DE compiled for ARM64 Linux reads.
        cls.read = re.search(r'defined\(LINUX_AARCH64\)\s+path =\s+[^;]*?":/(systems/\w+/es_systems.xml)"',
                             files['es-app/src/SystemData.cpp'])[1]
        cls.theirs = files['resources/' + cls.read]

    def test_the_build_uses_the_list_that_es_de_reads(self):
        self.assertEqual(self.used, self.read)

    def test_every_default_core_is_installed(self):
        # ES-DE replaces its own entry of a system by ours.
        systems = commands(self.theirs) | commands(generate(self.theirs, INSTALLED))
        playable = {n: c for n, c in systems.items() if INSTALLED & set(c)}
        self.assertGreater(len(playable), 40)
        self.assertEqual({n: c[0] for n, c in playable.items() if c[0] not in INSTALLED}, {})


if __name__ == '__main__':
    unittest.main()
