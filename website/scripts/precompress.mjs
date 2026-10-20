import { brotliCompressSync, constants, gzipSync } from 'node:zlib';
import { readdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../dist/client/', import.meta.url));
let plainBytes = 0, brotliBytes = 0, gzipBytes = 0, count = 0;
async function visit(directory) {
  for (const item of await readdir(directory, { withFileTypes: true })) {
    const path = join(directory, item.name);
    if (item.isDirectory()) { await visit(path); continue; }
    if (!item.isFile() || !/\.(?:html|js|css|json|svg|txt|xml|csv)$/.test(item.name)) continue;
    const input = await readFile(path);
    const br = brotliCompressSync(input, { params: { [constants.BROTLI_PARAM_QUALITY]: 11 } });
    const gz = gzipSync(input, { level: 9 });
    if (br.length < input.length) await writeFile(path + '.br', br);
    if (gz.length < input.length) await writeFile(path + '.gz', gz);
    count++; plainBytes += input.length;
    brotliBytes += Math.min(input.length, br.length);
    gzipBytes += Math.min(input.length, gz.length);
  }
}
await visit(root);
console.log(JSON.stringify({ files: count, plainBytes, brotliBytes, gzipBytes }));
