#!/usr/bin/env python3
"""Publish the phone header that fits every screen over the accepted R40 site.

Owner, 30 December 2026: "Fix it" (Arabic pages were 12 px wider than a 375 px phone). Only the stylesheet changes; no page,
text, form, server file or price does. Like R40, this controller reads its parent image from the previous release's own
receipts on the server, stops before a change when they are missing, foreign, failed or disagree, and keeps the visitor steps
already counted before it replaces the website.
"""
import json

from website_release_r23 import configure as configure_partner_release
from website_release_r37 import VIDEO, VIDEO_HEADERS
from website_release_r38 import SUBTITLES, SUBTITLE_HEADERS
from website_release_r39 import RETIRED_PAGES, SOLUTIONS_MENU, keeping_steps, kept
from website_release_r40 import EXPECT_ABSENT, EXPECT_TEXT

RELEASE_NUMBER = 41
PARENT_RELEASE = 'jakh-website-20261230-r40'
PARENT_FOLDER = 'website-20261230-r40'
# Matches no image, so a controller that never read the receipt accepts no live website.
NO_PARENT = 'sha256:not-read-from-the-r40-receipt'


def accepted_parent(engine):
    """The image R40's cut-over accepted, from its receipts on the server."""
    receipts = {}
    for stage in ('build', 'cutover'):
        path = engine.RELEASES / PARENT_FOLDER / ('%s.receipt.json' % stage)
        engine.require(path.is_file(), 'R41 found no R40 %s receipt on the server: run R40 first. Nothing was changed; return this line.' % stage)
        receipts[stage] = json.loads(path.read_text())
        engine.require((receipts[stage].get('release'), receipts[stage].get('stage')) == (PARENT_RELEASE, stage),
                       'The %s receipt is not R40\'s. Nothing was changed; return this line.' % stage)
    image = receipts['cutover'].get('image')
    engine.require(receipts['cutover'].get('results', {}).get('failures') == [],
                   'R40\'s cut-over receipt is not clean. Nothing was changed; return this line.')
    engine.require(isinstance(image, str) and image.startswith('sha256:') and image == receipts['build'].get('image'),
                   'R40\'s receipts name different images. Nothing was changed; return this line.')
    return image


def configure(parent_image=NO_PARENT):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261230-r41'
    engine.RELEASE_FOLDER = 'website-20261230-r41'
    engine.WEBSITE_TAG = 'jakh-website:20261230-r41'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r41'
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
        # R22's menu check still asks every page for the Solutions menu; from R39 no page may have one.
        result['failures'] = [text for text in result['failures'] if not text.endswith(': missing collapsed solutions navigation')]
        result['failures'] += ['%s: still has the Solutions menu' % path for path in manifest['pages'] if SOLUTIONS_MENU in get(path)[1]]
        for path in RETIRED_PAGES:
            status, _ = get(path)
            if path in manifest['pages'] or status != 308:
                result['failures'].append('%s answered %s instead of forwarding' % (path, status))
        return result

    def checked_paths(manifest, live_assets):
        return list(dict.fromkeys(partner_paths(manifest, live_assets) + list(RETIRED_PAGES)))

    engine.make_manifest, engine.site_checks, engine.checked_paths = make_manifest, site_checks, checked_paths
    for stage in ('cutover', 'rollback'):
        engine.VM_STAGES[stage] = keeping_steps(engine.VM_STAGES[stage])
    if parent_image == NO_PARENT:
        # The ordinary parent gate then runs unchanged, against the image from the receipt.
        engine.VM_STAGES['facts'] = lambda args: configure(accepted_parent(engine)).VM_STAGES['facts'](args)
    return engine


if __name__ == '__main__':
    configure().main()
