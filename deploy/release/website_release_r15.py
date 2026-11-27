#!/usr/bin/env python3
"""Website R15: a shorter homepage, sharp screenshots, AI review as released, multi-company.

R15 (owner requests, 15 November 2026, after R14 went live at 16:03 UTC):
- Homepage redesigned on common ERP practice and shortened from nine sections to five: hero with
  two calls to action and one product visual, checkable facts, four outcome pillars, a user-pack
  pricing teaser and one closing call to action. The long sections already live on Platform,
  Solutions, Resources and Request a demo; the documentation section moved to Platform.
- AI review is described as released in checks-only mode (ERP R38, live 15 November 2026 12:09 UTC):
  no model call, nothing leaves the system, read-only, off until an administrator switches it on.
  The AI summary stays "optional, later, set up with you". What's new lists R38.
- Every product screenshot recaptured at 2x from the live demo (1280x800 CSS, WebP 2560 and 1280
  px with srcset), English and Arabic, including the English consultant portal. The R14 images and
  R14's main JS/CSS are retained for cached pages.
- Multi-company management on the Platform page. The footer no longer repeats the top menus.
Pricing (user packs) is unchanged from R14 and still mirrors OPS.

Same guarded website-only controller as R14 (including the e108cfc rehearsal fetch fix), with a
fresh identity; it never reuses the R12-R14 manifests or receipts and never touches the ERP.
"""
import importlib.util
from pathlib import Path

# One expected (or forbidden) text per path; query-string variants check more than one text on a page
# (the website serves the same document for any query).
EXPECT_TEXT = {
    '/en/?r15=hero': 'From BOQ to final account.',
    '/ar/?r15=hero': 'من جدول الكميات إلى الحساب الختامي.',
    '/en/?r15=facts': 'pre-made user access rights',
    '/en/?r15=migration': 'Easy migration',
    '/en/?r15=ai': 'Ask your AI assistant about your projects.',
    '/en/?r15=pillars': 'Know your final cost early',
    '/ar/?r15=pillars': 'اعرف تكلفتك النهائية مبكراً',
    '/en/?r15=pricing': 'From $12 down to $6 per user.',
    '/ar/?r15=pricing': 'من 12 إلى 6 دولارات للمستخدم.',
    '/en/?r15=screens': 'product-portfolio-20261115-2560.webp 2560w',
    '/ar/?r15=screens': 'product-portfolio-ar-20261115-2560.webp 2560w',
    '/en/platform/?r15=ai': 'Released · checks only',
    '/ar/platform/?r15=ai': 'متاحة · فحوص فقط',
    '/en/platform/?r15=companies': 'Run each company separately, in one JAKH.',
    '/ar/platform/?r15=companies': 'أدر كل شركة على حدة، في نظام JAKH واحد.',
    '/en/platform/?r15=docs': 'Knowing how is part of the product.',
    '/en/whats-new/?r15=ai': 'AI review on every screen, checks only',
    '/ar/whats-new/?r15=ai': 'مراجعة بالذكاء الاصطناعي في كل شاشة، فحوص فقط',
    '/en/portals/?r15=screen': 'product-consultant-20261115-1280.webp',
    '/ar/portals/?r15=screen': 'product-consultant-ar-20261115-1280.webp',
    '/en/solutions/tendering-estimating/?r15=screen': 'product-estimate-20261115-2560.webp',
    '/ar/solutions/tendering-estimating/?r15=screen': 'product-estimate-ar-20261115-2560.webp',
    # Unchanged from R14 and still checked: pricing and the R14 pages.
    '/en/pricing/': '$12 per user per month for up to 10 users',
    '/ar/pricing/': '12 دولاراً',
    '/en/pricing/?r15=packs': 'The more users, the less each one costs.',
    '/en/demo/': 'After the call, explore JAKH yourself.',
    '/en/data-migration/': 'Move from Excel without retyping.',
    '/en/quality-documents/': 'Quality, safety and documents on the same project record.',
    '/en/plant-equipment/': 'Straight-line depreciation by month',
    '/en/about/?r15=today': 'We are choosing our first contracting teams.',
}
EXPECT_ABSENT = {
    '/en/?r15=form': 'id="enquiry-form"',
    '/en/?r15=old-ai': 'In preparation',
    '/en/platform/?r15=old-ai': 'not yet released',
    '/ar/platform/?r15=old-ai': 'لم تُطلق بعد',
    '/en/?r15=old-screens': 'product-portfolio-20261104.webp',
    '/en/solutions/tendering-estimating/?r15=old-screens': 'product-estimate-20261115.webp',
    '/en/pricing/?r15=old': '$7 USD',
    '/ar/pricing/?r15=old': '7 دولارات',
    '/en/roles/?r15=payroll': 'Payroll Officer',
    '/ar/roles/?r15=payroll': 'مسؤول الرواتب',
}


def configure():
    path = Path(__file__).with_name('website_release.py')
    spec = importlib.util.spec_from_file_location('jakh_website_r15_engine', path)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    engine.RELEASE = 'jakh-website-20261115-r15'
    engine.RELEASE_FOLDER = 'website-20261115-r15'
    engine.WEBSITE_TAG = 'jakh-website:20261115-r15'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r15'
    engine.MANIFEST = 'deploy/release/website-r15.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest = engine.make_manifest

    def make_manifest(checkout):
        result = original_manifest(checkout)
        # R12's plant text moved to its own page in R14; the material lifecycle replaced it there.
        result['expect_text']['/en/solutions/procurement-site-operations/'] = 'From the BOQ quantity to the installed, inspected item.'
        result['expect_text']['/ar/solutions/procurement-site-operations/'] = 'دورة حياة المواد'
        result['expect_text'].update(EXPECT_TEXT)
        result['expect_absent'].update(EXPECT_ABSENT)
        return result

    engine.make_manifest = make_manifest
    return engine


if __name__ == '__main__':
    configure().main()
