#!/usr/bin/env python3
"""Tests ktr2-factory-modules on a made-up vendor_boot image. Run with tests/run.sh."""
import gzip
import importlib.machinery
import importlib.util
import struct
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'rootfs-overlay/usr/sbin/ktr2-factory-modules'
loader = importlib.machinery.SourceFileLoader('factory_modules', str(SCRIPT))
fm = importlib.util.module_from_spec(importlib.util.spec_from_loader('factory_modules', loader))
loader.exec_module(fm)


def entry(name, data):
    fields = [0] * 13
    fields[6], fields[11] = len(data), len(name) + 1
    head = b'070701' + b''.join(b'%08X' % f for f in fields) + name.encode() + b'\0'
    return head + bytes(-len(head) % 4) + data + bytes(-len(data) % 4)


def image(cpio, version=4):
    data = gzip.compress(cpio)
    head = bytearray(4096)
    head[:8] = b'VNDRBOOT'
    struct.pack_into('<II', head, 8, version, 4096)
    struct.pack_into('<I', head, 24, len(data))
    struct.pack_into('<I', head, 2096, 2128)
    return bytes(head) + data + bytes(500)


MODULE = b'\x7fELF..\0license=GPL\0vermagic=6.1.25-test SMP preempt\0'


class FactoryModules(unittest.TestCase):
    def test_modules_from_joined_archives(self):
        cpio = (entry('lib/modules/other.ko', b'xyz') + entry('TRAILER!!!', b'') + bytes(300)
                + entry('lib/modules/sec-rng.ko', MODULE) + entry('TRAILER!!!', b''))
        self.assertEqual(fm.modules(fm.ramdisk(image(cpio)), fm.NAMES), {'sec-rng.ko': MODULE})

    def test_refuses_other_images(self):
        with self.assertRaises(ValueError):
            fm.ramdisk(b'ANDROID!' + bytes(5000))
        with self.assertRaises(ValueError):
            fm.ramdisk(image(b'')[:4100])

    def test_refuses_a_module_of_another_kernel(self):
        fm.check(MODULE, '6.1.25-test')
        for module, release in ((MODULE, '6.1.25'), (MODULE, '6.6.1'), (b'text', '6.1.25-test')):
            with self.assertRaises(ValueError):
                fm.check(module, release)


if __name__ == '__main__':
    unittest.main()
