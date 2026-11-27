#!/usr/bin/env python3
"""Website R18: pricing is back; everything else from R17 stays.

Owner, 27 November 2026: "i changed my mind, return the pricing to the website". R17 (live since
23 November 2026) had removed it on the owner's request of 22 November.
- The Pricing pages (/en/pricing/, /ar/pricing/), the menu item, the pack grid, calculator and
  questions, the homepage pack teaser (after the People & payroll section), the footer price line,
  the price lines on the demo, contact, guide and tour pages, the subscription terms and the offer
  metadata return as they were in R16. User packs still come from website/scripts/commercial-offer.mjs,
  the same file OPS checks.
- R17's pages stay: Saudi Arabia, People & payroll, AI and MCP, the Platform hub, WPS and the
  other ERP features where they belong. The homepage tab title and the About heading now name
  Saudi Arabia, like the hero. 74 pages, 150 redirects.
- The pricing addresses are pages again instead of forwarding to the demo page, so the gateway
  keeps the same exact routes. R17's main JS and CSS are retained for cached pages.

Same guarded website-only controller as R15 to R17 (R16's navigation gate repeated) with a fresh
identity; it accepts only the live R17 image as its parent and never touches the ERP.
"""
import importlib.util
from pathlib import Path

PARENT_IMAGE = 'sha256:759db83c9cce4eb682bdcd9327085fb9ffa8590bffe5072300baae75a58e83aa'
NAV_GROUPS = ('platform', 'solutions', 'implementation', 'resources')
NAV_HTML = 'class="nav-dropdown" id="nav-%s" hidden=""'
PRICING_PAGES = ('/en/pricing/', '/ar/pricing/')
EXPECT_TEXT = {
    # Pricing is back (owner, 27 November 2026).
    '/en/pricing/?r18=title': 'Every app. Lower prices for bigger teams.',
    '/ar/pricing/?r18=title': 'كل التطبيقات. أسعار أقل للفرق الأكبر.',
    '/en/?r18=teaser': 'Every app. From $12 down to $6 per user.',
    '/en/?r18=menu': 'href="/en/pricing/"',
    '/ar/?r18=menu': 'href="/ar/pricing/"',
    '/en/terms/?r18=terms': 'US$12 per user per month',
    '/en/demo/?r18=price': 'See pricing and hosting',
    '/en/?r18=tab': 'Construction ERP for UAE and Saudi Contractors | JAKH',
    '/en/about/?r18=saudi': 'A new ERP for contractors in the UAE and Saudi Arabia.',
    # R17's pages and content stay.
    '/en/?r17=people': 'HR, payroll and WPS, connected to your projects.',
    '/ar/?r17=people': 'الموارد البشرية والرواتب ونظام حماية الأجور، مرتبطة بمشاريعك.',
    '/en/people-payroll/': 'Your people and payroll in the same system as your projects.',
    '/en/people-payroll/?r17=wps': 'The Wage Protection System (WPS) salary file',
    '/en/ai/': 'Ask your AI assistant about your projects.',
    '/en/ai/?r17=checks': 'no AI model is called',
    '/en/platform/?r17=hub': 'class="container platform-hub"',
    '/en/platform/?r17=tabs': 'class="container platform-module-tabs"',
    '/en/saudi-arabia/': 'For contracting teams in Saudi Arabia',
    '/ar/saudi-arabia/': 'لفرق المقاولات في المملكة العربية السعودية',
    '/en/?r17=hero': 'ERP FOR CONTRACTORS IN THE UAE AND SAUDI ARABIA',
    '/en/gcc-contractors/?r17=wps': 'prepares the WPS salary file',
}
EXPECT_ABSENT = {
    '/en/terms/?r18=old': 'This website does not make a commercial offer.',
    '/en/roles/?r17=old-payroll': 'JAKH does not run payroll',
    '/en/gcc-contractors/?r17=old-payroll': 'does not run payroll',
    '/en/?r17=label': 'Next release',
    '/en/whats-new/?r17=label': 'Coming in the next release',
    '/en/platform/?r17=label': 'release-badge',
}


def configure():
    spec = importlib.util.spec_from_file_location('jakh_website_r18_parent', Path(__file__).with_name('website_release_r15.py'))
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.configure()
    engine.RELEASE = 'jakh-website-20261127-r18'
    engine.RELEASE_FOLDER = 'website-20261127-r18'
    engine.WEBSITE_TAG = 'jakh-website:20261127-r18'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r18'
    engine.MANIFEST = 'deploy/release/website-r18.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest, original_checks, original_facts = engine.make_manifest, engine.site_checks, engine.stage_facts

    def make_manifest(checkout):
        result = original_manifest(checkout)
        pages = set(result['pages'])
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
        engine.require(engine.inspect(engine.WEBSITE)['Image'] == PARENT_IMAGE,
                       'R18 requires the accepted R17 website image; inspect any newer release before proceeding')
        return original_facts(args)

    engine.make_manifest, engine.site_checks = make_manifest, site_checks
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
