import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtemp, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { checkReleasedMap, latestWebsiteRelease } from './check-release-map.mjs';

const sha = text => createHash('sha256').update(text).digest('hex');
const MAP = '"/en/" jakh_landing;\n';

async function fixture(t, manifests, map = MAP) {
  const root = await mkdtemp(join(tmpdir(), 'jakh-release-map-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  for (const [name, value] of Object.entries(manifests)) {
    await writeFile(join(root, name), typeof value === 'string' ? value : JSON.stringify(value));
  }
  const candidate = join(root, 'marketing-routes.candidate.conf');
  await writeFile(candidate, map);
  return { releases: root, candidate };
}

test('the newest release is chosen by number, not by name order or other files', async t => {
  const { releases, candidate } = await fixture(t, {
    'website-r9.json': { release: 'r9', gateway_map_sha256: 'a'.repeat(64) },
    'website-r21.json': { release: 'r21', gateway_map_sha256: sha(MAP) },
    'website-r3.json': { release: 'r3', gateway_map_sha256: 'b'.repeat(64) },
    'website_release_r99.py': 'not a manifest',
    'website-r99-draft.json': { release: 'draft', gateway_map_sha256: 'c'.repeat(64) },
  });
  assert.deepEqual(await latestWebsiteRelease({ releases }), { manifest: 'website-r21.json', release: 'r21', gatewayMapSha256: sha(MAP) });
  assert.equal((await checkReleasedMap({ candidate, releases })).candidateSha256, sha(MAP));
});

test('a candidate that differs from the newest release map is refused', async t => {
  const { releases, candidate } = await fixture(t, {
    'website-r20.json': { release: 'r20', gateway_map_sha256: sha(MAP) },
    'website-r21.json': { release: 'r21', gateway_map_sha256: sha(MAP + '"/ar/" jakh_landing;\n') },
  });
  await assert.rejects(checkReleasedMap({ candidate, releases }), /not the map website-r21\.json records/);
});

test('missing or malformed manifests and a missing or linked candidate are refused', async t => {
  const empty = await fixture(t, {});
  await assert.rejects(checkReleasedMap(empty), /No website release manifest/);
  const malformed = await fixture(t, { 'website-r21.json': { release: 'r21', gateway_map_sha256: sha(MAP).toUpperCase() } });
  await assert.rejects(checkReleasedMap(malformed), /no lowercase SHA-256/);
  const absent = await fixture(t, { 'website-r21.json': { release: 'r21' } });
  await assert.rejects(checkReleasedMap(absent), /no lowercase SHA-256/);
  const good = await fixture(t, { 'website-r21.json': { release: 'r21', gateway_map_sha256: sha(MAP) } });
  await assert.rejects(checkReleasedMap({ ...good, candidate: join(good.releases, 'absent.conf') }), /ENOENT/);
  const linked = join(good.releases, 'linked.conf');
  await symlink(good.candidate, linked);
  await assert.rejects(checkReleasedMap({ ...good, candidate: linked }), /ordinary generated candidate/);
});

test('the repository candidate check reads the real newest manifest', async () => {
  const latest = await latestWebsiteRelease();
  assert.match(latest.manifest, /^website-r\d+\.json$/);
  assert.match(latest.gatewayMapSha256, /^[0-9a-f]{64}$/);
});
