#!/usr/bin/env python3
"""Publish the walkthrough videos, the easier demo form and the small fault fixes over the accepted R36 site.

Owner, 29 December 2026, choosing from the website review: "Videos, demo form, small faults". No page is added or
removed. The videos, their covers and their subtitles are ordinary files of this website, so the page policy is
unchanged and the website server now answers byte ranges for them. Like R36, this controller reads its parent image
from the previous release's own receipts on the server and stops before a change when they are missing, foreign,
failed or disagree.
"""
import json

from website_release_r23 import configure as configure_partner_release
from website_release_r36 import EXPECT_ABSENT as PREVIOUS_ABSENT, EXPECT_TEXT as PREVIOUS_TEXT, RETIRED_PAGES, kept as kept_after_r36

RELEASE_NUMBER = 37
PARENT_RELEASE = 'jakh-website-20261229-r36'
PARENT_FOLDER = 'website-20261229-r36'
# Matches no image, so a controller that never read the receipt accepts no live website.
NO_PARENT = 'sha256:not-read-from-the-r36-receipt'
VIDEO = '/assets/video-meet-jakh-20261229.mp4'
# Earlier releases' checks that read wording this release changes on purpose: the header buttons and "your server" in Arabic.
CHANGED = ('/en/?r23=header', '/ar/?r23=header', '/en/?r31=header-kept', '/en/?r32=header-kept', '/ar/pricing/?r32=heading')
EXPECT_TEXT_NEW = {
    '/en/?r37=header': '>Request a demo</a><a class="button header-contact" href="/en/contact/"',
    '/ar/?r37=header': '>طلب عرض توضيحي</a><a class="button header-contact" href="/ar/contact/"',
    '/en/?r37=video': 'src="%s"' % VIDEO,
    '/ar/?r37=subtitles': 'src="/assets/video-meet-jakh-ar-20261229.vtt"',
    '/en/people-payroll/?r37=video': 'src="/assets/video-payroll-wps-20261229.mp4"',
    '/ar/demo/?r37=form': 'id="enquiry-phone"',
    '/en/demo/?r37=form': 'id="enquiry-day"',
    '/en/pricing/?r37=trail': '<span aria-current="page">Pricing</span>',
    '/ar/pricing/?r37=server': 'وتشغّل JAKH خادم شركتك.',
    '/en/?r37=title': '<title>Construction ERP for UAE &amp; Saudi Arabia | JAKH ERP</title>',
}
EXPECT_ABSENT_NEW = {
    '/en/?r37=old-header': 'header-partner',
    '/ar/?r37=old-title': 'والسعودية ومصر',
    '/en/demo/?r37=old-wording': 'DEMO request',
}
VIDEO_HEADERS = {'content-type': 'video/mp4', 'accept-ranges': 'bytes', 'cache-control': 'public, max-age=31536000, immutable'}


def kept(checks):
    return {path: text for path, text in kept_after_r36(checks).items() if path not in CHANGED}


EXPECT_TEXT = {**kept(PREVIOUS_TEXT), **EXPECT_TEXT_NEW}
EXPECT_ABSENT = {**kept(PREVIOUS_ABSENT), **EXPECT_ABSENT_NEW}


def accepted_parent(engine):
    """The image R36's cut-over accepted, from its receipts on the server."""
    receipts = {}
    for stage in ('build', 'cutover'):
        path = engine.RELEASES / PARENT_FOLDER / ('%s.receipt.json' % stage)
        engine.require(path.is_file(), 'R37 found no R36 %s receipt on the server: run R36 first. Nothing was changed; return this line.' % stage)
        receipts[stage] = json.loads(path.read_text())
        engine.require((receipts[stage].get('release'), receipts[stage].get('stage')) == (PARENT_RELEASE, stage),
                       'The %s receipt is not R36\'s. Nothing was changed; return this line.' % stage)
    image = receipts['cutover'].get('image')
    engine.require(receipts['cutover'].get('results', {}).get('failures') == [],
                   'R36\'s cut-over receipt is not clean. Nothing was changed; return this line.')
    engine.require(isinstance(image, str) and image.startswith('sha256:') and image == receipts['build'].get('image'),
                   'R36\'s receipts name different images. Nothing was changed; return this line.')
    return image


def configure(parent_image=NO_PARENT):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261229-r37'
    engine.RELEASE_FOLDER = 'website-20261229-r37'
    engine.WEBSITE_TAG = 'jakh-website:20261229-r37'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r37'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    partner_manifest, partner_checks, partner_paths = engine.make_manifest, engine.site_checks, engine.checked_paths

    def make_manifest(checkout):
        result = partner_manifest(checkout)
        result['expect_text'] = {**kept(result['expect_text']), **EXPECT_TEXT}
        result['expect_absent'] = {**kept(result['expect_absent']), **EXPECT_ABSENT}
        result['expect_headers'] = {**result['expect_headers'], VIDEO: VIDEO_HEADERS}
        return result

    def site_checks(get, manifest, assets):
        result = partner_checks(get, manifest, assets)
        for path in RETIRED_PAGES:
            status, _ = get(path)
            if path in manifest['pages'] or status != 308:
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
