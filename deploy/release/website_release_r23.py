#!/usr/bin/env python3
"""Website R23: the referral partner programme (owner, 3 December 2026).

Owner, 3 December 2026: a landing page on jakh.net for a partner referral programme with the 20% commission, a
simple portal to register referrals, and a short partner agreement, "political and easy". The owner's rules:
20% of the first year's annual recurring revenue, after discount, excluding VAT, nothing on implementation or set-up
fees; paid after the customer has fully paid its first year; by bank transfer, bank fees not on JAKH; anyone can join
(freelancer or company).

- Four new pages: /en/partners/, /ar/partners/ (the programme, the commission rules with a worked example from the
  published Team pack, two forms: apply to join and register a referral) and /en/partners/agreement/,
  /ar/partners/agreement/ (Referral Partner Agreement, version 1.1, 3 December 2026). 76 pages, 160 redirects.
- The two forms use the existing /api/enquiries contract with two new types, `partner` (company optional) and
  `referral` (the client is the enquirer; the partner, the client's permission and the agreement version are in the
  message). They are saved in OPS (JAKH CRM) as "Partner application" and "Partner referral"; OPS must know the two
  types before this release, otherwise the website falls back to its email delivery.
- The footer adds "Partner programme" next to About, Privacy and Website terms.
- Header (owner, 3 December 2026): "Fill in the form" becomes "DEMO request", with "Become a partner" beside it
  (in the menu on phones and tablets).
- R22's main JS and CSS are retained for cached pages.
- The website assistant "Ask JAKH" (owner, 3 December 2026: "a website chat agent ... to answer any question about
  JAKH ERP in details, provide referral link or documentation to the answer"): /api/chat on the website server, a chat
  button on every page and a section in the privacy notice. Owner, same day: "like a menu, topic, questions related to
  it (free version) ... save as much as every penny". It opens to free ready answers by topic (EN/AR, in the browser,
  nothing sent); typing suggests matching ready answers. Only when the owner sets the API key with website_chat.py
  after this release, a typed question no ready answer covers goes to Cloudflare Workers Free AI, with the
  website pages and the ERP handbook as knowledge (dist/chat/knowledge.txt, never served as a file).
- The image now also gets server/enquiries.mjs and server/chat.mjs (earlier releases copied only server/index.mjs, so
  R23's partner and referral form types would otherwise never reach the live server), the knowledge file and the
  pinned runtime packages (the mail transport; free AI uses built-in fetch) from website/deploy/runtime/package-lock.json.
  Every one of these files is checked against the reviewed manifest in Cloud Shell and again on the VM.

Same guarded website-only controller as R15 to R22 with a fresh identity; it accepts only the live R22 image as its
parent and never touches the ERP. The route map only adds the four pages and their redirects.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import time

PARENT_IMAGE = 'sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697'  # R22
PARTNER_PAGES = ('/en/partners/', '/ar/partners/', '/en/partners/agreement/', '/ar/partners/agreement/')
EXPECT_TEXT = {
    '/en/partners/?r23=commission': 'Introduce a contractor. Earn 20% commission on their subscription.',
    '/en/partners/?r23=vat': 'VAT and any other taxes are not included.',
    '/en/partners/?r23=fees': 'Bank and transfer charges are on the partner’s side.',
    '/en/partners/?r23=forms': 'id="partner-panel-register"',
    '/ar/partners/?r23=commission': 'عرّفنا بشركة مقاولات، واحصل على عمولة 20% من اشتراكها.',
    '/en/partners/agreement/?r23=version': 'Version 1.1, 3 December 2026',
    '/ar/partners/agreement/?r23=version': 'الإصدار 1.1، 3 ديسمبر 2026',
    '/en/?r23=footer': 'href="/en/partners/"',
    '/ar/?r23=footer': 'href="/ar/partners/"',
    '/en/?r23=header': '>DEMO request</a><a class="button header-partner" href="/en/partners/"',
    '/ar/?r23=header': '>اطلب عرضاً توضيحياً</a><a class="button header-partner" href="/ar/partners/"',
}
EXPECT_TEXT.update({
    '/en/privacy/?r23=chat': 'The website assistant (chat)',
    '/ar/privacy/?r23=chat': 'مساعد الموقع (المحادثة)',
    '/api/chat?r23=status': '{"available":',
})
EXPECT_ABSENT = {
    '/en/partners/?r23=recipient': 'mailto:',
    '/ar/partners/?r23=recipient': 'mailto:',
    '/en/?r23=old-button': '>Fill in the form</a>',
}
# The assistant's knowledge is read by the server only: never a public file.
PRIVATE_PATHS = ('/chat/knowledge.txt', '/dist/chat/knowledge.txt', '/node_modules/@anthropic-ai/sdk/package.json')
SERVER_FILES = ('index.mjs', 'enquiries.mjs', 'chat.mjs')
KNOWLEDGE = 'website/dist/chat/knowledge.txt'
RUNTIME = 'website/deploy/runtime'
RUNTIME_INSTALL = 'npm ci --omit=dev --ignore-scripts --no-audit --no-fund'


def runtime_files(checkout):
    """The installed runtime packages as {count, sha256 of every "path sha256" line, sorted}: one digest for about
    5,000 files (npm's own bookkeeping file left out; it is not copied into the image either)."""
    folder = checkout / RUNTIME / 'node_modules'
    lines = sorted('%s %s' % (path.relative_to(folder).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest())
                   for path in folder.rglob('*') if path.is_file() and path.relative_to(folder).as_posix() != '.package-lock.json')
    return {'count': len(lines), 'sha256': hashlib.sha256('\n'.join(lines).encode()).hexdigest(),
            'mail': any(line.startswith('nodemailer/package.json ') for line in lines)}


def load_r22(parent_image=PARENT_IMAGE):
    spec = importlib.util.spec_from_file_location('jakh_website_r22_parent', Path(__file__).with_name('website_release_r22.py'))
    r22 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r22)
    # R22's own parent check reads this module value when it runs: R23's parent is the live R22 image. R23 checks
    # it first with its own message, so R22's wording is never shown.
    r22.PARENT_IMAGE = parent_image
    return r22


def configure(release_number=23, parent_image=PARENT_IMAGE):
    engine = load_r22(parent_image).configure()
    engine.RELEASE = f'jakh-website-20261203-r{release_number}'
    engine.RELEASE_FOLDER = f'website-20261203-r{release_number}'
    engine.WEBSITE_TAG = f'jakh-website:20261203-r{release_number}'
    engine.PARENT_TAG = f'jakh-website:observed-parent-r{release_number}'
    engine.MANIFEST = f'deploy/release/website-r{release_number}.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    r22_manifest, r22_checks, r22_facts = engine.make_manifest, engine.site_checks, engine.stage_facts
    r22_verify = engine.verify_build
    require, file_sha = engine.require, engine.file_sha

    def make_manifest(checkout):
        result = r22_manifest(checkout)
        result['expect_text'].update(EXPECT_TEXT)
        result['expect_absent'].update(EXPECT_ABSENT)
        result['server_files'] = {name: file_sha(checkout / 'website/server' / name) for name in SERVER_FILES}
        result['chat_knowledge_sha256'] = file_sha(checkout / KNOWLEDGE)
        result['runtime_lock_sha256'] = file_sha(checkout / RUNTIME / 'package-lock.json')
        result['runtime_files'] = runtime_files(checkout)
        require(result['runtime_files']['mail'], 'Install the runtime packages first: cd %s && %s' % (RUNTIME, RUNTIME_INSTALL))
        return result

    def verify_build(checkout, manifest):
        r22_verify(checkout, manifest)
        for name, digest in manifest['server_files'].items():
            require(file_sha(checkout / 'website/server' / name) == digest, 'website/server/%s differs from the reviewed one' % name)
        require(file_sha(checkout / KNOWLEDGE) == manifest['chat_knowledge_sha256'], 'The chat knowledge differs from the reviewed one')
        require(file_sha(checkout / RUNTIME / 'package-lock.json') == manifest['runtime_lock_sha256'], 'The runtime package lock differs')
        require(runtime_files(checkout) == manifest['runtime_files'], 'The installed runtime packages differ from the reviewed ones')

    def stage_ship(args):
        """Cloud Shell: as R22's ship, plus the pinned runtime packages, and the knowledge in the pack."""
        checkout = args.checkout.resolve()
        if engine.git(checkout, 'status', '--porcelain').stdout.strip():
            raise SystemExit('The checkout has local changes; ship a clean clone of the reviewed commit')
        if re.search(r'//[^/]*@', engine.git(checkout, 'config', '--get', 'remote.origin.url').stdout):
            raise SystemExit('The clone keeps credentials in its remote URL; clone again without them before shipping .git')
        work = args.work.absolute()
        if work.exists() or work.is_relative_to(checkout):
            raise SystemExit('--work must be a new folder outside the checkout')
        manifest = json.loads((checkout / engine.MANIFEST).read_text())
        user = '%d:%d' % (os.getuid(), os.getgid())
        docker = ['docker', 'run', '--rm', '--user', user, '-e', 'HOME=/tmp', '-v', '%s:/src' % checkout]
        for step, folder, command in (('website build', 'website', 'npm ci --no-audit --no-fund && npm run build'),
                                      ('runtime packages', RUNTIME, RUNTIME_INSTALL),
                                      ('candidate route map', 'gateway', 'node build-routes.mjs')):
            print('Running the %s in %s ...' % (step, engine.NODE_IMAGE), flush=True)
            if subprocess.run([*docker, '-w', '/src/' + folder, engine.NODE_IMAGE, 'sh', '-c', command]).returncode:
                raise SystemExit('The %s failed; nothing was packed' % step)
        try:
            engine.verify_build(checkout, manifest)
        except engine.Stop as error:
            raise SystemExit('STOPPED: %s' % error)
        head = engine.git(checkout, 'rev-parse', 'HEAD').stdout.strip()
        work.mkdir(mode=0o700, parents=True)
        ship = work / 'ship.tar.gz'
        with tarfile.open(ship, mode='w:gz') as archive:
            archive.add(checkout / '.git', arcname='source/.git')
            for name in filter(None, engine.git(checkout, 'ls-files', '-z').stdout.split('\0')):
                archive.add(checkout / name, arcname='source/' + name, recursive=False)
            for folder in ('website/dist/client', 'website/dist/chat', RUNTIME + '/node_modules'):
                archive.add(checkout / folder, arcname='source/' + folder)
            archive.add(checkout / 'gateway/marketing-routes.candidate.conf', arcname='source/gateway/marketing-routes.candidate.conf')
        print(json.dumps({'checkout_head': head, 'build_matches_manifest': True, 'files': len(manifest['files']),
                          'runtime_files': manifest['runtime_files']['count'], 'ship': str(ship),
                          'ship_sha256': engine.file_sha(ship)}, indent=1))

    def stage_build(_args):
        """As R22's build, plus the enquiry and chat server files, the knowledge and the runtime packages."""
        e = engine
        facts = e.read_receipt('facts')
        require(e.inspect(e.WEBSITE)['Image'] == facts['website_image'], 'The live website image changed since facts; rerun facts')
        require(not e.out('git', '-c', 'safe.directory=' + str(e.SOURCE), '-C', e.SOURCE, 'status', '--porcelain'), 'Checkout has local changes')
        manifest = e.load_manifest()
        e.verify_build(e.SOURCE, manifest)
        removed, added = e.only_additions(Path(facts['map_path']).read_text(), (e.SOURCE / 'gateway/marketing-routes.candidate.conf').read_text())
        require(not removed, 'The new route map would remove %d live routes; refusing' % len(removed))
        context = e.RELEASE_ROOT / 'image'
        require(not context.exists(), 'Image folder already exists; remove %s to build again' % context)
        (context / 'server').mkdir(parents=True)
        for name in SERVER_FILES:
            shutil.copyfile(e.SOURCE / 'website/server' / name, context / 'server' / name)
        shutil.copytree(e.SOURCE / 'website/dist/client', context / 'dist/client')
        shutil.copytree(e.SOURCE / 'website/dist/chat', context / 'dist/chat')
        shutil.copytree(e.SOURCE / RUNTIME / 'node_modules', context / 'node_modules', ignore=shutil.ignore_patterns('.package-lock.json'))
        e.run('docker', 'tag', facts['website_image'], e.PARENT_TAG)
        require(e.inspect(e.PARENT_TAG)['Id'] == facts['website_image'], 'Parent tag does not point to the live image')
        (context / 'Dockerfile').write_text(
            'FROM %s\nCOPY --chown=node:node server/ ./server/\nCOPY --chown=node:node dist/client ./dist/client\n'
            'COPY --chown=node:node dist/chat ./dist/chat\nCOPY --chown=node:node node_modules/ ./node_modules/\n' % e.PARENT_TAG)
        e.run('docker', 'build', '--network', 'none', '--iidfile', e.RELEASE_ROOT / 'image.id', '-t', e.WEBSITE_TAG, context)
        image = (e.RELEASE_ROOT / 'image.id').read_text().strip()
        for name in SERVER_FILES:
            e.run('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'node', image, '--check', '/app/server/' + name)
        # The mail transport loads inside the image (without a key the chat stays off, so the rehearsal makes no API call).
        e.run('docker', 'run', '--rm', '--network', 'none', '-w', '/app', '--entrypoint', 'node', image, '--input-type=module', '-e',
              "const m = await import('nodemailer'); if (typeof m.default.createTransport !== 'function') process.exit(3);")
        e.run('docker', 'rm', '-f', e.REHEARSAL, check=False)
        e.run('docker', 'run', '-d', '--name', e.REHEARSAL, '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,nosuid,noexec,size=8m',
              '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', image)
        try:
            time.sleep(3)
            paths = e.checked_paths(manifest, facts['live_assets'])
            fetched = json.loads(e.out('docker', 'exec', '-i', e.REHEARSAL, 'node', '--input-type=module', '-',
                                       input=e.rehearsal_script(paths, list(manifest.get('expect_headers', {}))).encode()))
            results = e.site_checks(lambda path: tuple(fetched['pages'][path]), manifest, facts['live_assets'])
            results['failures'] += e.header_checks(lambda path: fetched['headers'][path], manifest, gateway=False)
        finally:
            e.run('docker', 'rm', '-f', e.REHEARSAL, check=False)
        require(not results['failures'], 'The new image failed its checks: ' + '; '.join(results['failures'][:10]))
        e.report(e.receipt('build', {'image': image, 'parent': facts['website_image'], 'routes_added': len(added),
                                     'source_head': e.out('git', '-c', 'safe.directory=' + str(e.SOURCE), '-C', e.SOURCE, 'rev-parse', 'HEAD'),
                                     'rehearsal': results}))

    def site_checks(get, manifest, assets):
        result = r22_checks(get, manifest, assets)
        for path in PARTNER_PAGES:
            if path not in manifest['pages']:
                result['failures'].append('%s: the partner page is missing from the release' % path)
        for path in PRIVATE_PATHS:
            status, _ = get(path)
            if status != 404:
                result['failures'].append('%s answered %s instead of 404' % (path, status))
        return result

    def facts(args):
        engine.require(engine.inspect(engine.WEBSITE)['Image'] == parent_image,
                       f'R{release_number} requires the accepted R{release_number - 1} website image; inspect any newer release before proceeding. '
                       'Nothing was changed; return this line.')
        return r22_facts(args)

    r22_paths = engine.checked_paths

    def checked_paths(manifest, live_assets):
        return list(dict.fromkeys(r22_paths(manifest, live_assets) + list(PRIVATE_PATHS)))

    engine.make_manifest, engine.site_checks, engine.checked_paths = make_manifest, site_checks, checked_paths
    engine.verify_build, engine.stage_ship, engine.stage_build = verify_build, stage_ship, stage_build
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    engine.VM_STAGES['build'] = stage_build
    return engine


if __name__ == '__main__':
    configure().main()
