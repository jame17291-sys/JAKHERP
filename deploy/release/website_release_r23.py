#!/usr/bin/env python3
"""Website R23: the referral partner programme (owner, 3 December 2026).

Owner, 3 December 2026: a landing page on jakh.net for a partner referral programme with the 20% commission, a
simple portal to register referrals, and a short partner agreement, "political and easy". The owner's rules:
20% of the first year's annual recurring revenue, after discount, excluding VAT, nothing on implementation or set-up
fees; paid after the customer has fully paid its first year; by bank transfer, bank fees not on JAKH; anyone can join
(freelancer or company).

- Four new pages: /en/partners/, /ar/partners/ (the programme, the commission rules with a worked example from the
  published Team pack, two forms: apply to join and register a referral) and /en/partners/agreement/,
  /ar/partners/agreement/ (Referral Partner Agreement, version 1.0, 3 December 2026). 76 pages, 160 redirects.
- The two forms use the existing /api/enquiries contract with two new types, `partner` (company optional) and
  `referral` (the client is the enquirer; the partner, the client's permission and the agreement version are in the
  message). They are saved in OPS (JAKH CRM) as "Partner application" and "Partner referral"; OPS must know the two
  types before this release, otherwise the website falls back to its email delivery.
- The footer adds "Partner programme" next to About, Privacy and Website terms.
- Header (owner, 3 December 2026): "Fill in the form" becomes "DEMO request", with "Become a partner" beside it
  (in the menu on phones and tablets).
- R22's main JS and CSS are retained for cached pages.

Same guarded website-only controller as R15 to R22 with a fresh identity; it accepts only the live R22 image as its
parent and never touches the ERP. The route map only adds the four pages and their redirects.
"""
import importlib.util
from pathlib import Path

PARENT_IMAGE = 'sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697'  # R22
PARTNER_PAGES = ('/en/partners/', '/ar/partners/', '/en/partners/agreement/', '/ar/partners/agreement/')
EXPECT_TEXT = {
    '/en/partners/?r23=commission': 'Introduce a contractor. Earn 20% of their first year.',
    '/en/partners/?r23=vat': 'VAT and any other taxes are not included.',
    '/en/partners/?r23=fees': 'Bank and transfer charges are on the partner’s side.',
    '/en/partners/?r23=forms': 'id="partner-panel-register"',
    '/ar/partners/?r23=commission': 'عرّفنا بشركة مقاولات، واحصل على 20% من سنتها الأولى.',
    '/en/partners/agreement/?r23=version': 'Version 1.0, 3 December 2026',
    '/ar/partners/agreement/?r23=version': 'الإصدار 1.0، 3 ديسمبر 2026',
    '/en/?r23=footer': 'href="/en/partners/"',
    '/ar/?r23=footer': 'href="/ar/partners/"',
    '/en/?r23=header': '>DEMO request</a><a class="button header-partner" href="/en/partners/"',
    '/ar/?r23=header': '>اطلب عرضاً توضيحياً</a><a class="button header-partner" href="/ar/partners/"',
}
EXPECT_ABSENT = {
    '/en/partners/?r23=recipient': 'mailto:',
    '/ar/partners/?r23=recipient': 'mailto:',
    '/en/?r23=old-button': '>Fill in the form</a>',
}


def load_r22():
    spec = importlib.util.spec_from_file_location('jakh_website_r22_parent', Path(__file__).with_name('website_release_r22.py'))
    r22 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r22)
    # R22's own parent check reads this module value when it runs: R23's parent is the live R22 image. R23 checks
    # it first with its own message, so R22's wording is never shown.
    r22.PARENT_IMAGE = PARENT_IMAGE
    return r22


def configure():
    engine = load_r22().configure()
    engine.RELEASE = 'jakh-website-20261203-r23'
    engine.RELEASE_FOLDER = 'website-20261203-r23'
    engine.WEBSITE_TAG = 'jakh-website:20261203-r23'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r23'
    engine.MANIFEST = 'deploy/release/website-r23.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    r22_manifest, r22_checks, r22_facts = engine.make_manifest, engine.site_checks, engine.stage_facts

    def make_manifest(checkout):
        result = r22_manifest(checkout)
        result['expect_text'].update(EXPECT_TEXT)
        result['expect_absent'].update(EXPECT_ABSENT)
        return result

    def site_checks(get, manifest, assets):
        result = r22_checks(get, manifest, assets)
        for path in PARTNER_PAGES:
            if path not in manifest['pages']:
                result['failures'].append('%s: the partner page is missing from the release' % path)
        return result

    def facts(args):
        engine.require(engine.inspect(engine.WEBSITE)['Image'] == PARENT_IMAGE,
                       'R23 requires the accepted R22 website image; inspect any newer release before proceeding. '
                       'Nothing was changed; return this line.')
        return r22_facts(args)

    engine.make_manifest, engine.site_checks = make_manifest, site_checks
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
