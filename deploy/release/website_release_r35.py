#!/usr/bin/env python3
"""Publish the search and loading fixes of 28 December 2026 over the accepted R34 site.

Earlier controllers carry the parent image ID in their source. R35 reads it from R34's own cut-over receipt on the
server instead: the receipt must be R34's, without failures, and agree with R34's build receipt, and the live website
must run exactly that image. Anything else stops before a change.
"""
import json

from website_release_r34 import EXPECT_TEXT as PREVIOUS_TEXT, EXPECT_ABSENT as PREVIOUS_ABSENT
from website_release_r23 import configure as configure_partner_release

RELEASE_NUMBER = 35
PARENT_RELEASE = 'jakh-website-20261228-r34'
PARENT_FOLDER = 'website-20261228-r34'
# Matches no image, so a controller that never read the receipt accepts no live website.
NO_PARENT = 'sha256:not-read-from-the-r34-receipt'
EXPECT_TEXT = {
    **PREVIOUS_TEXT,
    '/en/?r35=title': '| JAKH ERP</title>',
    '/ar/?r35=title': '| JAKH ERP</title>',
    '/en/egypt/?r35=title': '| JAKH ERP</title>',
    '/ar/middle-east/?r35=title': '| JAKH ERP</title>',
    '/ar/pricing/?r35=font': '<link rel="preload" href="/assets/noto-sans-arabic-arabic-600-normal-',
    '/en/resources/tender-to-project-handover/?r35=definition': 'What is tender handover?',
    '/ar/resources/tender-to-project-handover/?r35=definition': 'ما المقصود بتسليم العطاء؟',
}
EXPECT_ABSENT = {
    **PREVIOUS_ABSENT,
    '/en/saudi-arabia/?r35=dead-link': 'hrsd.gov.sa/hi/',
    '/ar/saudi-arabia/?r35=dead-link': 'hrsd.gov.sa/hi/',
    '/en/pricing/?r35=font': 'as="font"',
}


def accepted_parent(engine):
    """The image R34's cut-over accepted, from its receipts on the server."""
    receipts = {}
    for stage in ('build', 'cutover'):
        path = engine.RELEASES / PARENT_FOLDER / ('%s.receipt.json' % stage)
        engine.require(path.is_file(), 'R35 found no R34 %s receipt on the server. Nothing was changed; return this line.' % stage)
        receipts[stage] = json.loads(path.read_text())
        engine.require((receipts[stage].get('release'), receipts[stage].get('stage')) == (PARENT_RELEASE, stage),
                       'The %s receipt is not R34\'s. Nothing was changed; return this line.' % stage)
    image = receipts['cutover'].get('image')
    engine.require(receipts['cutover'].get('results', {}).get('failures') == [],
                   'R34\'s cut-over receipt is not clean. Nothing was changed; return this line.')
    engine.require(isinstance(image, str) and image.startswith('sha256:') and image == receipts['build'].get('image'),
                   'R34\'s receipts name different images. Nothing was changed; return this line.')
    return image


def configure(parent_image=NO_PARENT):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261228-r35'
    engine.RELEASE_FOLDER = 'website-20261228-r35'
    engine.WEBSITE_TAG = 'jakh-website:20261228-r35'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r35'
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
    if parent_image == NO_PARENT:
        # The ordinary parent gate then runs unchanged, against the image from the receipt.
        engine.VM_STAGES['facts'] = lambda args: configure(accepted_parent(engine)).VM_STAGES['facts'](args)
    return engine


if __name__ == '__main__':
    configure().main()
