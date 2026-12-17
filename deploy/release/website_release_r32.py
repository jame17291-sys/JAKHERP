#!/usr/bin/env python3
"""Website R32: hosting follows the JAKH-run server model (owner, 17 December 2026).

Owner, 17 December 2026: "let's work on correction the website and things related to hosting on jakh.net and amend
to this recommendation" (the client onboarding guide: the client opens a Google Cloud billing account in its own name
and pays Google directly; JAKH creates, runs and administers the server on it; server access stays with JAKH; the
client owns its data). After seeing the wording and a preview: "Merge and prepare now".

- Built on the live R31 source (`main` at 5cfba19, merged 16 December 2026 with the owner's yes).
- Pricing (hosting section, FAQ, calculator note, reference requirements), the homepage teaser, About, demo and contact
  panels, the implementation step, the UAE and Saudi readiness lists, the Terms intro and hosting section, the pricing
  search description and offer data, and the Ask JAKH ready answers now say Google bills the client for hosting and
  JAKH runs the server. The Terms wording adds no licence or no-copying clause (the JAKH modules are still LGPL-3).
- R31's main JS is retained for cached pages; R31's CSS and vendor chunk are rebuilt unchanged.

The same guarded controller as R23 to R31 with a fresh identity; it accepts only the live R31 website image as its
parent and never touches the ERP.
"""
from website_release_r23 import configure as configure_partner_release

RELEASE_NUMBER = 32
PARENT_IMAGE = 'sha256:dedb74fdeba40a39accd4020b779029ab7b4bc8ee79396c1532b5c8e86de2429'  # R31, live since 16 December 2026 08:26Z
EXPECT_TEXT = {
    '/en/pricing/?r32=title': '<title>Construction ERP Pricing: $12 down to $6 per User | JAKH</title>',
    '/en/pricing/?r32=hosting': 'id="hosting"',
    '/en/pricing/?r32=heading': 'You pay Google. JAKH runs your server.',
    '/en/pricing/?r32=access': 'Access to the server itself stays with JAKH.',
    '/en/pricing/?r32=data': 'Your data stays yours',
    '/ar/pricing/?r32=heading': 'تدفع لـ Google، وتشغّل JAKH خادمك.',
    '/en/terms/?r32=hosting': 'Hosting: your company pays Google, JAKH runs the server',
    '/en/terms/?r32=data': 'how it is returned when the subscription ends is set out in your written agreement',
    '/en/demo/?r32=shared': 'Hosting is separate: Google bills your company directly for the server, and JAKH runs it.',
    '/ar/demo/?r32=shared': 'الاستضافة منفصلة: تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله.',
    '/en/?r32=footer': '© 2026 JAKH Enterprises.',
    '/ar/?r32=footer': '© 2026 JAKH Enterprises.',
    '/en/?r32=organisation': '"name":"JAKH Enterprises"',
    '/en/demo/?r32=length': 'Allow around 45 minutes',
    '/en/contact/?r32=email': 'erpjakh@gmail.com',
    '/en/partners/?r32=partners-kept': 'Introduce a contractor. Earn 20% commission on their subscription.',
    '/en/?r32=header-kept': '>DEMO request</a><a class="button header-partner" href="/en/partners/"',
}
EXPECT_ABSENT = {
    '/en/pricing/?r32=provider': 'pays the provider directly',
    '/en/pricing/?r32=own-account': 'in your own account',
    '/en/pricing/?r32=other-provider': 'another provider is reviewed',
    '/ar/pricing/?r32=own-account': 'خادمك، في حساب شركتك',
    '/en/terms/?r32=owns': 'owns the server',
    '/ar/terms/?r32=owns': 'وتملك الخادم',
    '/en/demo/?r32=holds': 'holds the server account',
    '/en/demo/?r32=thirty': '30-minute',
    '/en/?r32=old-footer': '© 2026 JAKH. ',
}


def configure(parent_image=PARENT_IMAGE):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261217-r32'
    engine.RELEASE_FOLDER = 'website-20261217-r32'
    engine.WEBSITE_TAG = 'jakh-website:20261217-r32'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r32'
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
