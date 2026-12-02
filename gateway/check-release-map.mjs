// CI check (owner decision, 1 December 2026): the generated candidate route map must be exactly the
// map the newest website release manifest records (deploy/release/website-rN.json,
// gateway_map_sha256), the same comparison website_release.py makes before it ships a release.
// marketing-routes.conf is only the preserved website R13 copy and is not compared.
import { createHash } from 'node:crypto';
import { lstat, readFile, readdir } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const defaultReleases = fileURLToPath(new URL('../deploy/release/', import.meta.url));
const defaultCandidate = fileURLToPath(new URL('./marketing-routes.candidate.conf', import.meta.url));
const MANIFEST_NAME = /^website-r([1-9][0-9]{0,3})\.json$/;

export async function latestWebsiteRelease({ releases = defaultReleases } = {}) {
  const numbered = (await readdir(releases)).flatMap(name => {
    const match = MANIFEST_NAME.exec(name);
    return match ? [{ name, number: Number(match[1]) }] : [];
  });
  if (!numbered.length) throw new Error('No website release manifest (website-rN.json) found');
  const latest = numbered.reduce((best, item) => (item.number > best.number ? item : best));
  const manifest = JSON.parse(await readFile(join(releases, latest.name), 'utf8'));
  const sha256 = manifest?.gateway_map_sha256;
  if (typeof sha256 !== 'string' || !/^[0-9a-f]{64}$/.test(sha256)) {
    throw new Error(`${latest.name} records no lowercase SHA-256 gateway_map_sha256`);
  }
  return { manifest: latest.name, release: manifest.release, gatewayMapSha256: sha256 };
}

export async function checkReleasedMap({ candidate = defaultCandidate, releases = defaultReleases } = {}) {
  const path = resolve(candidate);
  const info = await lstat(path);
  if (!info.isFile() || info.isSymbolicLink()) throw new Error('Expected the ordinary generated candidate map; run node build-routes.mjs first');
  const actual = createHash('sha256').update(await readFile(path)).digest('hex');
  const latest = await latestWebsiteRelease({ releases });
  if (actual !== latest.gatewayMapSha256) {
    throw new Error(`The generated route map (${actual}) is not the map ${latest.manifest} records `
      + `(${latest.gatewayMapSha256}). A website change that alters routes needs its reviewed release manifest.`);
  }
  return { ...latest, candidateSha256: actual };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.argv.length !== 2) throw new Error('This check reads only the sibling candidate map and deploy/release');
  const result = await checkReleasedMap();
  console.log(`Generated route map equals ${result.manifest} (${result.release}): ${result.candidateSha256}`);
}
