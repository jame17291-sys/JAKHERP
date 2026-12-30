#!/usr/bin/env python3
"""Publish the merged Platform page, one Help page, plainer main pages and four counted steps over the accepted R38 site.

Owner, 29 December 2026, "Yes" to: "merge Solutions into Platform, move the help articles to one page and rewrite the main
pages in plainer words" and "count tours opened, videos played, forms started and forms sent, with no names or cookies". The footer links JAKH's YouTube and TikTok pages ("Prepare the links").
The Solutions overview forwards to the Platform page and the five workflow pages keep their addresses. Like R38, this
controller reads its parent image from the previous release's own receipts on the server and stops before a change when
they are missing, foreign, failed or disagree. Before it replaces the website it keeps the steps already counted, since
they live in the log of the container that goes away; a failure there is reported and never stops a release.
"""
import json

import website_steps
from website_release_r23 import configure as configure_partner_release
from website_release_r36 import RETIRED_PAGES as RETIRED_COUNTRY_PAGES
from website_release_r37 import VIDEO, VIDEO_HEADERS
from website_release_r38 import (EXPECT_ABSENT as PREVIOUS_ABSENT, EXPECT_TEXT as PREVIOUS_TEXT, SUBTITLES, SUBTITLE_HEADERS,
                                 kept as kept_after_r38)

RELEASE_NUMBER = 39
PARENT_RELEASE = 'jakh-website-20261229-r38'
PARENT_FOLDER = 'website-20261229-r38'
# Matches no image, so a controller that never read the receipt accepts no live website.
NO_PARENT = 'sha256:not-read-from-the-r38-receipt'
RETIRED_SOLUTIONS = ('/en/solutions/', '/ar/solutions/')
RETIRED_PAGES = RETIRED_COUNTRY_PAGES + RETIRED_SOLUTIONS
SOLUTIONS_MENU = 'id="nav-solutions"'
# Earlier checks that read the Solutions menu, which this release removes on purpose.
CHANGED = ('/en/?r16=solutions', '/ar/?r16=solutions')
EXPECT_TEXT_NEW = {
    '/en/?r39=hero': 'Catch unbilled variations and cost overruns',
    '/ar/?r39=hero': 'اكتشف أوامر التغيير غير المفوترة وتجاوزات التكلفة',
    '/en/?r39=menu': '<p class="nav-heading">Workflows</p>',
    '/ar/?r39=menu': '<p class="nav-heading">مسارات العمل</p>',
    '/en/?r39=channels': '<a href="https://www.youtube.com/@JAKHERP" target="_blank" rel="noopener noreferrer"',
    '/ar/?r39=channels': '<a href="https://www.tiktok.com/@erpjakh" target="_blank" rel="noopener noreferrer"',
    '/en/platform/?r39=title': 'One system from the first price to the last payment.',
    '/ar/platform/?r39=title': 'نظام واحد من أول سعر إلى آخر دفعة.',
    '/en/help/': 'id="guide-requisition"',
    '/ar/help/': 'id="guide-requisition"',
    '/en/solutions/commercial-certificates-variations/?r39=title': 'Bill everything you have done, including the variations.',
    '/ar/solutions/commercial-certificates-variations/?r39=title': 'أصدر فواتير كل ما نفّذته، بما فيها أوامر التغيير.',
    '/en/privacy/?r39=steps': 'We count four steps on this website',
    '/ar/privacy/?r39=steps': 'نحصي أربع خطوات على هذا الموقع',
    '/api/steps?r39=steps': '{"steps":["tour_opened","video_played","form_started","form_sent"]}',
}
EXPECT_ABSENT_NEW = {
    '/en/?r39=menu-gone': SOLUTIONS_MENU,
    '/en/platform/?r39=guides': 'class="workflow-guide"',
    '/en/people-payroll/?r39=second-banner': 'Your next step is a simple form.',
}


def kept(checks):
    return {path: text for path, text in kept_after_r38(checks).items()
            if path not in CHANGED and path.split('?')[0] not in RETIRED_SOLUTIONS}


EXPECT_TEXT = {**kept(PREVIOUS_TEXT), **EXPECT_TEXT_NEW}
EXPECT_ABSENT = {**kept(PREVIOUS_ABSENT), **EXPECT_ABSENT_NEW}


def accepted_parent(engine):
    """The image R38's cut-over accepted, from its receipts on the server."""
    receipts = {}
    for stage in ('build', 'cutover'):
        path = engine.RELEASES / PARENT_FOLDER / ('%s.receipt.json' % stage)
        engine.require(path.is_file(), 'R39 found no R38 %s receipt on the server: run R38 first. Nothing was changed; return this line.' % stage)
        receipts[stage] = json.loads(path.read_text())
        engine.require((receipts[stage].get('release'), receipts[stage].get('stage')) == (PARENT_RELEASE, stage),
                       'The %s receipt is not R38\'s. Nothing was changed; return this line.' % stage)
    image = receipts['cutover'].get('image')
    engine.require(receipts['cutover'].get('results', {}).get('failures') == [],
                   'R38\'s cut-over receipt is not clean. Nothing was changed; return this line.')
    engine.require(isinstance(image, str) and image.startswith('sha256:') and image == receipts['build'].get('image'),
                   'R38\'s receipts name different images. Nothing was changed; return this line.')
    return image


def keeping_steps(stage, save=None):
    """The same stage, after the running container's counted steps are saved."""
    def run(args):
        try:
            (save or website_steps.save)()
        except Exception as error:   # counting never stops a release or a rollback
            print('Note: the visitor steps counted so far were not saved (%s). The release goes on.' % type(error).__name__, flush=True)
        return stage(args)
    return run


def configure(parent_image=NO_PARENT):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261230-r39'
    engine.RELEASE_FOLDER = 'website-20261230-r39'
    engine.WEBSITE_TAG = 'jakh-website:20261230-r39'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r39'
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
