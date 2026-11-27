#!/usr/bin/env python3
"""Website R20: the review fixes, on top of the live document-management edits.

Owner, 27 November 2026: "review the entire website", "Yes, prepare R20", then "yes, add it to R20".
- Carries the document-management edits that went live outside the release tooling on 27 November
  (commit 80a010d8, reproduced byte for byte: main JS index-BzuKmr2p.js).
- About matches the product (UAE and Saudi Arabia, payroll); What's new retired (its addresses
  forward to the Platform page); the subscription band only on pricing, home and footer; the
  other-language link in both languages; four number-led homepage tiles; AI in Why JAKH.
- 72 pages, 152 redirects. R19's and the live build's main JS/CSS are retained for cached pages.

The live website was changed outside this tooling, so the parent is accepted only if the server
runs the recorded R19 image OR its pages load exactly the live build's files (LIVE_BUILD_ASSETS).
Anything else stops before any change. Never touches the ERP.
"""
import importlib.util
from pathlib import Path

PARENT_IMAGE = 'sha256:ef43b8796eb35ffd6b2a30819fbeb6f97d43a9e2d1534e57fb8c1616dcc56902'  # R19
LIVE_BUILD_ASSETS = ['/assets/index-BzuKmr2p.js', '/assets/index-CkP2PsRe.css', '/assets/vendor-vf9zdaai.js']
NAV_GROUPS = ('platform', 'solutions', 'implementation', 'resources')
NAV_HTML = 'class="nav-dropdown" id="nav-%s" hidden=""'
PRICING_PAGES = ('/en/pricing/', '/ar/pricing/')
R15_HOME_TILES = ('/en/?r15=facts', '/en/?r15=migration', '/ar/?r15=facts', '/ar/?r15=migration')
EXPECT_TEXT = {
    # R20 (owner, 27 November 2026).
    '/en/about/?r20=saudi': 'Built for contractors in the UAE and Saudi Arabia.',
    '/en/?r20=tiles': 'job roles ready to use, each with the right access',
    '/ar/?r20=tiles': 'لغتان على كل شاشة: العربية والإنجليزية',
    '/en/?r20=ai': 'AI within your permissions',
    '/ar/platform/?r20=lang': 'اقرأ هذه الصفحة بالإنجليزية · English',
    '/en/quality-documents/?r20=dms': 'Document Management &amp; Control',
    '/en/pricing/?r20=title': 'Every app. Lower prices for bigger teams.',
    '/en/?r20=teaser': 'Every app. From $12 down to $6 per user.',
    '/en/?r19=why': 'An ERP built around how contractors work.',
    '/en/?r19=menu': '<p class="nav-heading">Countries</p>',
    '/en/saudi-arabia/': 'For contracting teams in Saudi Arabia',
    '/en/people-payroll/?r17=wps': 'The Wage Protection System (WPS) salary file',
    '/en/ai/?r17=checks': 'no AI model is called',
}
EXPECT_ABSENT = {
    '/en/about/?r20=payroll': 'does not run payroll',
    '/en/?r20=whatsnew': '/en/whats-new/',
    '/en/roles/?r20=band': 'subscription-summary',
    '/en/?r20=jargon': 'AI + MCP',
    '/ar/platform/?r20=english': 'Explore this page in English',
    '/en/?r19=duplicate': 'Explore all workflows',
}


def configure():
    spec = importlib.util.spec_from_file_location('jakh_website_r20_parent', Path(__file__).with_name('website_release_r15.py'))
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.configure()
    engine.RELEASE = 'jakh-website-20261127-r20'
    engine.RELEASE_FOLDER = 'website-20261127-r20'
    engine.WEBSITE_TAG = 'jakh-website:20261127-r20'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r20'
    engine.MANIFEST = 'deploy/release/website-r20.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest, original_checks, original_facts = engine.make_manifest, engine.site_checks, engine.stage_facts

    def make_manifest(checkout):
        result = original_manifest(checkout)
        pages = set(result['pages'])
        for path in R15_HOME_TILES:   # R20 replaced the homepage tiles these R15 checks read
            result['expect_text'].pop(path, None)
        for group in ('expect_text', 'expect_absent'):
            for path in list(result[group]):
                if path.split('?')[0] not in pages:
                    del result[group][path]
        for locale in ('en', 'ar'):   # R16: crawlable navigation, collapsed until opened
            for key in NAV_GROUPS:
                result['expect_text']['/%s/?r16=%s' % (locale, key)] = NAV_HTML % key
        result['expect_text'].update(EXPECT_TEXT)
        result['expect_absent'].update(EXPECT_ABSENT)
        return result

    def site_checks(get, manifest, assets):
        result = original_checks(get, manifest, assets)
        for path in manifest['pages']:
            status, body = get(path)
            for key in NAV_GROUPS:
                if status != 200 or NAV_HTML % key not in body:
                    result['failures'].append('%s: missing collapsed %s navigation' % (path, key))
        for path in PRICING_PAGES:
            if path not in manifest['pages']:
                result['failures'].append('%s: the pricing page must be a page again' % path)
        return result

    def facts(args):
        image = engine.inspect(engine.WEBSITE)['Image']
        if image != PARENT_IMAGE:
            served = engine.live_assets(engine.gateway_port())
            engine.require(served == sorted(LIVE_BUILD_ASSETS),
                           'R20 accepts only website R19 or the live document-management build; the server runs %s '
                           'serving %s. Nothing was changed; return this line.' % (image, ', '.join(served)))
        return engine.parent_stage_facts(args)

    engine.make_manifest, engine.site_checks = make_manifest, site_checks
    engine.parent_stage_facts = original_facts
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
