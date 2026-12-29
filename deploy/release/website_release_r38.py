#!/usr/bin/env python3
"""Publish clearer subtitles and a large play button for the walkthrough videos over the accepted R37 site.

Owner, 29 December 2026, after the live check of R37: "Fix both". The subtitles move to the empty strip at the top of
each video, clear of its spoken words near the bottom, and a large button starts the video. No page, video or form
changes. Like R37, this controller reads its parent image from the previous release's own receipts on the server and
stops before a change when they are missing, foreign, failed or disagree.
"""
import json

from website_release_r23 import configure as configure_partner_release
from website_release_r37 import (EXPECT_ABSENT as PREVIOUS_ABSENT, EXPECT_TEXT as PREVIOUS_TEXT, RETIRED_PAGES, VIDEO,
                                 VIDEO_HEADERS, kept as kept_after_r37)

RELEASE_NUMBER = 38
PARENT_RELEASE = 'jakh-website-20261229-r37'
PARENT_FOLDER = 'website-20261229-r37'
# Matches no image, so a controller that never read the receipt accepts no live website.
NO_PARENT = 'sha256:not-read-from-the-r37-receipt'
SUBTITLES = '/assets/video-meet-jakh-ar-20261229-2.vtt'
# R37's check that read the first cut of the subtitles, which this release replaces on purpose.
CHANGED = ('/ar/?r37=subtitles',)
EXPECT_TEXT_NEW = {
    '/ar/?r38=subtitles': 'src="%s"' % SUBTITLES,
    '/en/?r38=subtitles': 'src="/assets/video-meet-jakh-en-20261229-2.vtt"',
    '/en/?r38=play': 'aria-label="Play video: Meet JAKH ERP"',
    '/ar/people-payroll/?r38=play': '<button type="button" class="video-play"',
}
EXPECT_ABSENT_NEW = {'/ar/?r38=old-subtitles': 'video-meet-jakh-ar-20261229.vtt'}
SUBTITLE_HEADERS = {'content-type': 'text/vtt; charset=utf-8', 'cache-control': 'public, max-age=31536000, immutable'}


def kept(checks):
    return {path: text for path, text in kept_after_r37(checks).items() if path not in CHANGED}


EXPECT_TEXT = {**kept(PREVIOUS_TEXT), **EXPECT_TEXT_NEW}
EXPECT_ABSENT = {**kept(PREVIOUS_ABSENT), **EXPECT_ABSENT_NEW}


def accepted_parent(engine):
    """The image R37's cut-over accepted, from its receipts on the server."""
    receipts = {}
    for stage in ('build', 'cutover'):
        path = engine.RELEASES / PARENT_FOLDER / ('%s.receipt.json' % stage)
        engine.require(path.is_file(), 'R38 found no R37 %s receipt on the server: run R37 first. Nothing was changed; return this line.' % stage)
        receipts[stage] = json.loads(path.read_text())
        engine.require((receipts[stage].get('release'), receipts[stage].get('stage')) == (PARENT_RELEASE, stage),
                       'The %s receipt is not R37\'s. Nothing was changed; return this line.' % stage)
    image = receipts['cutover'].get('image')
    engine.require(receipts['cutover'].get('results', {}).get('failures') == [],
                   'R37\'s cut-over receipt is not clean. Nothing was changed; return this line.')
    engine.require(isinstance(image, str) and image.startswith('sha256:') and image == receipts['build'].get('image'),
                   'R37\'s receipts name different images. Nothing was changed; return this line.')
    return image


def configure(parent_image=NO_PARENT):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261229-r38'
    engine.RELEASE_FOLDER = 'website-20261229-r38'
    engine.WEBSITE_TAG = 'jakh-website:20261229-r38'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r38'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    partner_manifest, partner_checks, partner_paths = engine.make_manifest, engine.site_checks, engine.checked_paths

    def make_manifest(checkout):
        result = partner_manifest(checkout)
        result['expect_text'] = {**kept(result['expect_text']), **EXPECT_TEXT}
        result['expect_absent'] = {**kept(result['expect_absent']), **EXPECT_ABSENT}
        result['expect_headers'] = {**result['expect_headers'], VIDEO: VIDEO_HEADERS, SUBTITLES: SUBTITLE_HEADERS}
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
