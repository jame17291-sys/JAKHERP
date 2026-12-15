#!/usr/bin/env python3
"""Website R31: JAKH Enterprises, customer-managed hosting and buyer search titles (owner, 15 December 2026).

Owner, 15 December 2026: "Company name JAKH enterprises"; "Regarding hosting, i want the customer to be in charge of
it ... you can put references storage, speed and location etc etc for the host"; "Being found is a disaster, fix it,
be aware the JAKH shouldnt be the search word". Plus the website part of the owner's fix list of the same day
(45-minute demos, the business email on the contact page, the likely-spam check on the enquiry forms).

- Built on the live R30 source (`work/website-partners-2026-12-03`, commit bfa2acff): the partner programme, the
  header and footer partner links and Ask JAKH stay exactly as live.
- Titles and descriptions lead with what buyers search; the organisation is JAKH Enterprises; the footer reads
  "© 2026 JAKH Enterprises."; Pricing gains the hosting reference requirements (#hosting); every page, the Ask JAKH
  ready answers and the partner commission rules say the customer holds the hosting account and pays the provider.
- The chat knowledge holds no email address (the contact page shows it).
- R30's main JS and CSS are retained for cached pages.

The same guarded controller as R23 to R30 with a fresh identity; it accepts only the live R30 website image as its
parent and never touches the ERP.
"""
from website_release_r23 import configure as configure_partner_release

RELEASE_NUMBER = 31
PARENT_IMAGE = 'sha256:8ba4bbd84d70df1100ddb7e4b02dbf42f35d66293ddf433929adade1101c4492'  # R30, observed live 15 December 2026
EXPECT_TEXT = {
    '/en/pricing/?r31=title': '<title>Construction ERP Pricing: $12 down to $6 per User | JAKH</title>',
    '/en/pricing/?r31=hosting': 'id="hosting"',
    '/en/pricing/?r31=provider': 'pays the provider directly',
    '/en/?r31=footer': '© 2026 JAKH Enterprises.',
    '/ar/?r31=footer': '© 2026 JAKH Enterprises.',
    '/en/?r31=organisation': '"name":"JAKH Enterprises"',
    '/en/demo/?r31=length': 'Allow around 45 minutes',
    '/en/contact/?r31=email': 'erpjakh@gmail.com',
    '/en/partners/?r31=partners-kept': 'Introduce a contractor. Earn 20% commission on their subscription.',
    '/en/?r31=header-kept': '>DEMO request</a><a class="button header-partner" href="/en/partners/"',
}
EXPECT_ABSENT = {
    '/en/pricing/?r31=google': 'paid directly to Google',
    '/ar/pricing/?r31=google': 'مباشرة إلى Google',
    '/en/demo/?r31=thirty': '30-minute',
    '/ar/demo/?r31=thirty': '30 دقيقة',
    '/en/partners/?r31=google-hosting': 'Google hosting costs',
    '/en/?r31=old-footer': '© 2026 JAKH. ',
}


def configure(parent_image=PARENT_IMAGE):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261215-r31'
    engine.RELEASE_FOLDER = 'website-20261215-r31'
    engine.WEBSITE_TAG = 'jakh-website:20261215-r31'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r31'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    partner_manifest = engine.make_manifest

    def make_manifest(checkout):
        result = partner_manifest(checkout)
        result['expect_text'].update(EXPECT_TEXT)
        result['expect_absent'].update(EXPECT_ABSENT)
        return result

    engine.make_manifest = make_manifest
    return engine


if __name__ == '__main__':
    configure().main()
