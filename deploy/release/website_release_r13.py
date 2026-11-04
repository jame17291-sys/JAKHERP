#!/usr/bin/env python3
"""November website rebuild, using the existing website-only release guards.

This assigns a fresh identity; it never reuses the historical R12 manifest or
receipts. The underlying controller preserves live assets, private intake
configuration, ERP identity and the old Compose directory for rollback.
Server stages still require fresh facts and an actual isolated image rehearsal.
"""
import importlib.util
from pathlib import Path


def configure():
    path = Path(__file__).with_name('website_release.py')
    spec = importlib.util.spec_from_file_location('jakh_website_r13_engine', path)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    engine.RELEASE = 'jakh-website-20261104-r13'
    engine.RELEASE_FOLDER = 'website-20261104-r13'
    engine.WEBSITE_TAG = 'jakh-website:20261104-r13'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r13'
    engine.MANIFEST = 'deploy/release/website-r13.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest = engine.make_manifest

    def make_manifest(checkout):
        result = original_manifest(checkout)
        result['expect_text'].update({
            '/en/': 'Connected projects.',
            '/ar/': 'مشاريع مترابطة.',
            '/en/pricing/': '$10 USD per user per month',
            '/ar/pricing/': '10 دولارات',
            '/en/demo/': 'id="enquiry-form"',
            '/ar/demo/': 'عبّئ النموذج',
            '/en/platform/': 'product-portfolio-20261104.webp',
        })
        result['expect_absent'].update({
            '/en/pricing/': '$7 USD',
            '/ar/pricing/': '7 دولارات',
        })
        return result

    engine.make_manifest = make_manifest
    return engine


if __name__ == '__main__':
    configure().main()
