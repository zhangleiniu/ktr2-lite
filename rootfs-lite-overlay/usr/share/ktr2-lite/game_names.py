"""Sorts copied games into the folders of their systems, gives them a Chinese and an English name and a cover, and
groups games on several discs.

usage: game_names.py <home> list|prepare|apply
"list" only prints. "prepare" downloads covers and writes the names to a file; ktr2-settings runs it after games were
copied. "apply" puts the names into ES-DE's gamelist.xml. ES-DE writes its lists when it ends, so ktr2-lite-client runs
it before ES-DE starts.
Files may have any name: the title is looked up with the product code inside the game (game_id.py), and by the file
name if that fails. <name> becomes "Chinese / English" and <sortname> the English name; names that are Chinese already
and existing covers stay. game_names.csv has priority over the tables of github.com/yingw/rom-name-cn, which are
downloaded because they state no licence, as are the covers of github.com/libretro-thumbnails.
"""
import csv
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import game_id

URL = 'https://raw.githubusercontent.com/yingw/rom-name-cn/master/'
TABLES = {
    'gb': 'Nintendo - Game Boy', 'gbc': 'Nintendo - Game Boy Color', 'gba': 'Nintendo - Game Boy Advance',
    'nes': 'Nintendo - Nintendo Entertainment System', 'famicom': 'Nintendo - Nintendo Entertainment System',
    'snes': 'Nintendo - Super Nintendo Entertainment System', 'sfc': 'Nintendo - Super Nintendo Entertainment System',
    'n64': 'Nintendo - Nintendo 64', 'nds': 'Nintendo - Nintendo DS', 'gc': 'Nintendo - GameCube',
    'wii': 'Nintendo - Wii', 'ps2': 'Sony - PlayStation 2', 'psx': 'Sony - PlayStation', 'psp': 'Sony - PlayStation Portable',
    'dreamcast': 'Sega - Dreamcast', 'genesis': 'Sega - Mega Drive - Genesis', 'gamegear': 'Sega - Game Gear',
    'mastersystem': 'Sega - Master System - Mark III', 'pcengine': 'NEC - PC Engine - TurboGrafx-16', 'wonderswan': 'Bandai - WonderSwan',
    'wonderswancolor': 'Bandai - WonderSwan Color'}
DATABASE = 'https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/'
COVERS = 'https://raw.githubusercontent.com/libretro-thumbnails/{}/master/'
COVER_LIST = 'https://api.github.com/repos/libretro-thumbnails/{}/git/trees/master?recursive=1'
# Systems whose product codes game_id.py can read.
CODES = {'gba': 'no-intro/Nintendo - Game Boy Advance', 'gc': 'redump/Nintendo - GameCube', 'wii': 'redump/Nintendo - Wii',
         'psx': 'redump/Sony - PlayStation', 'ps2': 'redump/Sony - PlayStation 2',
         'psp': 'redump/Sony - PlayStation Portable', 'dreamcast': 'redump/Sega - Dreamcast'}
NEW = '.cache/ktr2-new'  # where transfer.py puts games whose system is to be found out
SUFFIXES = {'.gba': 'gba', '.gb': 'gb', '.gbc': 'gbc', '.nes': 'nes', '.fds': 'nes', '.sfc': 'snes', '.smc': 'snes', '.n64': 'n64',
            '.z64': 'n64', '.v64': 'n64', '.nds': 'nds', '.gcm': 'gc', '.wbfs': 'wii', '.wad': 'wii', '.cso': 'psp', '.cdi': 'dreamcast',
            '.md': 'genesis', '.gen': 'genesis', '.sms': 'mastersystem', '.gg': 'gamegear', '.pce': 'pcengine',
            '.ngp': 'ngp', '.ngc': 'ngpc', '.ws': 'wonderswan', '.wsc': 'wonderswancolor'}
# PlayStation games with one story per disc: the discs stay separate games and share both memory cards.
STORIES = dict.fromkeys(('biohazard2', 'residentevil2', 'biohazard2dualshockver', 'residentevil2dualshockver'),
                        (('里昂', 'Leon'), ('克蕾儿', 'Claire')))
CODE = re.compile(r'\b(S[CL][A-Z]{2}|[UN][CLP][A-Z]{2})[-_. ]?\d{3}', re.I)  # of a disc, in a file name
# How Wii games that are not played with remote and Nunchuk are held; wii.rmp is for the others. The first three
# characters of the code are the same in all regions. The numbers are RetroPad buttons: 8 is A, 0 B, 9 X, 1 Y.
SIDEWAYS = {'device_p1': 513, 'btn_b': 8, 'btn_a': 0, 'btn_y': 0, 'btn_x': 9}  # A is 2; B and X are 1; Y is A
CLASSIC = {'device_p1': 1025, 'btn_b': 8, 'btn_a': 0, 'btn_y': 9, 'btn_x': 1}
WII = dict.fromkeys(('RK5', 'SUK', 'SMN', 'SF8', 'R8P', 'RWL'), SIDEWAYS) | \
    dict.fromkeys(('RSF', 'RMC', 'RSB', 'RMH', 'SX4'), CLASSIC)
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


def chinese_key(name):
    return re.sub(r'\W', '', re.sub(r'[(\[（【].*?[)\]）】]', '', name).replace('&', 'and')).lower()


def titles_by_chinese(rows):
    """Returns {what two spellings of a Chinese name have in common: [English titles]}."""
    found = {}
    for english_name, chinese in rows:
        if is_chinese(chinese):
            found.setdefault(chinese_key(chinese), []).append(english_name)
    return found


def disc_number(titles):
    return next((int(m[1]) for t in titles if (m := re.search(r'\(Disc (\d)\)', t))), None)


def fetch(url, local, days=30):
    """Downloads, unless there is a copy that is not older. An old copy is used if the download fails."""
    if not local.exists() or time.time() - local.stat().st_mtime > days * 86400:
        part = local.with_suffix('.part')
        url = urllib.parse.quote(url, safe=':/?=')
        if subprocess.run(['curl', '-sfL', '--retry', '2', '-m', '90', '-o', part, url]).returncode == 0:
            part.replace(local)
        elif not local.exists():
            raise OSError(f'cannot download {url}')
    return local


def read_codes(text):
    """Returns {product code: [titles]} from a database file of libretro. GC and Wii codes are DL-DOL-GM8J-JPN."""
    found = {}
    for title, code in re.findall(r'^game \(\n\tname "(.*?)"\n(?:\t(?!rom).*\n)*?\tserial "(.*?)"', text, re.M):
        if m := re.match(r'(?:\w+-)?(?:DOL|RVL)-(\w{4})', code):
            code = m[1]
        found.setdefault(re.match(r'\w+(?:-\d+[A-Z]?\b)?', code)[0], []).append(title)
    return found


def tags(title):
    return set(re.findall(r'[\w-]+', ' '.join(re.findall(r'\(([^)]*)\)', title))))


def find_cover(covers, titles, name):
    """Returns the cover of the first of `titles` that has one, or of a game with the same name as the file."""
    byname = {}
    for cover in covers:
        byname.setdefault(key(cover.replace(' _ ', ' & ').replace('_', ' ')), []).append(cover)
    region = tags(titles[0]) if titles else set()
    for title in [*titles, name]:
        if (exact := re.sub(r'[&*/:`<>?\\|"]', '_', title)) in covers:
            return exact
        if same := byname.get(key(title)):
            return min(same, key=lambda c: (-len(tags(c) & (region or {'USA', 'World'})), len(c), c))
    return None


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


def is_chinese(text):
    return bool(re.search(r'[\u4e00-\u9fff]', text))


def english(stem, titles):
    """The file name without tags, or the title from the database if the file name tells nothing."""
    name = re.sub(r'\s+', ' ', re.sub(r'[(\[][^)\]]*[)\]]', '', stem).replace('_', ' ')).strip()
    if titles and (is_chinese(name) or not re.search('[A-Za-z]{3}', name) or CODE.search(stem)):
        name = re.sub(r'\s*\([^)]*\)', '', titles[0])
    return re.sub(r'^(.*?), (The|A|An)\b', r'\2 \1', name) or stem


def new_names(root, files, table, titles={}):
    """Returns ({file: [name, sort name]}, [files without a Chinese name]) for `files` without a Chinese name.
    `titles` holds the titles found by product code."""
    entries = {g.findtext('path'): g for g in root.find('gameList').findall('game')}
    named, unmatched = {}, []
    for file in files:
        game, stem = entries.get('./' + file), Path(file).stem
        old = game.findtext('name') if game is not None else None
        if old and is_chinese(old):
            continue
        chinese = next((table[k] for k in map(key, [stem, *titles.get(file, [])]) if k in table), None)
        name = english(stem, titles.get(file)) if old in (None, stem) else old
        shown = chinese
        if titles.get(file) and not file.endswith('.m3u') and (number := disc_number(titles[file])):
            stories = STORIES.get(key(titles[file][0]), ())
            zh, en = stories[number - 1] if number <= len(stories) else (f'Disc {number}',) * 2
            name = re.sub(r'\s*\bDis[ck] ?\w$', '', name) + f' ({en})'
            shown = chinese and f'{chinese} ({zh})'
        if chinese or name not in (stem, old):
            named[file] = [f'{shown} / {name}' if chinese else name, name]
        if not chinese:
            unmatched.append(file)
    return named, unmatched


def rename(root, names):
    """Puts the names of new_names() into the list."""
    games = root.find('gameList')
    entries = {g.findtext('path'): g for g in games.findall('game')}
    for file, (name, sort) in names.items():
        game = entries.get('./' + file)
        if game is None:
            game = ET.SubElement(games, 'game')
            put(game, 'path', './' + file)
        put(game, 'name', name)
        if not game.findtext('sortname'):
            put(game, 'sortname', sort)


def serialize(root):
    ET.indent(root, '\t')
    return '<?xml version="1.0"?>\n' + ''.join(
        re.sub(r'^\t', '', ET.tostring(e, 'unicode').rstrip(), flags=re.M) + '\n' for e in root)


def missing_covers(home, system, files):
    folder = home / 'ES-DE/downloaded_media' / system / 'covers'
    return [f for f in files if not any(folder.joinpath(f).with_suffix(e).exists() for e in ('.png', '.jpg'))]


def get_covers(home, system, files, titles, cache, other, write):
    """Downloads the covers of `files`. Returns [files without one]. `other` names covers of another system:
    {key: 'Sony - PlayStation 3/Title'}."""
    repository = TABLES[system].replace(' ', '_')
    tree = json.loads(fetch(COVER_LIST.format(repository), cache / (repository + '.json')).read_text())['tree']
    covers = {Path(e['path']).name[:-4] for e in tree if e['path'].startswith('Named_Boxarts/') and e['path'].endswith('.png')}
    unmatched = []
    for file in files:
        stem = Path(file).stem
        source, cover = repository, find_cover(covers, titles.get(file, []), stem)
        if key(stem) in other:
            source, cover = other[key(stem)].split('/')
            source = source.replace(' ', '_')
        if not cover:
            unmatched.append(file)
            continue
        print(f'  cover of {file}: {cover}')
        if write:
            image = home / 'ES-DE/downloaded_media' / system / 'covers' / file
            image.parent.mkdir(parents=True, exist_ok=True)
            try:
                data = download_cover(source, cover, cache)
            except (OSError, UnicodeDecodeError):  # the other games may still work
                unmatched.append(file)
                continue
            image.with_suffix('.new').write_bytes(data)
            image.with_suffix('.new').replace(image.with_suffix('.png'))
    return unmatched


def download_cover(source, cover, cache):
    file = cover + '.png'
    for _ in range(3):
        data = fetch(COVERS.format(source) + 'Named_Boxarts/' + file, cache / 'cover.png', days=0).read_bytes()
        (cache / 'cover.png').unlink()
        if data.startswith(b'\x89PNG'):
            return data
        file = data.decode().strip()  # a link in the repository: the name of another cover
    raise OSError(f'no picture: {cover}')


def game_files(folder):
    """The games ES-DE shows: it skips folders with noload.txt, where the discs of an .m3u are."""
    for path in sorted(folder.iterdir()):
        if path.name.startswith('.'):
            continue
        if path.is_dir() and not (path / 'noload.txt').exists():
            yield from game_files(path)
        elif path.is_file() and path.suffix.lower() in GAMES:
            yield path


def cue_files(cue):
    return re.findall(r'^\s*FILE\s+"(.*?)"', cue.read_text(encoding='utf-8', errors='replace'), re.M)


def fix_cues(folder):
    """Corrects names in a .cue that are not in UTF-8 or differ from the file in upper and lower case."""
    names = {p.name.lower(): p.name for p in folder.iterdir()}
    for cue in folder.glob('*.[cC][uU][eE]'):
        if cue.name.startswith('.'):
            continue
        data = cue.read_bytes()
        found = re.findall(rb'^\s*FILE\s+"(.*?)"', data, re.M)
        fixed = data
        for name in found:
            spellings = [name.decode(c, 'replace').lower() for c in ('utf-8', 'gb18030', 'shift_jis')]
            if len(found) == 1:  # the name may be from before the files were renamed
                spellings += [cue.stem.lower() + '.bin', cue.stem.lower() + '.img']
            real = next((names[s] for s in spellings if s in names), None)
            if real:
                fixed = fixed.replace(b'"' + name + b'"', b'"' + real.encode() + b'"')
        if fixed != data:
            cue.write_bytes(fixed)
            print(f'  corrected {cue.name}')


def sort_new(home):
    """Moves the games in NEW to the folders of their systems. Returns the names of those that stay."""
    folder = home / NEW
    if not folder.is_dir():
        return []
    fix_cues(folder)
    add_cues(folder)
    files = [p for p in sorted(folder.iterdir()) if p.is_file() and not p.name.startswith('.')]
    for path in sorted(files, key=lambda p: p.suffix.lower() not in ('.cue', '.gdi')):  # a .cue takes its files along
        if not path.exists():
            continue
        system = SUFFIXES.get(path.suffix.lower()) or game_id.identify(path)[0]
        if path.suffix.lower() in ('.bin', '.raw', '.m3u'):  # belongs to a file that was not moved
            continue
        parts = [path] + [folder / n for n in disc_files(path)]
        target = home / 'ROMs' / (system or '')
        if not system or not all(p.parent == folder and p.is_file() for p in parts) or any((target / p.name).exists() for p in parts):
            continue
        target.mkdir(parents=True, exist_ok=True)
        for part in parts:
            part.rename(target / part.name)
        print(f'  {path.name}: {system}')
    return [p.name for p in files if p.exists()]


def disc_files(path):
    """The files that a .cue or .gdi names."""
    if path.suffix.lower() == '.gdi':
        return re.findall(r'^[ \t]*\d+[ \t]+\d+[ \t]+\d+[ \t]+\d+[ \t]+"?(.*?)"?[ \t]+\d+[ \t]*$', path.read_text(encoding='utf-8', errors='replace'), re.M)
    return cue_files(path) if path.suffix.lower() == '.cue' else []


def add_cues(folder):
    """Writes the .cue that is missing next to a .bin or .img, because ES-DE shows only the .cue."""
    known = {name for cue in folder.glob('*.[cC][uU][eE]') for name in cue_files(cue)}
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in ('.bin', '.img') or path.name in known or path.with_suffix('.cue').exists() \
                or path.name.startswith('.') or path.with_suffix('.ccd').exists() or re.search(r'\(Track', path.name):
            continue
        with open(path, 'rb') as f:
            head = f.read(16)
        if head[:12] == b'\0' + b'\xff' * 10 + b'\0' and head[15] in (1, 2):
            path.with_suffix('.cue').write_text(f'FILE "{path.name}" BINARY\n  TRACK 01 MODE{head[15]}/2352\n    INDEX 01 00:00:00\n')
            print(f'  wrote {path.stem}.cue')


def group_discs(folder, saves):
    """Moves the discs of one game into a folder that ES-DE skips and writes an .m3u with them. Games that were
    played are left alone, because saves are found by the name of the file."""
    games = {}
    for path in sorted(folder.iterdir()):
        match = re.fullmatch(r'(.*?)[\s_-]*[(\[]?\bDis[ck][\s_-]*([1-9A-H])\b[)\]]?(.*)', path.stem, re.I)
        if match and path.is_file() and path.suffix.lower() in ('.cue', '.chd', '.iso', '.gcm', '.rvz', '.gcz', '.ciso', '.cdi'):
            number = match[2].upper()
            title = re.sub(r'[\s_-]+$', '', re.sub(r'\s*\([^)]*\)', '', match[1] + match[3])) or match[1]
            games.setdefault((title, path.suffix), {})[int(number) if number.isdigit() else ord(number) - 64] = path
    played = {p.stem for p in saves.rglob('*') if p.is_file()}
    for (title, suffix), discs in games.items():
        order = [discs[n] for n in sorted(discs)]
        if len(discs) < 2 or sorted(discs) != list(range(1, len(discs) + 1)) \
                or not title or key(title) in STORIES or any(p.stem in played for p in order):
            continue
        move_discs(folder, title, order)


def group_by_content(folder, saves, titles):
    """Like group_discs(), for discs whose file names do not tell the number."""
    games, played = {}, {p.stem for p in saves.rglob('*') if p.is_file()}
    for path in sorted(folder.iterdir()):
        found = titles.get(path.name)
        if not found or path.suffix.lower() not in ('.cue', '.cdi') or path.stem in played:
            continue
        disc = game_id.identify(path)[2]
        number, count = disc or (disc_number(found), None)
        if number and key(found[0]) not in STORIES:
            title = re.sub(r'[/\\:*?"<>|]', '_', re.sub(r'\s*\([^)]*\)', '', found[0]))
            games.setdefault((title, frozenset(tags(found[0]) - set('123456789')), count), {}).setdefault(number, []).append(path)
    for (title, _, count), discs in games.items():
        # Without a count, a missing last disc cannot be noticed; it can be added to the .m3u by hand.
        if len(discs) > 1 and sorted(discs) == list(range(1, (count or len(discs)) + 1)) and all(len(d) == 1 for d in discs.values()):
            move_discs(folder, title, [discs[n][0] for n in sorted(discs)])


def move_discs(folder, title, order):
    """Moves the discs into a folder that ES-DE skips and writes an .m3u with them."""
    target = folder / title
    if target.exists() or (folder / (title + '.m3u')).exists():
        return
    parts = [folder / name for p in order if p.suffix.lower() == '.cue' for name in cue_files(p)]
    if any('/' in str(p.relative_to(folder)) or not p.is_file() for p in parts) or len(set(parts)) != len(parts):
        return
    target.mkdir()
    (folder / (title + '.m3u')).write_text(''.join(f'{title}/{p.name}\n' for p in order), encoding='utf-8')
    for path in [*order, *parts]:
        path.rename(target / path.name)
    (target / 'noload.txt').touch()
    print(f'  {title}: {len(order)} discs')


def share_cards(home, titles):
    """Lets the discs of a game in STORIES use the same memory card, unless they were played or have options."""
    options = home / '.config/retroarch/config/PCSX-ReARMed'
    for file, found in titles.items():
        stem = Path(file).stem
        target = options / (stem + '.opt')
        if not found or key(found[0]) not in STORIES or target.exists() \
                or (home / '.config/retroarch/saves/PCSX-ReARMed' / (stem + '.srm')).exists():
            continue
        default = options / 'PCSX-ReARMed.opt'  # options of a game replace those of the core
        lines = [l for l in (default.read_text().splitlines() if default.exists() else []) if not l.startswith('pcsx_rearmed_memcard')]
        options.mkdir(parents=True, exist_ok=True)
        target.write_text('\n'.join([*lines, 'pcsx_rearmed_memcard1 = "shared"', 'pcsx_rearmed_memcard2 = "shared"', '']))
        print(f'  shared memory cards: {file}')


def set_wii_controls(home, folder, files):
    """Writes the remap file of a game in WII, unless it has one."""
    for file in files:
        target = home / '.config/retroarch/config/remaps/dolphin-emu' / (Path(file).stem + '.rmp')
        buttons = None if target.exists() else WII.get((game_id.read(folder / file) or '')[:3])
        if buttons:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(''.join('input_{}{} = "{}"\n'.format('libretro_' if k == 'device_p1' else 'player1_', k, v)
                                      for k, v in buttons.items()))
            print(f'  controls of {file}')


def read_list(home, system):
    path = home / 'ES-DE/gamelists' / system / 'gamelist.xml'
    return parse(path.read_text(encoding='utf-8') if path.exists() else '')


def prepare(home, write=True):
    """Returns the numbers of new names and covers, and the games for which something was not found."""
    home, cache = Path(home), Path(home) / '.cache/ktr2-games'
    cache.mkdir(parents=True, exist_ok=True)
    saves = home / '.config/retroarch/saves'
    if write:
        print(f'unsorted: {len(sort_new(home))}')
    with open(Path(__file__).with_name('game_names.csv'), encoding='utf-8') as f:
        own = list(csv.reader(f))[1:]
    names, covers, unmatched = {}, 0, []
    for folder in sorted(p for p in (home / 'ROMs').iterdir() if p.is_dir() and p.name in TABLES):
        system = folder.name
        if write and system == 'psx':
            fix_cues(folder)
            add_cues(folder)
        if write and system in ('psx', 'gc', 'dreamcast'):
            group_discs(folder, saves)
        files = [str(p.relative_to(folder)) for p in game_files(folder)]
        if write and system == 'wii':
            set_wii_controls(home, folder, files)
        root = read_list(home, system)
        unnamed, uncovered = list(new_names(root, files, {'': ''})[1]), missing_covers(home, system, files)
        if not unnamed and not uncovered:
            continue
        table, codes, titles, rows = {}, {}, {}, []
        if system != 'ps2':  # there is no table for PlayStation 2
            local = fetch(URL + TABLES[system] + '.csv', cache / (TABLES[system] + '.csv'))
            with open(local, encoding='utf-8-sig') as f:
                rows = [row[:2] for row in list(csv.reader(f))[1:] if len(row) > 1]
            table = read_table(rows)
        table.update(read_table(row[1:3] for row in own if row[0] == system))
        if system in CODES:
            codes = read_codes(fetch(DATABASE + CODES[system] + '.dat', cache / (TABLES[system] + '.dat')).read_text(encoding='utf-8'))
            for file in {*unnamed, *uncovered}:
                _, code, disc = game_id.identify(folder / file)
                titles[file] = sorted(codes.get(code, []), key=lambda t: (len(t), t))
                if disc:  # the discs have the same code
                    titles[file].sort(key=lambda t: f'(Disc {disc[0]})' not in t)
        by_chinese = titles_by_chinese(rows)
        for file in {*unnamed, *uncovered}:
            if not titles.get(file):
                titles[file] = by_chinese.get(chinese_key(Path(file).stem), []) if is_chinese(file) else []
        if write and system == 'psx':
            share_cards(home, titles)
        if write and system in ('psx', 'dreamcast'):
            group_by_content(folder, saves, titles)
            files = [str(p.relative_to(folder)) for p in game_files(folder)]
            for file in files:
                if file.endswith('.m3u') and file not in titles:
                    first = (folder / file).read_text(encoding='utf-8').splitlines()[0]
                    titles[file] = titles.get(Path(first).name, [])
            unnamed, uncovered = new_names(root, files, {'': ''})[1], missing_covers(home, system, files)
        print(system)
        names[system], no_name = new_names(root, unnamed, table, titles)
        print(''.join(f'  {file}: {name}\n' for file, (name, _) in names[system].items()), end='')
        other = {key(row[1]): row[3] for row in own if row[0] == system and len(row) > 3 and row[3]}
        try:
            no_cover = get_covers(home, system, uncovered, titles, cache, other, write) if uncovered else []
        except (OSError, ValueError):  # no list of covers
            no_cover = uncovered
        covers += len(uncovered) - len(no_cover)
        print(''.join(f'  NO NAME: {f}\n' for f in no_name) + ''.join(f'  NO COVER: {f}\n' for f in no_cover), end='')
        unmatched += sorted({*no_name, *no_cover})
    names = {system: n for system, n in names.items() if n}
    if write and names:
        new = cache / 'names.new'
        new.write_text(json.dumps(names, ensure_ascii=False), encoding='utf-8')
        new.replace(cache / 'names.json')
    return sum(map(len, names.values())), covers, unmatched


def apply(home):
    """Only while ES-DE does not run. The lists from before are kept in gamelists.before."""
    home = Path(home)
    pending, lists = home / '.cache/ktr2-games/names.json', home / 'ES-DE/gamelists'
    if not pending.exists():
        return
    names = json.loads(pending.read_text(encoding='utf-8'))
    pending.unlink()  # not tried again if something is wrong with it
    lists.mkdir(parents=True, exist_ok=True)
    before = lists.with_name('gamelists.before')
    shutil.rmtree(before, ignore_errors=True)
    shutil.copytree(lists, before)
    for system, new in names.items():
        root = read_list(home, system)
        rename(root, new)
        (lists / system).mkdir(exist_ok=True)
        target = lists / system / 'gamelist.xml'
        target.with_suffix('.new').write_text(serialize(root), encoding='utf-8')
        target.with_suffix('.new').replace(target)


if __name__ == '__main__':
    if sys.argv[2] == 'apply':
        apply(sys.argv[1])
    else:
        print('{} names, {} covers, not found: {}'.format(*prepare(sys.argv[1], sys.argv[2] == 'prepare')))
