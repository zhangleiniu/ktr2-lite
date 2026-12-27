// Downloads the files in downloads.lock.json and checks their SHA-256.
// usage: node tools/fetch-downloads.mjs <directory>
// Files already present are only checked. Exits with 1 if anything is missing or wrong.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';

const dir = process.argv[2];
if (!dir) { console.error('usage: fetch-downloads.mjs <directory>'); process.exit(2); }
const lock = JSON.parse(readFileSync(new URL('../downloads.lock.json', import.meta.url), 'utf8'));
const files = [
  ...lock.files,
  ...Object.entries(lock.cores.sha256).map(([core, sha256]) => ({
    name: `cores/${core}_libretro.so.zip`, url: lock.cores.url.replace('{core}', core), sha256,
  })),
];
const sha = (data) => createHash('sha256').update(data).digest('hex');

let failed = 0;
for (const { name, url, sha256 } of files) {
  const path = join(dir, name);
  try {
    if (!sha256) throw new Error('not locked');
    if (existsSync(path)) {
      if (sha(readFileSync(path)) !== sha256) throw new Error('the existing file has a different hash');
    } else {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = Buffer.from(await response.arrayBuffer());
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
