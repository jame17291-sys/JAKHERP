#!/usr/bin/env python3
"""Website R19: clearer menu, plain headings and a "Why JAKH" block; pricing and all R18 content stay.

Owner, 27 November 2026: "check how the website is put together overall, make sure it's easy to
understand and read, has a good pitch, also note I am about to create a demo library ... not yet",
then "Yes, after R18" to the recommended changes.
- The Platform menu is grouped under Product and Countries (United Arab Emirates, Saudi Arabia);
  the duplicate "Explore all workflows" link is gone.
- Workflow, Solutions and Product tour pages open with plain-sentence headings (search titles unchanged).
- The homepage has a short "Why JAKH" block with four honest reasons (no customers or results claimed).
- 74 pages, 150 redirects, as in R18. R18's main JS and CSS are retained for cached pages.

Same guarded website-only controller as R15 to R18 with a fresh identity; it accepts only the live
R18 image as its parent and never touches the ERP.
"""
import importlib.util
from pathlib import Path

PARENT_IMAGE = 'sha256:4a2c09ddcd4a96a6fc128cf507539e9ec61087cc2c10002385502d55059582fc'
NAV_GROUPS = ('platform', 'solutions', 'implementation', 'resources')
NAV_HTML = 'class="nav-dropdown" id="nav-%s" hidden=""'
PRICING_PAGES = ('/en/pricing/', '/ar/pricing/')
EXPECT_TEXT = {
    # R19 clarity (owner, 27 November 2026).
    '/en/?r19=why': 'An ERP built around how contractors work.',
    '/ar/?r19=why': 'نظام ERP بُني حول طريقة عمل المقاولين.',
    '/en/?r19=menu': '<p class="nav-heading">Countries</p>',
    '/ar/?r19=menu': '<p class="nav-heading">الدول</p>',
    '/en/solutions/?r19=h1': 'Five connected workflows, from tender to final account.',
    '/en/product-tour/?r19=h1': 'Click through real JAKH screens, stage by stage.',
    '/en/solutions/tendering-estimating/?r19=h1': 'Price BOQ items with the Excel source and resource rates in view.',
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
    '/en/?r19=duplicate': 'Explore all workflows',
    '/en/terms/?r18=old': 'This website does not make a commercial offer.',
    '/en/roles/?r17=old-payroll': 'JAKH does not run payroll',
    '/en/gcc-contractors/?r17=old-payroll': 'does not run payroll',
    '/en/?r17=label': 'Next release',
    '/en/whats-new/?r17=label': 'Coming in the next release',
    '/en/platform/?r17=label': 'release-badge',
}


def configure():
    spec = importlib.util.spec_from_file_location('jakh_website_r19_parent', Path(__file__).with_name('website_release_r15.py'))
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.configure()
    engine.RELEASE = 'jakh-website-20261127-r19'
    engine.RELEASE_FOLDER = 'website-20261127-r19'
    engine.WEBSITE_TAG = 'jakh-website:20261127-r19'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r19'
    engine.MANIFEST = 'deploy/release/website-r19.json'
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
                       'R19 requires the accepted R18 website image; inspect any newer release before proceeding')
        return original_facts(args)

    engine.make_manifest, engine.site_checks = make_manifest, site_checks
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
