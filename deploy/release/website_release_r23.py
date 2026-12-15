#!/usr/bin/env python3
"""Website R23: JAKH Enterprises, customer-managed hosting and search titles (15 December 2026).

Owner, 15 December 2026, answering the website review: "Company name JAKH enterprises"; "Regarding hosting, i want
the customer to be in charge of it ... you can put references storage, speed and location etc etc for the host";
"Being found is a disaster, fix it, be aware the JAKH shouldnt be the search word".
- JAKH Enterprises is the company in the Organization data, footer, About, terms and privacy pages. No licence
  number, address, phone or founder is added (none supplied).
- Hosting is the customer's: they open the server account and pay the provider. Pricing gains a "Reference
  requirements" list (#hosting: server, storage, speed, location, system, backups, access, cost) taken from the
  customer server runbook; "paid directly to Google" and "Google Cloud hosting" are gone from the buyer pages.
- Titles and descriptions of the home, solution, GCC, pricing and About pages lead with what buyers search
  (construction ERP software UAE/Saudi, construction accounting, estimating, project management, payment
  certificates; Arabic برنامج مقاولات, برنامج محاسبة مقاولات, برنامج مستخلصات), with JAKH at the end.
- Demonstrations are 45 minutes everywhere (the queued fix; 30 minutes is gone).
- Also carries the owner's 15 December fix list merged from main (commit 1766d83): business email on the contact
  page, a likely-spam check on enquiries (still accepted, filed as spam in the CRM), 45-minute demo wording.
- 72 pages and 152 redirects as in R22. R21's main JS and CSS (still served by R22) are retained for cached pages;
  the vendor chunk is rebuilt unchanged. 404 page, favicon and the ERP paths stay as in R22.

Same guarded website-only controller as R15 to R22 with a fresh identity; it accepts only the live R22 image as its
parent and never touches the ERP.
"""
import importlib.util
from pathlib import Path

PARENT_IMAGE = 'sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697'  # R22
NAV_GROUPS = ('platform', 'solutions', 'implementation', 'resources')
NAV_HTML = 'class="nav-dropdown" id="nav-%s" hidden=""'
PRICING_PAGES = ('/en/pricing/', '/ar/pricing/')
R15_HOME_TILES = ('/en/?r15=facts', '/en/?r15=migration', '/ar/?r15=facts', '/ar/?r15=migration')
ICON_HTML = '<link rel="icon" href="/assets/jakh-icon.svg" type="image/svg+xml"/>'
NOT_FOUND_TITLE = '<title>Page not found | JAKH ERP</title>'
# R22: answered by the website's 404 page through the gateway.
NOT_FOUND_PATHS = ('/r23-no-such-page', '/humans.txt', '/en/r23-no-such-page/', '/site-routes.json')
# R22: still the ERP's, so still a 302 to the same path at demo.jakh.net through the gateway.
ERP_PATHS = ('/web/login', '/my/orders', '/odoo', '/report/pdf/r23/1', '/jakh_branding/static/r23.png', '/websocket')
EXPECT_TEXT = {
    # R23 (owner, 15 December 2026).
    '/en/?r23=title': '<title>Construction ERP Software for UAE &amp; Saudi Contractors | JAKH</title>',
    '/ar/?r23=title': '<title>برنامج مقاولات ومحاسبة ERP للإمارات والسعودية | JAKH</title>',
    '/en/?r23=company': '"name":"JAKH Enterprises","alternateName":["JAKH","JAKH ERP"]',
    '/en/?r23=footer': '© 2026 JAKH Enterprises.',
    '/ar/?r23=footer': '© 2026 JAKH Enterprises.',
    '/en/about/?r23=company': 'JAKH ERP is built and offered by JAKH Enterprises.',
    '/ar/about/?r23=company': 'تطوّر JAKH Enterprises نظام JAKH ERP وتقدّمه.',
    '/en/pricing/?r23=hosting': '<section class="container hosting-explanation" id="hosting">',
    '/en/pricing/?r23=storage': '<dt>Storage</dt>',
    '/en/pricing/?r23=location': '<dt>Location</dt>',
    '/ar/pricing/?r23=storage': '<dt>التخزين</dt>',
    '/en/pricing/?r23=pays': 'pays the provider directly',
    '/en/solutions/cost-control-finance-reporting/?r23=title':
        '<title>Construction Accounting, Cost Control &amp; Reporting | JAKH ERP</title>',
    '/en/gcc-contractors/?r23=title': '<title>Construction ERP UAE: VAT, E-invoicing &amp; Arabic | JAKH ERP</title>',
    '/en/demo/?r23=45': 'Allow around 45 minutes',
    '/en/contact/?r23=email': 'erpjakh@gmail.com',
    '/en/demo/?r23=title': '<title>Request a 45-Minute Construction ERP Demo | JAKH ERP</title>',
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
    '/en/pricing/?r23=google': 'paid directly to Google',
    '/ar/pricing/?r23=google': 'مباشرة إلى Google',
    '/en/?r23=google': 'Google Cloud hosting is separate',
    '/en/demo/?r23=30': '30-minute',
    '/ar/demo/?r23=30': '30 دقيقة',
    '/en/about/?r23=old-title': '<title>About JAKH ERP',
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
    spec = importlib.util.spec_from_file_location('jakh_website_r23_parent', Path(__file__).with_name('website_release_r15.py'))
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.configure()
    engine.RELEASE = 'jakh-website-20261215-r23'
    engine.RELEASE_FOLDER = 'website-20261215-r23'
    engine.WEBSITE_TAG = 'jakh-website:20261215-r23'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r23'
    engine.MANIFEST = 'deploy/release/website-r23.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest, original_checks, original_facts = engine.make_manifest, engine.site_checks, engine.stage_facts
    original_paths, original_erp_answers = engine.checked_paths, engine.erp_answers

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
        status, body = get('/favicon.ico')
        if status != 200 or not body:
            result['failures'].append('/favicon.ico %s' % status)
        for path in NOT_FOUND_PATHS:
            status, body = get(path)
            if status != 404 or NOT_FOUND_TITLE not in body:
                result['failures'].append('%s: expected the 404 page, got %s' % (path, status))
        return result

    def checked_paths(manifest, live_assets):
        return list(dict.fromkeys(original_paths(manifest, live_assets) + ['/favicon.ico', *NOT_FOUND_PATHS]))

    def erp_answers(port):
        """The ERP's paths still reach demo.jakh.net (before the new route map, every unknown path did)."""
        if not original_erp_answers(port):
            return False
        for path in ERP_PATHS:
            status, headers, _body = engine.http_full(port, path)
            if status != 302 or dict(headers).get('location') != 'https://demo.jakh.net' + path:
                print('R23: %s answered %s %s' % (path, status, dict(headers).get('location')), flush=True)
                return False
        return True

    def facts(args):
        engine.require(engine.inspect(engine.WEBSITE)['Image'] == PARENT_IMAGE,
                       'R23 requires the accepted R22 website image; inspect any newer release before proceeding. '
                       'Nothing was changed; return this line.')
        return original_facts(args)

    engine.make_manifest, engine.site_checks = make_manifest, site_checks
    engine.checked_paths, engine.erp_answers = checked_paths, erp_answers
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
