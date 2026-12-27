#!/usr/bin/env python3
"""Adds systems to our es_systems.xml whose default emulator in ES-DE is not installed here.

ES-DE only starts the first command of a system, so for PlayStation or NES it would look for a core
that we do not have. The copies made here contain only commands with installed cores.
usage: es_systems.py <ES-DE's es_systems.xml> <folder with cores> <output>
"""
import re
import sys
from pathlib import Path

# Where ES-DE's order is not the best choice for this device.
FIRST = {'psx': 'pcsx_rearmed'} | dict.fromkeys(('cps', 'cps1', 'cps2', 'cps3'), 'fbneo')
# Games come as .cue with .bin files, and ES-DE would list both.
HIDE = {'psx': '.bin .BIN .img .IMG'.split()}


def main():
    theirs, cores, output = map(Path, sys.argv[1:])
    installed = {p.name for p in cores.glob('*_libretro.so')}
    own = Path(__file__).with_suffix('.xml').read_text()
    added = []
    for system in re.findall(r'^    <system>\n.*?^    </system>\n', theirs.read_text(), re.S | re.M):
        name = re.search('<name>(.*?)</name>', system)[1]
        commands = re.findall(r'^ *<command.*?</command>\n', system, re.M)
        core = [m[1] if (m := re.search(r'%CORE_RETROARCH%/([\w-]+\.so)', c)) else None for c in commands]
        usable = [(c, k) for c, k in zip(commands, core) if k in installed]
        if not usable or (core[0] in installed and name not in FIRST) or f'<name>{name}</name>' in own:
            continue
        usable.sort(key=lambda x: x[1] != FIRST.get(name, '') + '_libretro.so')
        start, end = system.index(commands[0]), system.rindex(commands[-1]) + len(commands[-1])
        system = system[:start] + ''.join(c for c, _ in usable) + system[end:]
        added.append(re.sub('(?<=<extension>).*?(?=</extension>)', lambda m: ' '.join(
            e for e in m[0].split() if e not in HIDE.get(name, [])), system))
        print(f'{name}: {usable[0][1]} instead of {core[0]}')
    assert added, 'no system found: has the format of es_systems.xml changed?'
    output.write_text(own.replace('</systemList>', ''.join(added) + '</systemList>'))


main()
