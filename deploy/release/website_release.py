#!/usr/bin/env python3
"""Website-only release controller (R12: the roles page follows ERP r14, 29 designations with three
plant titles and no Financial Controller, and the plant section shows hour meters, repair parts and
fixed assets; R11: the content security policy lets Cloudflare Web Analytics'
beacon load and report again, which R10 blocked; R10: the website's own security headers, a
content security policy, framing protection and a permissions policy, with nosniff and the
referrer policy left to the gateway; R9: Sign in goes to the customer portal my.jakh.net, and the footer has small "OPS
sign in" (JAKH CRM) and "DEMO sign in" (demo ERP) links; R8 removed the "Next release" badges;
R7 added the trust strip, the For every role page and the founder-led About page).

The ERP, its database and the gateway's nginx.conf are not touched. The new website
image is built FROM the observed live website image, so every file the live site
serves (including the content-hashed JS/CSS that cached pages still request) stays in
the image; only the new build and server/index.mjs are copied over it. The gateway
gets the reviewed route map, which may only ADD routes to the published one.

Locally, after `npm run build` and `node build-routes.mjs`:
    .venv/bin/python -B deploy/release/website_release.py manifest
In Cloud Shell, from a clean clone of the reviewed commit (Docker builds the site with
the pinned Node image, then the result is compared with the reviewed manifest):
    python3 JAKHERP/deploy/release/website_release.py ship --checkout JAKHERP --work ~/jakh-website-r8
On the VM, each stage in turn (each refuses unless its preconditions hold):
    sudo python3 ~/.jakh-releases/<RELEASE_FOLDER>/source/deploy/release/website_release.py <stage>
  facts     read-only: website/gateway identities, mounted route map, gateway port
  build     no downtime: verify the shipped build, build the image FROM the live one,
            run it on no network and request every page, the retained assets and
            the expected headers
  cutover   seconds of website restart: install the route map (nginx -t, reload),
            then start the new website from a copied Compose folder and check
            every page, the old and new assets, the headers (the gateway's once each)
            and the ERP login through the gateway
  rollback  old website from its own Compose folder, then the previous route map

It never prints environment values. Receipts stay private under RELEASE_ROOT.
"""
import argparse
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request

# ---------------------------------------------------------------- release identity
RELEASE = 'jakh-website-20261030-r12'
RELEASE_FOLDER = 'website-20261030-r12'
WEBSITE_TAG = 'jakh-website:20261030-r12'
PARENT_TAG = 'jakh-website:live-parent-r12'
MANIFEST = 'deploy/release/website-r12.json'
NODE_IMAGE = 'node:24.22.0-bookworm-slim'      # the website Dockerfile's pinned Node
# ---------------------------------------------------------------- end of release identity

VM, ZONE, PROJECT = 'jame17291@instance-20261015-185136', 'us-central1-a', 'project-ac4b53c4-ae4e-44ca-a52'
WEBSITE = 'jakh-public-website-1'
GATEWAY = 'jakh-public-gateway-1'
MAP_TARGET = '/etc/nginx/marketing-routes.conf'
CHECKOUT = Path(__file__).resolve().parents[2]
RELEASES = Path(os.path.expanduser('~' + os.environ.get('SUDO_USER', ''))) / '.jakh-releases'
RELEASE_ROOT = RELEASES / RELEASE_FOLDER
SOURCE = RELEASE_ROOT / 'source'
SIDECARS = ('.br', '.gz')
REHEARSAL = RELEASE + '-rehearsal'


class Stop(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Stop(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def run(*args, check=True, input=None, timeout=1800):
    result = subprocess.run([str(arg) for arg in args], input=input, capture_output=True, timeout=timeout)
    if check and result.returncode != 0:
        tail = (result.stderr or b'').decode(errors='replace').strip().splitlines()[-5:]
        raise Stop('Command failed (%s): %s | %s' % (result.returncode, ' '.join(map(str, args[:4])), ' / '.join(tail)))
    return result


def out(*args, **kwargs):
    return run(*args, **kwargs).stdout.decode().strip()


def inspect(name):
    return json.loads(out('docker', 'inspect', name))[0]


def exists(name):
    return run('docker', 'inspect', name, check=False).returncode == 0


def receipt(name, data):
    RELEASE_ROOT.mkdir(mode=0o700, exist_ok=True)
    path = RELEASE_ROOT / ('%s.receipt.json' % name)
    data = {'release': RELEASE, 'stage': name, 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), **data}
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)
    return data


def read_receipt(name):
    path = RELEASE_ROOT / ('%s.receipt.json' % name)
    require(path.is_file(), 'Stage "%s" has not completed yet' % name)
    return json.loads(path.read_text())


def report(data):
    print(json.dumps(data, indent=1, sort_keys=True))


# ---------------------------------------------------------------- the reviewed build
def plain_files(dist):
    """{relative path: sha256} for every built file except the compressed sidecars."""
    return {path.relative_to(dist).as_posix(): file_sha(path) for path in sorted(dist.rglob('*'))
            if path.is_file() and not path.name.endswith(SIDECARS)}


# R10: the headers website/server/index.mjs sends (PAGE_POLICY, DOWNLOAD_POLICY and the others there;
# tests/test_website_release.py checks they are the same). Through the gateway, its own security
# headers must arrive once each: the website no longer repeats nosniff and the referrer policy.
# R11: both policies allow Cloudflare Web Analytics' beacon, which Cloudflare adds to HTML.
PAGE_POLICY = ("default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; style-src 'self'; img-src 'self'; "
               "font-src 'self'; connect-src 'self' https://cloudflareinsights.com; form-action 'self'; frame-ancestors 'none'; "
               "base-uri 'none'; object-src 'none'")
DOWNLOAD_POLICY = ("default-src 'none'; script-src https://static.cloudflareinsights.com; connect-src 'self' https://cloudflareinsights.com; "
                   "style-src 'unsafe-inline'; img-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
GATEWAY_HEADERS = ('strict-transport-security', 'x-content-type-options', 'referrer-policy')


def security_headers(policy):
    return {'content-security-policy': policy, 'x-frame-options': 'DENY',
            'permissions-policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=()',
            'cross-origin-opener-policy': 'same-origin'}


def make_manifest(checkout):
    dist, gateway_map = checkout / 'website/dist/client', checkout / 'gateway/marketing-routes.candidate.conf'
    require(dist.is_dir() and gateway_map.is_file(), 'Build the website and the candidate route map first')
    routes = json.loads((dist / 'site-routes.json').read_text())
    return {'release': RELEASE, 'files': plain_files(dist), 'gateway_map_sha256': file_sha(gateway_map),
            'server_index_sha256': file_sha(checkout / 'website/server/index.mjs'),
            'pages': [page['path'] for page in routes['pages']], 'redirects': len(routes['redirects']),
            'expect_text': {'/en/roles/': 'Everyone on your team works from the same records.',
                            '/ar/roles/': 'كل شخص في فريقك يعمل على السجلات نفسها.',
                            '/en/about/': 'Why we built JAKH.',
                            # R9: Sign in is the customer portal; the footer links JAKH CRM and the demo ERP.
                            '/en/': 'href="https://my.jakh.net/portal/"', '/ar/': 'تسجيل دخول OPS',
                            '/en/contact/': 'OPS sign in', '/ar/contact/': 'تسجيل دخول DEMO',
                            # R12: ERP r14's plant capabilities on the Procurement & site page.
                            '/en/solutions/procurement-site-operations/': 'Straight-line depreciation by month',
                            '/ar/solutions/procurement-site-operations/': 'قراءات عداد الساعات'},
            # R8: ERP r5 is live, so its capabilities carry no "Next release" badge. R9: no old ERP sign-in link.
            'expect_absent': {'/en/roles/': 'release-badge', '/ar/roles/': 'release-badge',
                              '/en/': 'login_version=20261016-csrf2', '/ar/': 'login_version=20261016-csrf2'},
            # R10: the website's security headers on pages, a printable download and the 404.
            'expect_headers': {'/en/': security_headers(PAGE_POLICY), '/ar/contact/': security_headers(PAGE_POLICY),
                               '/downloads/jakh-cost-report-en.html': security_headers(DOWNLOAD_POLICY),
                               '/en/no-such-page/': security_headers(PAGE_POLICY)}}


def verify_build(checkout, manifest):
    """The shipped build must be exactly the reviewed one: same plain files, sidecars that
    decompress to their plain file, the reviewed route map and server file."""
    dist = checkout / 'website/dist/client'
    actual = plain_files(dist)
    differs = sorted(set(actual) ^ set(manifest['files']) | {name for name in actual if actual[name] != manifest['files'].get(name)})
    require(not differs, 'Build differs from the reviewed manifest: ' + ', '.join(differs[:10]))
    for path in dist.rglob('*'):
        if path.name.endswith(SIDECARS):
            plain = path.with_name(path.name.rsplit('.', 1)[0])
            require(plain.is_file(), 'Compressed file without its plain file: %s' % path.relative_to(dist))
            data = path.read_bytes()
            if path.name.endswith('.gz'):
                data = gzip.decompress(data)
            elif shutil.which('brotli'):
                data = run('brotli', '-dc', path).stdout
            else:
                continue   # no brotli tool here: the image test below still serves them
            require(data == plain.read_bytes(), 'Compressed file differs from its plain file: %s' % path.relative_to(dist))
    require(file_sha(checkout / 'gateway/marketing-routes.candidate.conf') == manifest['gateway_map_sha256'],
            'Candidate route map differs from the reviewed one')
    require(file_sha(checkout / 'website/server/index.mjs') == manifest['server_index_sha256'],
            'website/server/index.mjs differs from the reviewed one')


def only_additions(old_text, new_text):
    old, new = set(old_text.splitlines()), set(new_text.splitlines())
    return sorted(old - new), sorted(new - old)


def stage_manifest(_args):
    path = CHECKOUT / MANIFEST
    manifest = make_manifest(CHECKOUT)
    path.write_text(json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    print(json.dumps({'manifest': str(path.relative_to(CHECKOUT)), 'files': len(manifest['files']),
                      'pages': len(manifest['pages']), 'gateway_map_sha256': manifest['gateway_map_sha256']}, indent=1))


def git(checkout, *args):
    return subprocess.run(['git', '-C', str(checkout), *args], capture_output=True, text=True)


def stage_ship(args):
    """Cloud Shell: build with the pinned Node image, compare with the manifest, pack for the VM."""
    checkout = args.checkout.resolve()
    if git(checkout, 'status', '--porcelain').stdout.strip():
        raise SystemExit('The checkout has local changes; ship a clean clone of the reviewed commit')
    if re.search(r'//[^/]*@', git(checkout, 'config', '--get', 'remote.origin.url').stdout):
        raise SystemExit('The clone keeps credentials in its remote URL; clone again without them before shipping .git')
    work = args.work.absolute()
    if work.exists() or work.is_relative_to(checkout):
        raise SystemExit('--work must be a new folder outside the checkout')
    manifest = json.loads((checkout / MANIFEST).read_text())
    user = '%d:%d' % (os.getuid(), os.getgid())
    docker = ['docker', 'run', '--rm', '--user', user, '-e', 'HOME=/tmp', '-v', '%s:/src' % checkout]
    for step, folder, command in (('website build', 'website', 'npm ci --no-audit --no-fund && npm run build'),
                                  ('candidate route map', 'gateway', 'node build-routes.mjs')):
        print('Running the %s in %s ...' % (step, NODE_IMAGE), flush=True)
        if subprocess.run([*docker, '-w', '/src/' + folder, NODE_IMAGE, 'sh', '-c', command]).returncode:
            raise SystemExit('The %s failed; nothing was packed' % step)
    try:
        verify_build(checkout, manifest)
    except Stop as error:
        raise SystemExit('STOPPED: %s' % error)
    head = git(checkout, 'rev-parse', 'HEAD').stdout.strip()
    work.mkdir(mode=0o700, parents=True)
    ship = work / 'ship.tar.gz'
    with tarfile.open(ship, mode='w:gz') as archive:
        archive.add(checkout / '.git', arcname='source/.git')
        for name in filter(None, git(checkout, 'ls-files', '-z').stdout.split('\0')):
            archive.add(checkout / name, arcname='source/' + name, recursive=False)
        archive.add(checkout / 'website/dist/client', arcname='source/website/dist/client')
        archive.add(checkout / 'gateway/marketing-routes.candidate.conf', arcname='source/gateway/marketing-routes.candidate.conf')
    print(json.dumps({'checkout_head': head, 'build_matches_manifest': True, 'files': len(manifest['files']),
                      'ship': str(ship), 'ship_sha256': file_sha(ship)}, indent=1))
    print('\nSend it to the VM (creates a NEW ~/.jakh-releases/%s; the owner enters the SSH passphrase):\n' % RELEASE_FOLDER)
    print("gcloud compute ssh %s --zone %s --project %s --command 'umask 077 && mkdir ~/.jakh-releases/%s && "
          "tar -C ~/.jakh-releases/%s -xzf - && ls ~/.jakh-releases/%s'  < %s"
          % (VM, ZONE, PROJECT, RELEASE_FOLDER, RELEASE_FOLDER, RELEASE_FOLDER, ship))


# ---------------------------------------------------------------- VM helpers
def compose_labels(container):
    return (inspect(container).get('Config') or {}).get('Labels') or {}


def map_mount():
    mounts = [m for m in inspect(GATEWAY).get('Mounts') or [] if m.get('Destination') == MAP_TARGET]
    require(len(mounts) == 1 and mounts[0].get('Type') == 'bind', 'Gateway route map is not a single bind mount')
    return Path(mounts[0]['Source'])


def gateway_port():
    ports = inspect(GATEWAY)['NetworkSettings']['Ports'].get('8080/tcp') or []
    require(ports, 'Gateway has no published port')
    return int(ports[0]['HostPort'])


def http(port, path):
    status, _headers, body = http_full(port, path)
    return status, body


def http_full(port, path):
    """Status, header pairs (lower-case names, repeats kept) and body of one request as jakh.net."""
    request = urllib.request.Request('http://127.0.0.1:%s%s' % (port, path), headers={'Host': 'jakh.net'})

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
            return response.status, [(k.lower(), v) for k, v in response.headers.items()], response.read().decode(errors='replace')
    except urllib.error.HTTPError as error:
        return error.code, [(k.lower(), v) for k, v in error.headers.items()], error.read().decode(errors='replace')


def live_assets(port):
    """Content-hashed JS/CSS the live pages reference now (cached pages keep requesting them)."""
    found = set()
    for path in ('/en/', '/ar/'):
        status, body = http(port, path)
        require(status == 200, 'Live website did not serve %s (%s)' % (path, status))
        found |= set(re.findall(r'/assets/[A-Za-z0-9_.-]+\.(?:js|css)', body))
    return sorted(found)


DEMO_SIGN_IN = 'https://demo.jakh.net/web/login'


def erp_sign_in(port):
    """jakh.net's ERP sign-in through the gateway: (status, Location)."""
    request = urllib.request.Request('http://127.0.0.1:%s/web/login' % port, headers={'Host': 'jakh.net'})

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
            return response.status, response.headers.get('Location')
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get('Location')


def erp_answers(port):
    """The sign-in page itself, or, once jakh.net serves the website only (tenant.py --tenant demo
    website-only), its redirect to the demo ERP's own address."""
    status, location = erp_sign_in(port)
    return status == 200 or (status == 302 and location == DEMO_SIGN_IN)


def site_checks(get, manifest, assets):
    """Every canonical page, two aliases, the expected new text and the assets: all through `get`."""
    results, failures = {}, []
    for path in manifest['pages'] + assets:
        status, _ = get(path)
        if status != 200:
            failures.append('%s %s' % (path, status))
    for alias in ('/en/roles', '/ar/roles'):
        status, _ = get(alias)
        if status != 308:
            failures.append('%s %s' % (alias, status))
    for path, text in manifest['expect_text'].items():
        status, body = get(path)
        if status != 200 or text not in body:
            failures.append('%s lacks its new text' % path)
    for path, text in manifest.get('expect_absent', {}).items():
        status, body = get(path)
        if status != 200 or text in body:
            failures.append('%s still shows %s' % (path, text))
    results['pages_ok'] = len(manifest['pages'])
    results['assets_ok'] = assets
    results['failures'] = failures
    return results


def header_checks(headers_of, manifest, gateway):
    """Failures: each expected header exactly once with its value; through the gateway also its own
    security headers once each (not repeated by the website)."""
    failures = []
    for path, wanted in manifest.get('expect_headers', {}).items():
        headers = headers_of(path)
        for name, value in wanted.items():
            values = [found for key, found in headers if key == name]
            if values != [value]:
                failures.append('%s %s: %s' % (path, name, ' | '.join(values) or 'missing'))
        for name in GATEWAY_HEADERS if gateway else ():
            count = sum(1 for key, _found in headers if key == name)
            if count != 1:
                failures.append('%s %s sent %d times' % (path, name, count))
    return failures


def write_in_place(path, data):
    """Keep the inode: the gateway sees a single-file bind mount of this path."""
    with open(path, 'r+b') as stream:
        stream.seek(0)
        stream.write(data)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())


def reload_gateway():
    test = run('docker', 'exec', GATEWAY, 'nginx', '-t', check=False)
    if test.returncode != 0:
        return False
    run('docker', 'exec', GATEWAY, 'nginx', '-s', 'reload')
    time.sleep(3)
    return True


def wait_healthy(container, attempts=40):
    for _ in range(attempts):
        state = inspect(container).get('State') or {}
        if state.get('Running') and (state.get('Health') or {}).get('Status') == 'healthy':
            return True
        time.sleep(3)
    return False


def same_except_image(old_config, new_config, old_dir, new_dir):
    """The resolved website service is identical apart from its image (paths name the folder).
    `build` is ignored: its context is resolved next to the Compose folder (../jakh-landing on
    the VM), and `up` without --build only runs the pinned image, which already exists locally."""
    strip = lambda config, folder: json.dumps({k: v for k, v in config.items() if k not in ('image', 'build')},
                                              sort_keys=True).replace(str(folder), '<dir>')
    return strip(old_config, old_dir) == strip(new_config, new_dir)


def compose(project, directory, config_file, *args):
    return run('docker', 'compose', '-p', project, '--project-directory', directory, '-f', directory / config_file, *args)


def load_manifest():
    return json.loads((SOURCE / MANIFEST).read_text())


# ---------------------------------------------------------------- VM stages
def stage_facts(_args):
    """Read-only: what is live now. Nothing is changed."""
    website, gateway = inspect(WEBSITE), inspect(GATEWAY)
    labels = compose_labels(WEBSITE)
    mounted = map_mount()
    port = gateway_port()
    base = Path(labels['com.docker.compose.project.working_dir'])
    config_files = (labels.get('com.docker.compose.project.config_files') or '').split(',')
    require(len(config_files) == 1 and Path(config_files[0]).parent == base, 'Unexpected website Compose files')
    status, _location = erp_sign_in(port)
    data = {'website_image': website['Image'], 'website_container': website['Id'],
            'gateway_image': gateway['Image'], 'gateway_container': gateway['Id'], 'gateway_port': port,
            'compose_project': labels['com.docker.compose.project'], 'compose_dir': str(base),
            'compose_file': Path(config_files[0]).name, 'map_path': str(mounted), 'map_sha256': file_sha(mounted),
            'live_assets': live_assets(port), 'erp_login': status, 'erp_answers': erp_answers(port),
            'disk_free_gb': round(shutil.disk_usage('/').free / 2**30, 1)}
    report(receipt('facts', data))


def rehearsal_script(paths, header_paths):
    """Node, inside the new image on no network: status and body of each path, header pairs of the others."""
    return ('const paths=%s,headerPaths=%s;const pages={},headers={};'
            'for(const p of paths){try{const r=await fetch("http://127.0.0.1:4173"+p,{redirect:"manual"});'
            'pages[p]=[r.status,await r.text()];}catch(e){pages[p]=[0,String(e)];}}'
            'for(const p of headerPaths){try{const r=await fetch("http://127.0.0.1:4173"+p,{redirect:"manual"});'
            'headers[p]=[...r.headers];await r.arrayBuffer();}catch(e){headers[p]=[];}}'
            'console.log(JSON.stringify({pages,headers}));' % (json.dumps(paths), json.dumps(header_paths)))


def checked_paths(manifest, live_assets):
    """Every path site_checks reads, once each: the rehearsal fetches them all in one go.
    (Website R14's first owner build, 15 November 2026, stopped on a KeyError: its
    expect_absent-only paths such as /ar/?r14=ai were never fetched.)"""
    paths = manifest['pages'] + list(live_assets) + ['/en/roles', '/ar/roles'] + list(manifest['expect_text']) \
        + list(manifest.get('expect_absent', {}))
    return list(dict.fromkeys(paths))


def stage_build(_args):
    facts = read_receipt('facts')
    require(inspect(WEBSITE)['Image'] == facts['website_image'], 'The live website image changed since facts; rerun facts')
    require(not out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'status', '--porcelain'), 'Checkout has local changes')
    manifest = load_manifest()
    verify_build(SOURCE, manifest)
    removed, added = only_additions(Path(facts['map_path']).read_text(), (SOURCE / 'gateway/marketing-routes.candidate.conf').read_text())
    require(not removed, 'The new route map would remove %d live routes; refusing' % len(removed))
    context = RELEASE_ROOT / 'image'
    require(not context.exists(), 'Image folder already exists; remove %s to build again' % context)
    (context / 'server').mkdir(parents=True)
    shutil.copytree(SOURCE / 'website/dist/client', context / 'dist/client')
    shutil.copyfile(SOURCE / 'website/server/index.mjs', context / 'server/index.mjs')
    run('docker', 'tag', facts['website_image'], PARENT_TAG)
    require(inspect(PARENT_TAG)['Id'] == facts['website_image'], 'Parent tag does not point to the live image')
    (context / 'Dockerfile').write_text('FROM %s\nCOPY --chown=node:node server/index.mjs ./server/index.mjs\n'
                                        'COPY --chown=node:node dist/client ./dist/client\n' % PARENT_TAG)
    run('docker', 'build', '--network', 'none', '--iidfile', RELEASE_ROOT / 'image.id', '-t', WEBSITE_TAG, context)
    image = (RELEASE_ROOT / 'image.id').read_text().strip()
    run('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'node', image, '--check', '/app/server/index.mjs')
    # Rehearsal: the new image alone, on no network, with the live container's hardening.
    run('docker', 'rm', '-f', REHEARSAL, check=False)
    run('docker', 'run', '-d', '--name', REHEARSAL, '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,nosuid,noexec,size=8m',
        '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', image)
    try:
        time.sleep(3)
        paths = checked_paths(manifest, facts['live_assets'])
        fetched = json.loads(out('docker', 'exec', '-i', REHEARSAL, 'node', '--input-type=module', '-',
                                 input=rehearsal_script(paths, list(manifest.get('expect_headers', {}))).encode()))
        results = site_checks(lambda path: tuple(fetched['pages'][path]), manifest, facts['live_assets'])
        results['failures'] += header_checks(lambda path: fetched['headers'][path], manifest, gateway=False)
    finally:
        run('docker', 'rm', '-f', REHEARSAL, check=False)
    require(not results['failures'], 'The new image failed its checks: ' + '; '.join(results['failures'][:10]))
    report(receipt('build', {'image': image, 'parent': facts['website_image'], 'routes_added': len(added),
                             'source_head': out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'rev-parse', 'HEAD'),
                             'rehearsal': results}))


def stage_cutover(_args):
    facts, build = read_receipt('facts'), read_receipt('build')
    require(not (RELEASE_ROOT / 'cutover-intent.receipt.json').exists(), 'Cut-over already started; see its receipts or run rollback')
    require(inspect(WEBSITE)['Image'] == facts['website_image'], 'The live website changed since facts')
    require(inspect(GATEWAY)['Id'] == facts['gateway_container'], 'The gateway container changed since facts')
    mounted = Path(facts['map_path'])
    require(map_mount() == mounted and file_sha(mounted) == facts['map_sha256'], 'The live route map changed since facts')
    manifest, port = load_manifest(), facts['gateway_port']
    # Copied Compose folder: the same settings with only the website image changed.
    old_dir, new_dir = Path(facts['compose_dir']), RELEASE_ROOT / 'web'
    if new_dir.exists():   # left by an attempt that stopped before cut-over began (no intent receipt)
        shutil.rmtree(new_dir)
    shutil.copytree(old_dir, new_dir, ignore=shutil.ignore_patterns('*.log'))
    os.chmod(new_dir, 0o700)
    lines, seen = [], False
    for line in (new_dir / '.env').read_text().splitlines():
        if line.partition('=')[0] == 'JAKH_WEBSITE_IMAGE':
            line, seen = 'JAKH_WEBSITE_IMAGE=' + build['image'], True
        lines.append(line)
    require(seen, 'Unexpected Compose settings file (no JAKH_WEBSITE_IMAGE)')
    (new_dir / '.env').write_text('\n'.join(lines) + '\n')
    os.chmod(new_dir / '.env', 0o600)
    project, config_file = facts['compose_project'], facts['compose_file']
    old_config = json.loads(compose(project, old_dir, config_file, 'config', '--format', 'json').stdout)['services']['website']
    new_config = json.loads(compose(project, new_dir, config_file, 'config', '--format', 'json').stdout)['services']['website']
    require(new_config.get('image') == build['image'], 'The copied Compose folder does not select the new image')
    require(same_except_image(old_config, new_config, old_dir, new_dir), 'The copied Compose folder changes more than the website image')
    previous = RELEASE_ROOT / 'previous-marketing-routes.conf'
    shutil.copyfile(mounted, previous)
    os.chmod(previous, 0o600)
    receipt('cutover-intent', {'old_dir': str(old_dir), 'new_dir': str(new_dir), 'map_path': str(mounted),
                               'previous_map': str(previous), 'previous_map_sha256': file_sha(previous)})
    # 1. Routes first: new paths reach the old website (404) until it is replaced.
    write_in_place(mounted, (SOURCE / 'gateway/marketing-routes.candidate.conf').read_bytes())
    if not reload_gateway():
        write_in_place(mounted, previous.read_bytes())
        require(reload_gateway(), 'nginx -t failed for the new map AND the restored map; check the gateway now')
        raise Stop('nginx -t rejected the new route map; the previous map is back and the website was not changed')
    require(erp_answers(port) and http(port, '/en/')[0] == 200,
            'After the route map reload the ERP or website did not answer; run: sudo python3 website_release.py rollback')
    # 2. The new website from the copied folder (only this service is recreated).
    compose(project, new_dir, config_file, 'up', '-d', '--no-deps', 'website')
    require(wait_healthy(WEBSITE), 'The new website did not become healthy; run: sudo python3 website_release.py rollback')
    require(inspect(WEBSITE)['Image'] == build['image'], 'The website is not running the new image; run rollback')
    results = site_checks(lambda path: http(port, path), manifest, facts['live_assets'])
    new_assets = sorted(set(re.findall(r'/assets/[A-Za-z0-9_.-]+\.(?:js|css)', http(port, '/en/')[1])))
    for asset in new_assets:
        if http(port, asset)[0] != 200:
            results['failures'].append('%s not served' % asset)
    results['new_assets'] = new_assets
    results['failures'] += header_checks(lambda path: http_full(port, path)[1], manifest, gateway=True)
    results['erp_login'] = erp_sign_in(port)[0]
    if not erp_answers(port):
        results['failures'].append('ERP login %s' % results['erp_login'])
    report(receipt('cutover', {'image': build['image'], 'results': results}))
    require(not results['failures'], 'Checks failed after cut-over (see above); run: sudo python3 website_release.py rollback')


def stage_rollback(_args):
    intent, facts = read_receipt('cutover-intent'), read_receipt('facts')
    port = facts['gateway_port']
    # Website first: the old pages only reference assets that both route maps serve.
    compose(facts['compose_project'], Path(intent['old_dir']), facts['compose_file'], 'up', '-d', '--no-deps', 'website')
    healthy = wait_healthy(WEBSITE)
    previous = Path(intent['previous_map'])
    require(file_sha(previous) == intent['previous_map_sha256'], 'Saved previous route map changed; not restoring it')
    write_in_place(Path(intent['map_path']), previous.read_bytes())
    reloaded = reload_gateway()
    data = {'website_healthy': healthy, 'website_image': inspect(WEBSITE)['Image'], 'gateway_reloaded': reloaded,
            'map_restored': file_sha(Path(intent['map_path'])) == intent['previous_map_sha256'],
            'home': http(port, '/en/')[0], 'erp_login': erp_sign_in(port)[0]}
    report(receipt('rollback', data))
    require(healthy and reloaded and data['website_image'] == facts['website_image'] and data['home'] == 200,
            'Rollback did not fully complete; see the results above')


VM_STAGES = {'facts': stage_facts, 'build': stage_build, 'cutover': stage_cutover, 'rollback': stage_rollback}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(['manifest', 'ship', *VM_STAGES]))
    parser.add_argument('--checkout', type=Path, help='ship: the clean clone of the reviewed commit')
    parser.add_argument('--work', type=Path, help='ship: a new folder for the packed release')
    args = parser.parse_args()
    if args.stage == 'manifest':
        return stage_manifest(args)
    if args.stage == 'ship':
        if not (args.checkout and args.work):
            parser.error('ship needs --checkout and --work')
        return stage_ship(args)
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    try:
        VM_STAGES[args.stage](args)
    except Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
