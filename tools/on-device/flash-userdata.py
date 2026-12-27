#!/usr/bin/env python3
"""Writes a system image to the userdata partition from the running system, then restarts.

Started by flash-userdata.sh inside the trial root. That root lies in the data area, behind the part
that is written, so this program does not overwrite itself. Everything is checked before the first
write. The programs of the running system lie in the part that is written: they are locked in memory.
The first block group, with the superblock, is written last.

usage: flash-userdata.py <image.simg> <sha256> <device> check|write
"""
import ctypes
import glob
import hashlib
import mmap
import os
import re
import struct
import sys
import time

BLOCK = 4096
SIZE = 4 << 30        # ROOT_BYTES in ktr2-storage
HEAD = 128 << 20      # the first block group
PIECE = 4 << 20
libc = ctypes.CDLL(None, use_errno=True)


def say(text):
    print(text, flush=True)


def require(ok, reason):
    if not ok:
        sys.exit(f'refused, nothing was written: {reason}')


def read_chunks(path):
    """Returns (offset in the partition, length, position in the file or None for zeros)."""
    chunks, offset, size = [], 0, os.path.getsize(path)
    with open(path, 'rb') as file:
        magic, major, _, header, chunk_header, block, blocks, count, _ = struct.unpack('<IHHHHIIII', file.read(28))
        require((magic, major, header, chunk_header, block, blocks * block) == (0xED26FF3A, 1, 28, 12, BLOCK, SIZE),
                'not an image made by build-image.sh')
        for _ in range(count):
            kind, _, length, total = struct.unpack('<HHII', file.read(12))
            length *= BLOCK
            if kind == 0xCAC1:
                require(total == 12 + length, 'damaged image')
                chunks.append((offset, length, file.tell()))
            else:
                require(kind == 0xCAC2 and total == 16 and file.read(4) == bytes(4), 'unexpected chunk')
                file.seek(-4, 1)
                chunks.append((offset, length, None))
            file.seek(total - 12, 1)
            offset += length
        require(offset == SIZE and file.tell() == size, 'incomplete image')
    return chunks


def pieces(chunks, start, end):
    """Splits the chunks between two offsets into pieces of at most PIECE bytes."""
    for offset, length, position in chunks:
        a, b = max(offset, start), min(offset + length, end)
        while a < b:
            n = min(PIECE, b - a)
            yield a, n, None if position is None else position + a - offset
            a += n


def content(image, n, position):
    if position is None:
        return bytes(n)
    data = os.pread(image, n, position)
    assert len(data) == n
    return data


def lock_running_programs(device):
    """Keeps the files that running programs have mapped from the device in memory."""
    wanted, locked = os.stat(device).st_rdev, 0
    seen = set()
    for maps in glob.glob('/proc/[0-9]*/maps'):
        pid = maps.split('/')[2]
        try:
            lines = open(maps).read().splitlines()
        except OSError:
            continue
        for line in lines:
            fields = line.split(None, 5)
            if len(fields) < 6 or not fields[5].startswith('/'):
                continue
            major, minor = (int(x, 16) for x in fields[3].split(':'))
            if os.makedev(major, minor) != wanted or fields[4] in seen:
                continue
            seen.add(fields[4])
            try:
                fd = os.open(f'/proc/{pid}/map_files/{fields[0]}', os.O_RDONLY)
            except OSError:
                continue
            size = os.fstat(fd).st_size
            address = libc.mmap(None, ctypes.c_size_t(size), 1, 1, fd, ctypes.c_long(0))
            require(address != ctypes.c_void_p(-1).value, 'mmap failed')
            require(libc.mlock(ctypes.c_void_p(address), ctypes.c_size_t(size)) == 0, 'mlock failed')
            os.close(fd)
            locked += size
    return len(seen), locked


def verify(device, image, chunks, start, end):
    """Compares with the storage itself, not with the page cache. Returns the pieces that differ."""
    direct = os.open(device, os.O_RDONLY | os.O_DIRECT)
    buffer = mmap.mmap(-1, PIECE)  # aligned, as O_DIRECT needs
    wrong = []
    for offset, n, position in pieces(chunks, start, end):
        got = os.preadv(direct, [memoryview(buffer)[:n]], offset)
        if got != n or buffer[:n] != content(image, n, position):
            wrong.append((offset, n, position))
    os.close(direct)
    return wrong


def write(target, image, todo):
    done = 0
    for offset, n, position in todo:
        data = memoryview(content(image, n, position))
        while data:
            written = os.pwrite(target, data, offset)
            data, offset = data[written:], offset + written
        done += n
        if done % (512 << 20) < n:
            os.fsync(target)
            say(f'  {done >> 20} MiB')
    os.fsync(target)


def main():
    path, digest, device, mode = sys.argv[1:]
    require(mode in ('check', 'write'), 'mode')
    with open(path, 'rb') as file:
        require(hashlib.file_digest(file, 'sha256').hexdigest() == digest, 'wrong hash')
    chunks = read_chunks(path)
    require(os.stat(path).st_dev != os.stat(device).st_rdev and os.stat(__file__).st_dev != os.stat(device).st_rdev
            and os.stat(sys.executable).st_dev != os.stat(device).st_rdev, 'the program or the image is on the target')
    libc.mmap.restype = ctypes.c_void_p
    require(libc.mlockall(1) == 0, 'mlockall failed')  # what this program has mapped so far
    count, size = lock_running_programs(device)
    say(f'image is valid; {count} files of the running system locked in memory, {size >> 20} MiB')
    image = os.open(path, os.O_RDONLY)
    if mode == 'check':
        say('check only: nothing was written')
        return
    target = os.open(device, os.O_WRONLY)
    say('WRITING. Do not switch off.')
    for start, end in ((HEAD, SIZE), (0, HEAD)):
        todo = list(pieces(chunks, start, end))
        for attempt in range(4):
            write(target, image, todo)
            todo = verify(device, image, chunks, start, end)
            if not todo:
                break
            say(f'  {len(todo)} pieces differ, writing them again')
        else:
            sys.exit('FAILED: the partition is damaged. Leave the device on, do not restart, and run this again.')
    say('WRITTEN-AND-VERIFIED')
    if os.environ.get('NO_RESTART'):
        return
    say('restarting')
    time.sleep(1)
    # A regular restart shuts the drivers down. After a forced one, Wi-Fi did not start.
    libc.reboot(0x01234567)
    with open('/proc/sysrq-trigger', 'w') as file:
        file.write('b')


if __name__ == '__main__':
    main()
