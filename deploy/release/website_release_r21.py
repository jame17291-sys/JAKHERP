#!/usr/bin/env python3
"""Website R21: search and sharing fixes found by the 1 December 2026 SEO check of jakh.net.

Owner, 1 December 2026: "Check JAKH ERP SEO is set up perfectly", then "Yes" to preparing R21 and
"Use shorter titles" for the eight long titles.
- Site icon on every page (SVG, 192 px PNG, Apple touch icon under /assets/); jakh.net/favicon.ico
  itself still forwards to the demo ERP (a gateway change, not part of this release).
- Each guide shares its own 1200 x 630 cover image (Open Graph, X and the article data).
- Breadcrumb data says Home / Resources / Solutions, as the visible breadcrumbs do.
- The Certificates & variations solution page lists all six of its guides.
- Resources, Portals and Move from Excel no longer jump from the main heading to a third-level one.
- Pricing breadcrumb text meets the 4.5:1 contrast minimum; eight titles shortened (owner-approved).
- 72 pages, 152 redirects, as in R20. R20's main JS and CSS are retained for cached pages; the vendor
  chunk is rebuilt unchanged.

Same guarded website-only controller as R15 to R20 with a fresh identity; it accepts only the live
R20 image as its parent and never touches the ERP.
"""
import importlib.util
from pathlib import Path

PARENT_IMAGE = 'sha256:c6901667e9a154b50e1dced37a646bbdca24369eb7f5999606a528b64cab5fc6'  # R20
NAV_GROUPS = ('platform', 'solutions', 'implementation', 'resources')
NAV_HTML = 'class="nav-dropdown" id="nav-%s" hidden=""'
PRICING_PAGES = ('/en/pricing/', '/ar/pricing/')
R15_HOME_TILES = ('/en/?r15=facts', '/en/?r15=migration', '/ar/?r15=facts', '/ar/?r15=migration')
ICON_HTML = '<link rel="icon" href="/assets/jakh-icon.svg" type="image/svg+xml"/>'
EXPECT_TEXT = {
    # R21 (owner, 1 December 2026).
    '/en/?r21=icon': ICON_HTML,
    '/ar/?r21=icon': ICON_HTML,
    '/en/?r21=apple': '<link rel="apple-touch-icon" href="/assets/jakh-icon-180.png"/>',
    '/en/resources/retention-release-checklist/?r21=share':
        '<meta property="og:image" content="https://jakh.net/assets/share-retention-release-checklist.png"/>',
    '/ar/resources/progress-payment-certificates/?r21=share':
        '<meta property="og:image" content="https://jakh.net/assets/share-progress-payment-certificates.png"/>',
    '/en/pricing/?r21=crumb': '"position":1,"name":"Home","item":"https://jakh.net/en/"',
    '/ar/pricing/?r21=crumb': '"position":1,"name":"الرئيسية","item":"https://jakh.net/ar/"',
    '/en/solutions/commercial-certificates-variations/?r21=guides': 'href="/en/resources/variation-billing-register/"',
    '/ar/solutions/commercial-certificates-variations/?r21=guides': 'href="/ar/resources/retention-release-checklist/"',
    '/en/resources/?r21=heading': '<h2 class="visually-hidden">All guides</h2>',
    '/en/portals/?r21=heading': '<h2 class="visually-hidden">Who works in each portal</h2>',
    '/en/data-migration/?r21=heading': '<h2 class="visually-hidden">How an import works, step by step</h2>',
    '/en/saudi-arabia/?r21=title': '<title>Saudi Construction ERP: SAR, VAT, Qiwa &amp; ZATCA | JAKH ERP</title>',
    '/ar/people-payroll/?r21=title': '<title>الموارد البشرية والرواتب وحماية الأجور لمقاولي الإمارات | JAKH ERP</title>',
    # R20 and earlier content stays.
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
    '/en/?r21=old-crumb': '"position":1,"name":"Construction ERP for UAE',
    '/en/saudi-arabia/?r21=old-title': 'Construction ERP for Saudi Arabia: SAR, 15% VAT',
    '/en/about/?r20=payroll': 'does not run payroll',
    '/en/?r20=whatsnew': '/en/whats-new/',
    '/en/roles/?r20=band': 'subscription-summary',
    '/en/?r20=jargon': 'AI + MCP',
    '/ar/platform/?r20=english': 'Explore this page in English',
    '/en/?r19=duplicate': 'Explore all workflows',
}


def configure():
    spec = importlib.util.spec_from_file_location('jakh_website_r21_parent', Path(__file__).with_name('website_release_r15.py'))
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.configure()
    engine.RELEASE = 'jakh-website-20261201-r21'
    engine.RELEASE_FOLDER = 'website-20261201-r21'
    engine.WEBSITE_TAG = 'jakh-website:20261201-r21'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r21'
    engine.MANIFEST = 'deploy/release/website-r21.json'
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
            if status != 200 or ICON_HTML not in body:
                result['failures'].append('%s: missing the site icon' % path)
        for path in PRICING_PAGES:
            if path not in manifest['pages']:
                result['failures'].append('%s: the pricing page must be a page again' % path)
        return result

    def facts(args):
        engine.require(engine.inspect(engine.WEBSITE)['Image'] == PARENT_IMAGE,
                       'R21 requires the accepted R20 website image; inspect any newer release before proceeding. '
                       'Nothing was changed; return this line.')
        return original_facts(args)

    engine.make_manifest, engine.site_checks = make_manifest, site_checks
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
