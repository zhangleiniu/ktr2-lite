#!/usr/bin/env python3
"""Compares two lists of unpackaged files made by export-state.sh, device first.

usage: compare-root.py <device list> <built list>
Known differences are listed with their reason; anything else makes the exit status 1.
"""
import re
import sys

# The device's root was copied from a running base system, so it also holds base-system files
# that the lite session does not use.
EXPECTED = [
    (r'/__pycache__/', 'Python cache'),
    (r'^/opt/ktr2/steam-seed\.tar\.gz|^/ktr2-panvk-runtime-', 'dropped: only for Steam'),
    (r'^/usr/bin/steamos-', 'only for Steam'),
    (r'^/etc/init\.d/ktr2-rcS$', 'runs in the base system'),
    (r'^/usr/sbin/ktr2-(timezone|wifi)$|/99-ktr2-wifi-tune$', 'runs in the base system'),
]


def load(path):
    files = {}
    with open(path, errors='surrogateescape') as f:
        for line in f:
            kind, value, name = line.rstrip('\n').split(' ', 2)
            files[name] = (kind, value)
    return files


device, built = load(sys.argv[1]), load(sys.argv[2])
known, unknown = {}, []
for name in sorted(device.keys() | built.keys()):
    if device.get(name) == built.get(name):
        continue
    reason = next((r for p, r in EXPECTED if re.search(p, name)), None)
    if reason:
        known.setdefault(reason, []).append(name)
    else:
        state = 'missing' if name not in built else 'extra' if name not in device else 'different'
        unknown.append(f'{state:9} {name}  {device.get(name)} -> {built.get(name)}')
same = sum(device[n] == built.get(n) for n in device)
print(f'{same} of {len(device)} unpackaged files on the device are identical')
for reason, names in known.items():
    print(f'  expected: {len(names)} ({reason})')
for line in unknown:
    print(line)
print(f'{len(unknown)} unexplained differences')
sys.exit(bool(unknown))
