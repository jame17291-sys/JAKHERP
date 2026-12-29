#!/usr/bin/env python3
"""Publish the menu without its Countries section and without the country pages over the accepted R35 site.

Owner, 29 December 2026: "remove this section from the website fully, not needed" and "Remove the pages too". The eight
country addresses (English and Arabic) leave the page list and answer with a forward to the homepage in the same
language, so the gateway map loses no route. Like R35, this controller reads its parent image from the previous
release's own receipts on the server and stops before a change when they are missing, foreign, failed or disagree.
"""
import json

from website_release_r35 import EXPECT_TEXT as PREVIOUS_TEXT, EXPECT_ABSENT as PREVIOUS_ABSENT
from website_release_r23 import configure as configure_partner_release

RELEASE_NUMBER = 36
PARENT_RELEASE = 'jakh-website-20261228-r35'
PARENT_FOLDER = 'website-20261228-r35'
# Matches no image, so a controller that never read the receipt accepts no live website.
NO_PARENT = 'sha256:not-read-from-the-r35-receipt'
RETIRED_PAGES = tuple('/%s/%s/' % (locale, page) for locale in ('en', 'ar')
                      for page in ('gcc-contractors', 'saudi-arabia', 'egypt', 'middle-east'))
EXPECT_ABSENT_NEW = {
    '/en/?r36=menu': '<p class="nav-heading">Countries</p>',
    '/ar/?r36=menu': '<p class="nav-heading">الدول</p>',
    '/en/platform/?r36=link': 'href="/en/saudi-arabia/"',
    '/ar/platform/?r36=link': 'href="/ar/saudi-arabia/"',
    '/sitemap.xml?r36=pages': '/egypt/',
}
EXPECT_TEXT_NEW = {
    '/en/?r36=product': '<p class="nav-heading">Product</p>',
    '/ar/?r36=product': '<p class="nav-heading">المنتج</p>',
}


def kept(checks):
    """Earlier releases' checks without those that read a retired page or R19's Countries heading."""
    return {path: text for path, text in checks.items()
            if path.split('?')[0] not in RETIRED_PAGES and path != '/en/?r19=menu'}


EXPECT_TEXT = {**kept(PREVIOUS_TEXT), **EXPECT_TEXT_NEW}
EXPECT_ABSENT = {**kept(PREVIOUS_ABSENT), **EXPECT_ABSENT_NEW}


def accepted_parent(engine):
    """The image R35's cut-over accepted, from its receipts on the server."""
    receipts = {}
    for stage in ('build', 'cutover'):
        path = engine.RELEASES / PARENT_FOLDER / ('%s.receipt.json' % stage)
        engine.require(path.is_file(), 'R36 found no R35 %s receipt on the server. Nothing was changed; return this line.' % stage)
        receipts[stage] = json.loads(path.read_text())
        engine.require((receipts[stage].get('release'), receipts[stage].get('stage')) == (PARENT_RELEASE, stage),
                       'The %s receipt is not R35\'s. Nothing was changed; return this line.' % stage)
    image = receipts['cutover'].get('image')
    engine.require(receipts['cutover'].get('results', {}).get('failures') == [],
                   'R35\'s cut-over receipt is not clean. Nothing was changed; return this line.')
    engine.require(isinstance(image, str) and image.startswith('sha256:') and image == receipts['build'].get('image'),
                   'R35\'s receipts name different images. Nothing was changed; return this line.')
    return image


def configure(parent_image=NO_PARENT):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261229-r36'
    engine.RELEASE_FOLDER = 'website-20261229-r36'
    engine.WEBSITE_TAG = 'jakh-website:20261229-r36'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r36'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    partner_manifest, partner_checks, partner_paths = engine.make_manifest, engine.site_checks, engine.checked_paths

    def make_manifest(checkout):
        result = partner_manifest(checkout)
        result['expect_text'] = {**kept(result['expect_text']), **EXPECT_TEXT}
        result['expect_absent'] = {**kept(result['expect_absent']), **EXPECT_ABSENT}
        return result

    def site_checks(get, manifest, assets):
        result = partner_checks(get, manifest, assets)
        for path in RETIRED_PAGES:
            if path in manifest['pages']:
                result['failures'].append('%s: the retired page is still in the release' % path)
            status, _ = get(path)
            if status != 308:
                result['failures'].append('%s answered %s instead of forwarding' % (path, status))
        return result

    def checked_paths(manifest, live_assets):
        return list(dict.fromkeys(partner_paths(manifest, live_assets) + list(RETIRED_PAGES)))

    engine.make_manifest, engine.site_checks, engine.checked_paths = make_manifest, site_checks, checked_paths
    if parent_image == NO_PARENT:
        # The ordinary parent gate then runs unchanged, against the image from the receipt.
        engine.VM_STAGES['facts'] = lambda args: configure(accepted_parent(engine)).VM_STAGES['facts'](args)
    return engine


if __name__ == '__main__':
    configure().main()
