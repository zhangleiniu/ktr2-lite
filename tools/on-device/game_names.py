"""Shows games in ES-DE with a Chinese and an English name. Started by game-names.sh.

usage: game_names.py <folder with ROMs> <folder with gamelists> <folder for downloads> [--write]
Only gamelist.xml changes: <name> becomes "Chinese / English" and <sortname> the English name. ROM files keep
their names. Games without a certain match are listed and left alone. game_names.csv has priority over the
tables of github.com/yingw/rom-name-cn, which are downloaded because they state no licence.
"""
import csv
import os
import re
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

URL = 'https://raw.githubusercontent.com/yingw/rom-name-cn/master/'
TABLES = {
    'gb': 'Nintendo - Game Boy', 'gbc': 'Nintendo - Game Boy Color', 'gba': 'Nintendo - Game Boy Advance',
    'nes': 'Nintendo - Nintendo Entertainment System', 'famicom': 'Nintendo - Nintendo Entertainment System',
    'snes': 'Nintendo - Super Nintendo Entertainment System', 'sfc': 'Nintendo - Super Nintendo Entertainment System',
    'n64': 'Nintendo - Nintendo 64', 'nds': 'Nintendo - Nintendo DS', 'gc': 'Nintendo - GameCube',
    'wii': 'Nintendo - Wii', 'psx': 'Sony - PlayStation', 'psp': 'Sony - PlayStation Portable',
    'pcengine': 'NEC - PC Engine - TurboGrafx-16', 'wonderswan': 'Bandai - WonderSwan',
    'wonderswancolor': 'Bandai - WonderSwan Color'}
GAMES = set('''.7z .zip .gb .gbc .gba .nes .fds .sfc .smc .n64 .z64 .v64 .nds .iso .gcm .rvz .gcz .ciso .wbfs .wad
               .cue .chd .pbp .cso .m3u .gdi .cdi .md .gen .sms .gg .pce .ws .wsc'''.split())


def key(name):
    """What two spellings of one title have in common."""
    name = re.sub(r'\s*[(\[][^)\]]*[)\]]', '', name).lower().replace('&', ' and ')
    words = re.findall(r'\w+', re.sub(r"['’.]", '', name))
    return ''.join(w for w in words if w != 'the')


def read_table(rows):
    """Returns {key: Chinese name} from (English, Chinese) rows; the most frequent name wins."""
    found = {}
    for english, chinese in rows:
        if re.search(r'[\u4e00-\u9fff]', chinese) and key(english):
            found.setdefault(key(english), Counter())[chinese.strip()] += 1
    return {k: names.most_common(1)[0][0] for k, names in found.items()}


def parse(text):
    # ES-DE can write <alternativeEmulator> next to <gameList>, so there may be two top elements.
    root = ET.fromstring('<r>' + re.sub(r'<\?xml.*?\?>', '', text) + '</r>')
    if root.find('gameList') is None:
        ET.SubElement(root, 'gameList')
    return root


def put(game, tag, text):
    element = game.find(tag)
    if element is None:
        element = ET.SubElement(game, tag)
    element.text = text


def rename(root, files, table):
    """Changes the entries of `files` (relative paths) in place. Returns (named, unmatched)."""
    games = root.find('gameList')
    entries = {g.findtext('path'): g for g in games.findall('game')}
    named, unmatched = [], []
    for file in files:
        stem = Path(file).stem
        chinese = table.get(key(stem))
        if not chinese:
            unmatched.append(file)
            continue
        game = entries.get('./' + file)
        if game is None:
            game = ET.SubElement(games, 'game')
            put(game, 'path', './' + file)
        old = game.findtext('name') or stem
        if not re.search(r'[\u4e00-\u9fff]', old): # keep names that already are Chinese
            put(game, 'name', f'{chinese} / {old}')
            if not game.findtext('sortname'):
                put(game, 'sortname', old)
        named.append(game.findtext('name'))
    return named, unmatched


def serialize(root):
    ET.indent(root, '\t')
    return '<?xml version="1.0"?>\n' + ''.join(
        re.sub(r'^\t', '', ET.tostring(e, 'unicode').rstrip(), flags=re.M) + '\n' for e in root)


def main(roms, lists, cache, write=False):
    with open(Path(__file__).with_name('game_names.csv'), encoding='utf-8') as f:
        own = list(csv.reader(f))[1:]
    for folder in sorted(p for p in Path(roms).iterdir() if p.is_dir()):
        system = folder.name
        extra = [row[1:] for row in own if row[0] == system]
        if system not in TABLES and not extra:
            continue
        files = sorted(str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file() and p.suffix.lower() in GAMES)
        if not files:
            continue
        table = {}
        if system in TABLES:
            local = Path(cache) / (TABLES[system] + '.csv')
            if not local.exists():
                part = local.with_suffix('.part')
                subprocess.run(['curl', '-sfL', '-m', '40', '-o', part, URL + urllib.parse.quote(local.name)], check=True)
                part.rename(local)
            with open(local, encoding='utf-8-sig') as f:
                table = read_table(row[:2] for row in list(csv.reader(f))[1:] if len(row) > 1)
        table.update(read_table(extra))
        target = Path(lists) / system / 'gamelist.xml'
        root = parse(target.read_text(encoding='utf-8') if target.exists() else '')
        named, unmatched = rename(root, files, table)
        print(f'{system}: {len(named)} of {len(files)}')
        print(''.join(f'  {n}\n' for n in named) + ''.join(f'  NO MATCH: {n}\n' for n in unmatched), end='')
        if write and named:
            target.parent.mkdir(exist_ok=True)
            new = target.with_suffix('.new')
            new.write_text(serialize(root), encoding='utf-8')
            if os.geteuid() == 0:
                owner = Path(lists).stat()
                for path in (target.parent, new):
                    os.chown(path, owner.st_uid, owner.st_gid)
            new.replace(target)


if __name__ == '__main__':
    main(*sys.argv[1:4], write='--write' in sys.argv[4:])
