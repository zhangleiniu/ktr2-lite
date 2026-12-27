// Extracts factory kernel modules from a vendor_boot image (header version 4 or 3).
// usage: node tools/extract-vendor-modules.mjs <vendor_boot.img> <output dir> [module.ko ...]
// The modules are not distributed with this project: use the image from your own device.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { basename, join } from 'node:path';

const [image, outDir, ...names] = process.argv.slice(2);
if (!image || !outDir) {
  console.error('usage: extract-vendor-modules.mjs <vendor_boot.img> <output dir> [module.ko ...]');
  process.exit(2);
}
const wanted = new Set(names.length ? names : ['mmqos-mt6878.ko', 'sec-rng.ko']);

function lz4Block(src, pos, end, chunks) {
  const out = Buffer.allocUnsafe(8 << 20); // legacy frames hold at most 8 MiB per block
  let o = 0;
  const length = (n) => { if (n === 15) { let b; do { b = src[pos++]; n += b; } while (b === 255); } return n; };
  while (pos < end) {
    const token = src[pos++];
    const literals = length(token >> 4);
    if (pos + literals > end || o + literals > out.length) throw new Error('corrupt LZ4 literals');
    src.copy(out, o, pos, pos + literals); o += literals; pos += literals;
    if (pos >= end) break;
    const offset = src.readUInt16LE(pos); pos += 2;
    const match = length(token & 15) + 4;
    if (offset === 0 || offset > o || o + match > out.length) throw new Error('corrupt LZ4 match');
    for (let i = 0; i < match; i++, o++) out[o] = out[o - offset];
  }
  chunks.push(out.subarray(0, o));
}

function decompress(data) {
  if (data[0] === 0x1f && data[1] === 0x8b) return gunzipSync(data);
  if (data.readUInt32LE(0) !== 0x184c2102) return data;
  const chunks = [];
  let pos = 0;
  while (pos + 4 <= data.length) {
    const size = data.readUInt32LE(pos); pos += 4;
    if (size === 0x184c2102) continue; // a further concatenated frame
    if (size === 0) break;
    if (pos + size > data.length) throw new Error('truncated LZ4 block');
    lz4Block(data, pos, pos + size, chunks); pos += size;
  }
  return Buffer.concat(chunks);
}

const img = readFileSync(image);
if (img.toString('latin1', 0, 8) !== 'VNDRBOOT') throw new Error('not a vendor_boot image');
const version = img.readUInt32LE(8), page = img.readUInt32LE(12);
const ramdiskSize = img.readUInt32LE(24), headerSize = img.readUInt32LE(2096);
const start = Math.ceil(headerSize / page) * page;
const cpio = decompress(img.subarray(start, start + ramdiskSize));
console.log(`vendor_boot v${version}, ramdisk ${ramdiskSize} -> ${cpio.length} bytes`);

mkdirSync(outDir, { recursive: true });
const align = (n) => (n + 3) & ~3;
let modules = 0;
for (let pos = 0; pos + 110 <= cpio.length;) {
  if (cpio.toString('latin1', pos, pos + 6) !== '070701') { pos += 4; continue; } // padding between archives
  const field = (i) => parseInt(cpio.toString('latin1', pos + 6 + 8 * i, pos + 14 + 8 * i), 16);
  const fileSize = field(6), nameSize = field(11);
  const name = cpio.toString('utf8', pos + 110, pos + 110 + nameSize - 1);
  const data = align(pos + 110 + nameSize);
  if (name.endsWith('.ko')) modules++;
  if (wanted.delete(basename(name))) {
    const file = cpio.subarray(data, data + fileSize);
    writeFileSync(join(outDir, basename(name)), file);
    console.log(`${createHash('sha256').update(file).digest('hex')}  ${basename(name)} (${fileSize} bytes)`);
  }
  pos = align(data + fileSize);
}
console.log(`${modules} modules in the ramdisk`);
if (wanted.size) { console.error(`not found: ${[...wanted].join(', ')}`); process.exit(1); }
