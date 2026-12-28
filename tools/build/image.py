#!/usr/bin/env python3
"""Makes the image for the userdata partition from /work/rootfs. Runs in the container started by
build-image.sh. Reads the root password from standard input; an empty one keeps the console locked.
With --release the image gets no password and no factory modules, so that it can be shared.

The image has 4 GiB. The device uses the rest of the partition for data, see ktr2-storage.
"""
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path('/work/rootfs')
COPY = Path('/work/image-root')
RAW = Path('/work/rootfs.ext4')
OUT = Path('/out/userdata.simg')
SIZE = 4 << 30  # ROOT_BYTES in ktr2-storage must be the same
BLOCK = 4096
MAX_RAW = 16384  # 64 MiB; upstream's images use this limit and work with SP Flash Tool
ZERO = bytes(BLOCK)


def run(*command, **options):
    return subprocess.run(command, check=True, **options)


def set_password(password):
    shadow = COPY / 'etc/shadow'
    if password:
        value = run('openssl', 'passwd', '-6', '-stdin', input=password, text=True, stdout=subprocess.PIPE).stdout.strip()
    else:
        value = '!'
        (COPY / 'etc/ktr2-local-login').write_text('disabled\n')
    text, count = re.subn(r'^root:[^:]*:', lambda _: f'root:{value}:', shadow.read_text(), flags=re.M)
    assert count == 1
    shadow.write_text(text)
    (COPY / 'etc/shadow-').unlink(missing_ok=True)


def make_shareable():
    """Removes what must not be published and checks the rest."""
    for name in ('mmqos-mt6878.ko', 'sec-rng.ko'):  # ktr2-factory-modules takes them from the device
        for module in COPY.glob(f'usr/lib/modules/*/extra/{name}'):
            module.unlink()
    for log in (COPY / 'var/log').glob('*'):  # from upstream's build; the device mounts its own directory here
        if log.is_file():
            log.unlink()
    accounts = [line.split(':') for line in (COPY / 'etc/shadow').read_text().splitlines()]
    assert all(a[1][:1] in ('!', '*') for a in accounts), 'an account has a password'
    assert (COPY / 'etc/ktr2-local-login').read_text() == 'disabled\n'
    private = [p for d in ('etc/NetworkManager/system-connections', 'etc/netplan', 'root/.ssh', 'home', 'var/log', 'etc/ssh')
               for p in (COPY / d).rglob('*') if p.is_file() and p.name != 'ssh_config']
    assert not private, f'unexpected files: {private}'


def write_sparse(raw, target):
    """Writes an Android sparse image with raw and zero-fill chunks, like upstream's."""
    chunks = 0
    with open(raw, 'rb') as source, open(target, 'wb') as out:
        out.write(bytes(28))
        run_blocks, buffer = 0, bytearray()  # at most one of them is not empty

        def flush():
            nonlocal run_blocks, chunks
            if run_blocks:
                out.write(struct.pack('<HHIII', 0xCAC2, 0, run_blocks, 16, 0))
                chunks, run_blocks = chunks + 1, 0
            if buffer:
                out.write(struct.pack('<HHII', 0xCAC1, 0, len(buffer) // BLOCK, 12 + len(buffer)))
                out.write(buffer)
                buffer.clear()
                chunks += 1
        while data := source.read(16 << 20):
            if not any(data):
                if buffer:
                    flush()
                run_blocks += len(data) // BLOCK
                continue
            for offset in range(0, len(data), BLOCK):
                block = data[offset:offset + BLOCK]
                if block == ZERO:
                    if buffer:
                        flush()
                    run_blocks += 1
                else:
                    if run_blocks or len(buffer) == MAX_RAW * BLOCK:
                        flush()
                    buffer += block
        flush()
        out.seek(0)
        out.write(struct.pack('<IHHHHIIII', 0xED26FF3A, 1, 0, 28, 12, BLOCK, SIZE // BLOCK, chunks, 0))
    return chunks


def sha256(path):
    with open(path, 'rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def main():
    release = sys.argv[1:] == ['--release']
    password = '' if release else sys.stdin.read().strip()
    shutil.rmtree(COPY, ignore_errors=True)
    run('cp', '-a', '--reflink=auto', ROOT, COPY)
    set_password(password)
    if release:
        make_shareable()
    for name in ('dev', 'proc', 'sys', 'run', 'config', 'tmp'):
        assert (COPY / name).is_dir() and not (COPY / name).is_symlink(), name
    COPY.chmod(0o755)
    os.chown(COPY, 0, 0)
    RAW.unlink(missing_ok=True)
    # The features of upstream's file system, which the kernel and ktr2-storage are known to read.
    run('mke2fs', '-q', '-t', 'ext4', '-b', str(BLOCK), '-L', 'KTR2_LINUX', '-m', '0', '-O', '^orphan_file,^metadata_csum_seed',
        '-E', 'lazy_itable_init=0,lazy_journal_init=0', '-d', str(COPY), str(RAW), str(SIZE // BLOCK))
    run('e2fsck', '-fn', str(RAW), stdout=subprocess.DEVNULL)
    shutil.rmtree(COPY)
    chunks = write_sparse(RAW, OUT)
    # Read back with another implementation.
    back = Path('/work/check.ext4')
    run('simg2img', str(OUT), str(back))
    assert sha256(back) == sha256(RAW), 'the sparse image does not match'
    back.unlink()
    Path('/out/SHA256SUMS').write_text(f'{sha256(OUT)}  {OUT.name}\n')
    print(f'{OUT.name}: {OUT.stat().st_size >> 20} MiB, {chunks} chunks, console login {"with password" if password else "disabled"}')


main()
