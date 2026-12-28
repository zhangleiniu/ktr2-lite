"""Reads the product code inside a game: SLPS-01160 from discs, GM8J from GameCube, Wii and GBA."""
import re
import struct
import zlib
from pathlib import Path


def read(path):
    """Returns the code, or None if the file has none or its format is not supported (.chd, .cso, archives)."""
    return identify(path)[1]


def identify(path):
    """Returns (system, code, disc) from the content of a file, each None if unknown. `disc` is (number, count)
    and only known for Dreamcast."""
    try:
        return _read(Path(path))
    except (OSError, ValueError, IndexError, KeyError, TypeError, struct.error, zlib.error):
        return None, None, None


def _read(path):
    suffix = path.suffix.lower()
    if suffix == '.m3u':
        first = next(line for line in path.read_text(encoding='utf-8').splitlines() if line.strip() and line[0] != '#')
        return _read(path.parent / first.strip())
    if suffix == '.cue':
        return _read(path.parent / re.search(r'FILE "(.*?)"', path.read_text(encoding='utf-8'))[1])
    if suffix == '.gdi':  # the game is in the last track or the third, which start with the same header
        return _dreamcast(path.parent / re.search(r'^[ \t]*3[ \t]+\d+[ \t]+\d+[ \t]+\d+[ \t]+"?(.*?)"?[ \t]+\d+[ \t]*$', path.read_text(encoding='utf-8'), re.M)[1])
    if suffix == '.cdi':
        return _dreamcast(path)
    with open(path, 'rb') as f:
        head = f.read(0x400)
        if suffix == '.gba':
            return 'gba', _code(head[0xac:0xb0]), None
        if head[:4] == b'WBFS':
            return 'wii', _code(head[0x200:0x204]), None
        if head[:4] == b'\x01\xc0\x0b\xb1':  # GCZ: a table of offsets and one of checksums, then zlib blocks
            size, _, _, blocks = struct.unpack('<QQII', head[8:32])
            f.seek(32 + 12 * blocks)
            start = struct.unpack('<Q', head[32:40])[0]
            block = f.read(min(size, 1 << 20))
            head = block[:32] if start >> 63 else zlib.decompressobj().decompress(block, 32)
        if head[:4] in (b'RVZ\x01', b'WIA\x01'):
            return {1: 'gc', 2: 'wii'}.get(struct.unpack('>I', head[0x48:0x4c])[0]), _code(head[0x58:0x5c]), None
        if head[0x1c:0x20] == b'\xc2\x33\x9f\x3d':
            return 'gc', _code(head[:4]), None
        if head[0x18:0x1c] == b'\x5d\x1c\x9e\xa3':
            return 'wii', _code(head[:4]), None
        return *_disc(f, head), None


def _code(data):
    text = data.decode('ascii')
    return text if re.fullmatch('[A-Z0-9]{4}', text) else None


def _dreamcast(path):
    """The header of the disc is somewhere in the file; T1240M is written T-1240M in the lists."""
    with open(path, 'rb') as f:
        before = b''
        while data := f.read(1 << 22):
            data = before + data
            at = data.find(b'SEGA SEGAKATANA')
            if at >= 0:
                head = (data[at:] + f.read(256))[:256]
                code = re.match(r'[\w-]*', head[0x40:0x4a].decode('ascii'))[0]
                disc = re.search(rb'GD-ROM(\d)/(\d)', head)
                return 'dreamcast', re.match(r'\w+(?:-\d+[A-Z]?\b)?|$', re.sub(r'^T(?=\d)', 'T-', code))[0] or None, \
                    (int(disc[1]), int(disc[2])) if disc else None
            before = data[-256:]
    return None, None, None


def _disc(f, head):
    raw = head[:12] == b'\0' + b'\xff' * 10 + b'\0'  # sectors of 2352 bytes with headers
    size, skip = (2352, 24 if head[15] == 2 else 16) if raw else (2048, 0)

    def content(record):
        sector, length = (struct.unpack('<I', record[i:i + 4])[0] for i in (2, 10))
        data = b''
        for i in range(min(length, 1 << 20) // 2048 + 1):
            f.seek((sector + i) * size + skip)
            data += f.read(2048)
        return data[:length]
    f.seek(16 * size + skip)
    volume = f.read(2048)
    if volume[1:6] != b'CD001':
        return None, None
    folder, files, i = content(volume[156:190]), {}, 0
    while i < len(folder):
        length = folder[i]
        if not length:  # records do not cross sectors
            i = (i // 2048 + 1) * 2048
            continue
        record = folder[i:i + length]
        files[record[33:33 + record[32]].split(b';')[0].upper()] = record
        i += length
    if b'UMD_DATA.BIN' in files:
        return 'psp', content(files[b'UMD_DATA.BIN']).split(b'|')[0].decode('ascii')
    start = content(files[b'SYSTEM.CNF'])
    match = re.search(rb'BOOT2?\s*=.*?([A-Z]{4})_(\d{3})\.(\d\d)', start)
    return 'ps2' if b'BOOT2' in start else 'psx', f'{match[1].decode()}-{match[2].decode()}{match[3].decode()}' if match else None
