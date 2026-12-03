import assert from 'node:assert/strict';
import { readdir, readFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { gunzipSync } from 'node:zlib';
import test from 'node:test';

// Owner decision (15 November 2026): the platform JAKH is built on is named nowhere on the website:
// not in pages, bundles, structured data, alt text, downloads, headers
// or image metadata, and not in the website source either. The word is assembled from parts so a
// plain search of the repository stays clean.
const NAME = new RegExp(['o', 'doo'].join(''), 'i');
const website = new URL('..', import.meta.url).pathname;

async function files(folder) {
  const found = [];
  for (const entry of await readdir(folder, { withFileTypes: true })) {
    const path = join(folder, entry.name);
    // Installed third-party packages (deploy/runtime/node_modules, R23) are not website source and are never served.
    if (entry.isDirectory() && entry.name === 'node_modules') continue;
    if (entry.isDirectory()) found.push(...await files(path));
    else found.push(path);
  }
  return found;
}

test('no built or served file names the underlying platform', async () => {
  const built = await files(join(website, 'dist'));
  assert.ok(built.length > 300, `${built.length} built files`);
  for (const path of built) {
    if (path.endsWith('.br')) continue;   // brotli twin of a plain file checked here
    let data = await readFile(path);
    if (path.endsWith('.gz')) data = gunzipSync(data);
    // latin1 keeps every byte, so binary files (images, fonts) are checked for embedded metadata too.
    assert.doesNotMatch(data.toString('latin1'), NAME, relative(website, path));
  }
});

test('no website source file names the underlying platform', async () => {
  for (const folder of ['src', 'scripts', 'server', 'public', 'tests', 'deploy']) {
    for (const path of await files(join(website, folder))) {
      if (/\.(?:webp|png|jpe?g|woff2?|ico|gz|br)$/.test(path)) continue;
      assert.doesNotMatch(await readFile(path, 'utf8'), NAME, relative(website, path));
    }
  }
});
