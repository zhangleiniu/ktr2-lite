#!/usr/bin/env python3
"""Replaces /init in an init_boot image. Runs in the container started by build-init-boot.sh.
usage: init_boot.py <image> <init> <output>
"""
import hashlib
import struct
import subprocess
import sys
from pathlib import Path


def replace_init(cpio, init):
    """Returns the cpio archive with the contents of /init replaced."""
    out, pos, replaced = bytearray(), 0, 0
    while cpio[pos:pos + 6] == b'070701':
        fields = [int(cpio[pos + 6 + 8 * i:pos + 14 + 8 * i], 16) for i in range(13)]
        size, name_size = fields[6], fields[11]
        name = cpio[pos + 110:pos + 109 + name_size].decode()
        data = pos + 110 + name_size + 3 & ~3
        end = data + size + 3 & ~3
        if name in ('init', './init'):
            fields[6] = len(init)
            entry = b'070701' + b''.join(b'%08X' % f for f in fields) + cpio[pos + 110:pos + 110 + name_size]
            out += entry + bytes(-len(entry) % 4) + init + bytes(-len(init) % 4)
            replaced += 1
        else:
            out += cpio[pos:end]
        pos = end
        if name == 'TRAILER!!!':
            break
    assert replaced == 1, 'no /init in the image'
    return bytes(out + (cpio[pos:] if any(cpio[pos:]) else bytes(-len(out) % 512)))


def lz4(data, *options):
    return subprocess.run(['lz4', *options], input=data, stdout=subprocess.PIPE, check=True).stdout


def main():
    image, init, output = map(Path, sys.argv[1:])
    old = image.read_bytes()
    assert old[:8] == b'ANDROID!' and len(old) == 8 << 20
    size, = struct.unpack_from('<I', old, 12)
    end, = struct.unpack_from('>Q', old, len(old) - 64 + 12)  # original size, from the AVB footer
    cpio = replace_init(lz4(old[4096:4096 + size], '-dc'), init.read_bytes())
    packed = lz4(cpio, '-l', '-12', '-c')
    assert lz4(packed, '-dc') == cpio
    assert 4096 + len(packed) <= end, 'the new ramdisk is too large'
    new = bytearray(old)
    new[4096:end] = bytes(end - 4096)
    new[4096:4096 + len(packed)] = packed
    struct.pack_into('<I', new, 12, len(packed))
    output.write_bytes(new)
    print(hashlib.sha256(new).hexdigest(), output.name)


if __name__ == '__main__':
    main()
