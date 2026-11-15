#!/usr/bin/env python3
"""Website R14: the website follows the live R34 ERP, using the existing website-only guards.

R14 (15 November 2026) removes two overstated claims (the unqualified AI review phrase, a Payroll
Officer role), leads with UAE contractors, rewords the About page, describes AI connections (MCP)
and AI review with their actual status on the Platform page, and adds ten EN/AR pages: Portals,
Data migration (Implementation & Data Centre), Plant & equipment, Quality, HSE & documents, and
What's new, and introduces user packs on the pricing page (owner decision: up to 10 users at $12,
25 for $250, 50 for $450, 100 for $800, 250 for $1,500 a month). 68 canonical pages, 138 declared redirects. The October test-data screenshots are
replaced by English and Arabic captures from the live demo (15 November 2026).
See handover/website-value-review-2026-11-15/README.md.

This assigns a fresh identity; it never reuses the R12 or R13 manifests or receipts. The
underlying controller builds the new image FROM the observed live website image (so cached pages
keep their old content-hashed assets), preserves the private intake configuration and the old
Compose folder for rollback, may only ADD gateway routes, and never touches the ERP.
"""
import importlib.util
from pathlib import Path

# The controller keeps one expected (or forbidden) text per path. Paths the base controller
# already checks get a query-string variant: the website serves the same document for any query.
EXPECT_TEXT = {
    '/en/?r14=hero': 'From BOQ to final account.',
    '/ar/?r14=hero': 'من جدول الكميات إلى الحساب الختامي.',
    '/en/pricing/': '$12 USD per user per month',
    '/en/pricing/?r14=packs': 'The more users, the less each one costs.',
    '/ar/pricing/?r14=packs': 'كلما زاد المستخدمون، قلّت تكلفة كل مستخدم.',
    '/ar/pricing/': '12 دولاراً',
    '/en/demo/': 'After the call, explore JAKH yourself.',
    '/en/platform/?r14=ai': 'AI connections (MCP)',
    '/en/?r14=ai-home': 'connections through MCP',
    '/en/?r14=facts': 'pre-made user access rights',
    '/en/solutions/cost-control-finance-reporting/?r14=cta': 'Know your final cost before it’s too late.',
    '/ar/platform/?r14=ai': 'اتصالات الذكاء الاصطناعي (MCP)',
    '/ar/demo/': 'بعد الاتصال، استكشف JAKH بنفسك.',
    '/en/portals/': 'Bring the consultant, suppliers and clients into the same records.',
    '/ar/portals/': 'أشرك الاستشاري والموردين والعملاء في السجلات نفسها.',
    '/en/data-migration/': 'Move from Excel without retyping.',
    '/ar/data-migration/': 'انتقل من Excel دون إعادة الإدخال.',
    '/en/quality-documents/': 'Quality, safety and documents on the same project record.',
    '/ar/quality-documents/': 'الجودة والسلامة والمستندات على سجل المشروع نفسه.',
    '/en/whats-new/': 'What changed in JAKH, release by release.',
    '/ar/whats-new/': 'ما الذي تغيّر في JAKH، إصداراً بعد إصدار.',
    # R12's plant text moved from the Procurement & site page to its own page in R14.
    '/en/solutions/procurement-site-operations/': 'From the BOQ quantity to the installed, inspected item.',
    '/ar/solutions/procurement-site-operations/': 'دورة حياة المواد',
    '/en/plant-equipment/': 'Straight-line depreciation by month',
    '/ar/plant-equipment/': 'قراءات عداد الساعات',
    '/en/about/?r14=today': 'We are choosing our first contracting teams.',
    # Fresh screenshots from the live demo (15 November 2026), with Arabic twins on Arabic pages.
    '/en/solutions/tendering-estimating/': 'product-estimate-20261115.webp',
    '/ar/solutions/tendering-estimating/': 'product-estimate-ar-20261115.webp',
}
EXPECT_ABSENT = {
    '/en/pricing/': '$7 USD',
    '/ar/pricing/': '7 دولارات',
    '/en/?r14=ai': 'consent-based AI reviews',
    '/ar/?r14=ai': 'مراجعات الذكاء الاصطناعي',
    '/en/platform/': 'consent-based AI reviews',
    '/ar/platform/': 'مراجعات الذكاء الاصطناعي',
    '/en/roles/?r14=payroll': 'Payroll Officer',
    '/ar/roles/?r14=payroll': 'مسؤول الرواتب',
    '/en/about/': 'We are working with our first contracting teams.',
    '/en/solutions/commercial-certificates-variations/': 'product-certificate.webp',
    '/ar/solutions/commercial-certificates-variations/': 'product-certificate.webp',
}


def configure():
    path = Path(__file__).with_name('website_release.py')
    spec = importlib.util.spec_from_file_location('jakh_website_r14_engine', path)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    engine.RELEASE = 'jakh-website-20261115-r14'
    engine.RELEASE_FOLDER = 'website-20261115-r14'
    engine.WEBSITE_TAG = 'jakh-website:20261115-r14'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r14'
    engine.MANIFEST = 'deploy/release/website-r14.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest = engine.make_manifest

    def make_manifest(checkout):
        result = original_manifest(checkout)
        # R12's plant check now lives on the plant page (EXPECT_TEXT); the base entries for the
        # procurement pages are replaced by the material lifecycle text there.
        result['expect_text'].update(EXPECT_TEXT)
        result['expect_absent'].update(EXPECT_ABSENT)
        return result

    engine.make_manifest = make_manifest
    return engine


if __name__ == '__main__':
    configure().main()
