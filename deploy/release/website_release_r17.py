#!/usr/bin/env python3
"""Website R17: no pricing anywhere, and the prepared ERP releases shown as "Next release".

Owner, 22 November 2026: "hide pricing from the website fully, not to be mentioned anywhere" and
"see what's on R47, promote what's missing vs current website".
- The Pricing pages, menu item, calculator, price lines, pack teaser, footer price line, terms
  figures and offer metadata are gone: 66 pages, 140 redirects. The six old pricing addresses
  forward (308) to the demo request page, so no gateway route is removed.
- ERP R44 to R47 are prepared but not live (R43 is the last confirmed live ERP), so payroll and
  payslips, the employee overview, My team, UAE contracts and leave, delegation, vehicle costs,
  dashboards and Studio appear only under a "Next release" label. No WPS claim.
- R16's main JS, CSS and vendor chunk are retained for cached pages.

Same guarded website-only controller as R15 and R16 (R16's navigation gate is repeated here) with
a fresh identity; it accepts only the live R16 image as its parent, never reuses earlier manifests or receipts and never touches the ERP.
"""
import importlib.util
from pathlib import Path
import re

PARENT_IMAGE = 'sha256:5ffab24e7fa957622fef57d1c82545a1b45b45ad12d25154425cab8e80d22fe5'
RETIRED = tuple('/%s/pricing%s' % (locale, tail) for locale in ('en', 'ar') for tail in ('', '/', '/index.html'))
# No price, pack or pricing link on any delivered page (the same words website/tests/subscription.test.mjs refuses).
PRICE_WORDS = re.compile(r'/pricing/|pricing and hosting|see pricing|\$\s?\d|US\$|per user|user packs?|"offers"|"price":'
                         r'|priceCurrency|lowPrice|highPrice|دولار|باقات المستخدمين|باقة|الأسعار والاستضافة', re.I)
NAV_GROUPS = ('platform', 'solutions', 'implementation', 'resources')
NAV_HTML = 'class="nav-dropdown" id="nav-%s" hidden=""'
EXPECT_TEXT = {
    '/en/?r17=next': 'Payroll, payslips and a full view of every employee.',
    '/ar/?r17=next': 'الرواتب وقسائم الراتب ونظرة كاملة على كل موظف.',
    '/en/?r17=link': 'href="/en/whats-new/#next"',
    '/en/whats-new/?r17=next': 'Coming in the next release',
    '/ar/whats-new/?r17=next': 'قريباً في الإصدار القادم',
    '/en/whats-new/?r17=honest': 'Built and tested, but not on the demo yet.',
    '/en/whats-new/?r17=wps': '(WPS) files are not included yet',
    '/en/roles/?r17=badge': 'class="release-badge"',
    '/ar/roles/?r17=badge': 'class="release-badge"',
    '/en/terms/?r17=terms': 'This website does not make a commercial offer.',
    '/en/demo/?r17=demo': 'After the call, explore JAKH yourself.',
}
EXPECT_ABSENT = {
    '/en/?r17=price': 'per user',
    '/ar/?r17=price': 'دولار',
    '/en/?r17=menu': '/en/pricing/',
    '/ar/?r17=menu': '/ar/pricing/',
    '/en/demo/?r17=price': 'per user',
    '/en/contact/?r17=price': 'per user',
    '/en/terms/?r17=price': 'US$',
    '/ar/terms/?r17=price': 'دولار',
    '/en/about/?r17=price': 'pricing',
    '/en/roles/?r17=payroll': 'JAKH does not run payroll',
}


def configure():
    spec = importlib.util.spec_from_file_location('jakh_website_r17_parent', Path(__file__).with_name('website_release_r15.py'))
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.configure()
    engine.RELEASE = 'jakh-website-20261122-r17'
    engine.RELEASE_FOLDER = 'website-20261122-r17'
    engine.WEBSITE_TAG = 'jakh-website:20261122-r17'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r17'
    engine.MANIFEST = 'deploy/release/website-r17.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest, original_checks, original_paths = engine.make_manifest, engine.site_checks, engine.checked_paths
    original_facts = engine.stage_facts

    def make_manifest(checkout):
        result = original_manifest(checkout)
        pages = set(result['pages'])
        for group in ('expect_text', 'expect_absent'):
            for path in list(result[group]):
                # Earlier releases' pricing expectations go with the pricing pages.
                if path.split('?')[0] not in pages or 'pricing' in path:
                    del result[group][path]
        # R8 expected no badge on the roles page; R17 labels the two R44 to R47 tasks there.
        for path in ('/en/roles/', '/ar/roles/'):
            if result['expect_absent'].get(path) == 'release-badge':
                del result['expect_absent'][path]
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
            found = PRICE_WORDS.search(body) if status == 200 else None
            for key in NAV_GROUPS:
                if status != 200 or NAV_HTML % key not in body:
                    result['failures'].append('%s: missing collapsed %s navigation' % (path, key))
            if status != 200 or found:
                result['failures'].append('%s: shows pricing (%s)' % (path, found.group(0) if found else status))
        for path in RETIRED:
            status, _ = get(path)
            if status != 308:
                result['failures'].append('%s %s: the retired pricing address must forward' % (path, status))
        return result

    def facts(args):
        engine.require(engine.inspect(engine.WEBSITE)['Image'] == PARENT_IMAGE,
                       'R17 requires the accepted R16 website image; inspect any newer release before proceeding')
        return original_facts(args)

    def checked_paths(manifest, live_assets):
        # The rehearsal fetches every path site_checks reads, the retired pricing addresses included.
        return list(dict.fromkeys(original_paths(manifest, live_assets) + list(RETIRED)))

    engine.make_manifest, engine.site_checks, engine.checked_paths = make_manifest, site_checks, checked_paths
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
