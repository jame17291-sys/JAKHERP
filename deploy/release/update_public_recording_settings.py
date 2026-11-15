"""R35: readable recording settings on the exact accepted R34, without enabling capture.

Only jakh_meeting presentation, Arabic strings and module version change. All
recording readiness, consent, demo and secret-storage gates remain unchanged.
Reuse the deployed R34 recipe (R31 controller) and its isolated rehearsal, customer,
data, PDF, timing, restore and R32-R34 icon/top-bar checks. Prepared on R33 and
re-targeted to R34 after the owner ran R34 first (15 November 2026).

The first R35 run stopped while building its image (nothing live changed): R34 has
453 image layers and the per-file build went past the kernel mount limit. R35 now
builds through compact_overlay, adding two layers instead of thirty-five.
"""
import json
import signal

import compact_overlay
import update_public_app_icons as R34

PARENT_APP='jakh-demo-r34-live'
# Owner-confirmed R34 receipt (handover/app-icons-r34-2026-11-15/live-result-summary.json).
PARENT_IMAGE='sha256:fe01e989a59ce0e047201a9e8f9188a42440c9b2ca9b85a650acfa1dd384579c'
PARENT_SOURCE='1f44955818ba21a70afeee5123b52171a2691c46'
PARENT_DIRECTORY='public-r34-live-b2878fd6fc45'
PARENT_RELEASE='jakh-demo-20261115-r34'
VERSION_CHANGES={'jakh_meeting':'20.0.1.0.2'}
FILES=('addons/jakh_meeting/__manifest__.py','addons/jakh_meeting/models/res_config_settings.py',
       'addons/jakh_meeting/views/settings_views.xml','addons/jakh_meeting/i18n/ar.po',
       'addons/jakh_meeting/static/src/settings.scss')
NEW_FILES=('addons/jakh_meeting/static/src/settings.scss',)
CHECK=r'''
from lxml import etree
from jakh_erp.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER
from jakh_erp.addons.jakh_meeting.models import policy as recording_policy
assert env['ir.config_parameter'].sudo().get_bool(DEMONSTRATION_PARAMETER), 'Expected existing public demo'
assert not recording_policy.recording_ready(env), 'Public demo must still refuse live recording'
recording_settings={}
for lang in ('en_US','ar_001'):
    translated=env['res.config.settings'].with_context(lang=lang)
    form=etree.fromstring(translated.get_view(view_type='form')['arch'])
    assert form.xpath('//setting[@id="jakh_meeting_recording"]//details//field[@name="jakh_meeting_upload_base_url"]')
    settings=translated.create({})
    html=str(settings.jakh_meeting_readiness)
    assert len(etree.HTML(html).xpath('//dl/div'))==6
    assert 'Missing' not in html and 'This is not a demonstration database.' not in html
    expected='Live recording is disabled in this demo' if lang=='en_US' else 'التسجيل الفعلي معطّل في هذا العرض التجريبي'
    assert expected in html, 'Recording demo explanation missing or untranslated'
    recording_settings[lang]=True
for rtl in (False,True):
    css=''.join(a.raw.decode() for a in env['ir.qweb']._get_asset_bundle('web.assets_web',js=False,rtl=rtl).css())
    assert '.jakh-recording-check' in css and '#jakh_meeting_recording' in css, 'Recording settings layout absent'
env.cr.rollback()
print('ERP_REVIEW_JSON:'+json.dumps({'interior':result,'browser_bindings':browser_binding_result,'search_icons':search_icons,'module_icons':len(module_icons),'top_bar_fit':True,'recording_settings':recording_settings,'capture_enabled':False,'rtl_ltr_styles':True,'browser_acceptance_completed':False},sort_keys=True))
'''


def configure():
    R34.configure()
    M=R34.T.S.C.D.B.I.M;U=M.U
    parent_versions=dict(U.VERSIONS)
    # The full R34 image is recorded: the inherited exact check compares it with the
    # running container, committed state and passed receipt.
    M.PARENT_APP,M.PARENT_IMAGE=PARENT_APP,PARENT_IMAGE
    M.PARENT_SOURCE,M.PARENT_DIRECTORY=PARENT_SOURCE,PARENT_DIRECTORY
    M.PARENT_RELEASE,M.PARENT_VERSIONS=PARENT_RELEASE,parent_versions
    M.VERSIONS={**parent_versions,**VERSION_CHANGES};M.FILES=FILES
    marker="print('ERP_REVIEW_JSON:'"
    if M.ACCEPTANCE.count(marker)!=1:raise RuntimeError('Exact R34 acceptance required')
    M.ACCEPTANCE=M.ACCEPTANCE.replace(marker,"print('R34_ACCEPTANCE_JSON:'")+'\n'+CHECK
    M.configure()
    U.ADDED_FILES=NEW_FILES
    U.APP,U.RELEASE='jakh-demo-r35-live','jakh-demo-20261115-r35'
    U.RELEASE_DIR_PREFIX,U.CONTROL_ARCHIVE='public-r35-live-','r35-control.tar.gz'
    U.ENRICH_DEMO,U.ENRICHMENT_HOOK=True,R34.T.S.C.enrich_demo
    if U.select_parent is not M.select_parent or U.TOOL_FILES!=R34.T.S.C.TOOL_FILES:
        raise RuntimeError('Exact inherited R34 parent check and tools required')
    compact_overlay.install(U)
    U.__doc__=__doc__


if __name__=='__main__':
    configure()
    signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:R34.T.S.C.D.B.I.M.U.main()
    except (Exception,KeyboardInterrupt) as error:
        U=R34.T.S.C.D.B.I.M.U
        print(json.dumps(U.R.failure_report(error),indent=2),flush=True)
        U.R.phase('RECORDING SETTINGS UPDATE STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
