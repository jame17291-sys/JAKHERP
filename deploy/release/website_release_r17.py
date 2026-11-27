#!/usr/bin/env python3
"""Website R17: no pricing anywhere; people, payroll and WPS shown where they belong.

Owner, 22 November 2026: "hide pricing from the website fully, not to be mentioned anywhere",
"see what's on R47, promote what's missing vs current website", then "do not add them as what is
new ... put everything where it belongs, no new or old category, also, add WPS, even if it's not
yet live".
- The Pricing pages, menu item, calculator, price lines, pack teaser, footer price line, terms
  figures and offer metadata are gone. The six old pricing addresses forward (308) to the demo
  request page, so no gateway route is removed.
- New pages: Saudi Arabia (owner: "saudi page is missing, while the ERP supports it"), People &
  payroll, and AI and MCP (owner: "same for AI ... make it more detailed and invest in it").
  The Platform page is a shorter hub with the five workflows in one tabbed block.
  72 pages, 152 redirects.
- People, HR and payroll (ERP R44 to R47) are part of the product pages with no release label:
  the People & payroll page and homepage teaser, roles page tasks, vehicle costs on the plant
  page and the UAE requirements card. Payroll and the WPS salary file are listed at the owner's
  instruction although they are not on the demo yet.
- R16's main JS, CSS and vendor chunk are retained for cached pages.

Same guarded website-only controller as R15 and R16 (R16's navigation gate is repeated here) with
a fresh identity; it accepts only the live R16 image as its parent, never reuses earlier manifests
or receipts and never touches the ERP.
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
    '/en/?r17=people': 'HR, payroll and WPS, connected to your projects.',
    '/ar/?r17=people': 'الموارد البشرية والرواتب ونظام حماية الأجور، مرتبطة بمشاريعك.',
    '/en/?r17=link': 'href="/en/people-payroll/"',
    '/en/people-payroll/': 'Your people and payroll in the same system as your projects.',
    '/en/people-payroll/?r17=wps': 'The Wage Protection System (WPS) salary file',
    '/ar/people-payroll/': 'ملف الرواتب لنظام حماية الأجور (WPS)',
    '/en/ai/': 'Ask your AI assistant about your projects.',
    '/ar/ai/': 'اسأل مساعد الذكاء الاصطناعي عن مشاريعك.',
    '/en/ai/?r17=checks': 'no AI model is called',
    '/en/ai/?r17=never': 'It does not approve, post, pay or delete anything.',
    '/en/?r17=ai': 'href="/en/ai/"',
    '/en/platform/?r17=hub': 'class="container platform-hub"',
    '/en/platform/?r17=tabs': 'class="container platform-module-tabs"',
    '/en/roles/?r17=payroll': 'Monthly payroll, English and Arabic payslips and the WPS salary file',
    '/en/plant-equipment/?r17=fleet': 'Salik and Darb tolls',
    '/en/gcc-contractors/?r17=wps': 'prepares the WPS salary file',
    '/en/saudi-arabia/': 'For contracting teams in Saudi Arabia',
    '/ar/saudi-arabia/': 'لفرق المقاولات في المملكة العربية السعودية',
    '/en/saudi-arabia/?r17=vat': '15% standard VAT',
    '/en/?r17=saudi': 'href="/en/saudi-arabia/"',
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
    '/en/roles/?r17=old-payroll': 'JAKH does not run payroll',
    '/en/gcc-contractors/?r17=old-payroll': 'does not run payroll',
    # No "new" or "next release" category anywhere (owner, 22 November 2026).
    '/en/?r17=label': 'Next release',
    '/en/whats-new/?r17=label': 'Coming in the next release',
    '/en/platform/?r17=label': 'release-badge',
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
