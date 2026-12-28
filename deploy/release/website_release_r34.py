#!/usr/bin/env python3
"""Publish bilingual regional pages and enquiry qualification over the verified R33 site."""
from website_release_r33 import EXPECT_TEXT as PREVIOUS_TEXT, EXPECT_ABSENT
from website_release_r23 import configure as configure_partner_release

RELEASE_NUMBER = 34
PARENT_IMAGE = 'sha256:b8f2bebb40a3129ab037ec266a54be59ef4210d6a953440e87b5821f40ecbb00'
EXPECT_TEXT = {
    **PREVIOUS_TEXT,
    '/en/egypt/': 'Reconcile a subcontractor claim',
    '/ar/egypt/': 'مراجعة مستخلص مقاول الباطن',
    '/en/middle-east/': 'Plan by country',
    '/ar/middle-east/': 'خطة لكل دولة',
    '/en/partners/?region=1': 'Where can you introduce contractors?',
    '/ar/partners/?region=1': 'في أي سوق يمكنك إحالة شركات مقاولات؟',
}


def configure(parent_image=PARENT_IMAGE):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261228-r34'
    engine.RELEASE_FOLDER = 'website-20261228-r34'
    engine.WEBSITE_TAG = 'jakh-website:20261228-r34'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r34'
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
