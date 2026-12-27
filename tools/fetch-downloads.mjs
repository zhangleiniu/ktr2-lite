// Downloads the files in downloads.lock.json and checks their SHA-256.
// usage: node tools/fetch-downloads.mjs <directory>
// Files already present are only checked. Exits with 1 if anything is missing or wrong.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { inflateRawSync } from 'node:zlib';

const dir = process.argv[2];
if (!dir) { console.error('usage: fetch-downloads.mjs <directory>'); process.exit(2); }
const lock = JSON.parse(readFileSync(new URL('../downloads.lock.json', import.meta.url), 'utf8'));
const files = [
  ...lock.files,
  ...Object.entries(lock.cores.sha256).map(([core, sha256]) => ({
    name: `cores/${core}_libretro.so`, url: lock.cores.url.replace('{core}', core), sha256, zipped: true,
  })),
  ...Object.entries(lock.armsx2_resources.sha256).map(([file, sha256]) => ({
    name: `pcsx2/resources/${file}`, url: lock.armsx2_resources.url.replace('{file}', file), sha256,
  })),
];
const sha = (data) => createHash('sha256').update(data).digest('hex');

// Returns the only file in a zip archive.
function unzipSingle(zip) {
  const end = zip.lastIndexOf(Buffer.from('PK\x05\x06', 'latin1'));
  if (end < 0 || zip.readUInt16LE(end + 10) !== 1) throw new Error('expected a zip with one file');
  const entry = zip.readUInt32LE(end + 16);
  const method = zip.readUInt16LE(entry + 10), size = zip.readUInt32LE(entry + 20);
  const local = zip.readUInt32LE(entry + 42);
  const start = local + 30 + zip.readUInt16LE(local + 26) + zip.readUInt16LE(local + 28);
  const data = zip.subarray(start, start + size);
  return method === 0 ? data : inflateRawSync(data);
}

let failed = 0;
for (const { name, url, sha256, zipped } of files) {
  const path = join(dir, name);
  try {
    if (!sha256) throw new Error('not locked');
    if (existsSync(path)) {
      if (sha(readFileSync(path)) !== sha256) throw new Error('the existing file has a different hash');
    } else {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      let data = Buffer.from(await response.arrayBuffer());
      if (zipped) data = unzipSingle(data);
      if (sha(data) !== sha256) throw new Error(`upstream changed: got ${sha(data)}`);
      mkdirSync(dirname(path), { recursive: true });
      writeFileSync(`${path}.part`, data);
      renameSync(`${path}.part`, path);
    }
    console.log(`ok      ${name}`);
  } catch (error) {
    failed++;
    console.log(`FAILED  ${name}: ${error.message}`);
  }
}
process.exit(failed ? 1 : 0);
