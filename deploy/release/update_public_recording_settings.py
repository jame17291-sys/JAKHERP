"""R35: readable recording settings on the exact accepted R33, without enabling capture.

Only jakh_meeting presentation, Arabic strings and module version change. All
recording readiness, consent, demo and secret-storage gates remain unchanged.
Reuse the R33 isolated rehearsal/customer/data/PDF/timing/restore safeguards.
"""
import json
import re
import signal

import update_public_module_icons as R33

PARENT_APP='jakh-demo-r33-live'
PARENT_SOURCE='efc050280f445bc0a6cac204b7aba50c58413d7f'
PARENT_DIRECTORY='public-r33-live-5b913aafe806'
PARENT_RELEASE='jakh-demo-20261115-r33'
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


def select_parent(home):
    M=R33.S.C.D.B.I.M;U=M.U
    if not U.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R33 required; never downgrade a newer live release')
    image=U.R.inspect(PARENT_APP)['Image']
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',image):
        raise RuntimeError('Full R33 image identity required')
    # The inherited check matches the adopted full image to running container,
    # committed private state, exact source, exact release and passed receipt.
    M.PARENT_IMAGE=image
    return M.select_parent(home)


def configure():
    R33.configure()
    M=R33.S.C.D.B.I.M;U=M.U
    parent_versions=dict(U.VERSIONS)
    M.PARENT_APP,M.PARENT_IMAGE=PARENT_APP,None
    M.PARENT_SOURCE,M.PARENT_DIRECTORY=PARENT_SOURCE,PARENT_DIRECTORY
    M.PARENT_RELEASE,M.PARENT_VERSIONS=PARENT_RELEASE,parent_versions
    M.VERSIONS={**parent_versions,**VERSION_CHANGES};M.FILES=FILES
    marker="print('ERP_REVIEW_JSON:'"
    if M.ACCEPTANCE.count(marker)!=1:raise RuntimeError('Exact R33 acceptance required')
    M.ACCEPTANCE=M.ACCEPTANCE.replace(marker,"print('R33_ACCEPTANCE_JSON:'")+'\n'+CHECK
    M.configure()
    U.select_parent=select_parent;U.ADDED_FILES=NEW_FILES
    U.APP,U.RELEASE='jakh-demo-r35-live','jakh-demo-20261115-r35'
    U.RELEASE_DIR_PREFIX,U.CONTROL_ARCHIVE='public-r35-live-','r35-control.tar.gz'
    U.ENRICH_DEMO,U.ENRICHMENT_HOOK=True,R33.S.C.enrich_demo
    U.__doc__=__doc__


if __name__=='__main__':
    configure()
    signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:R33.S.C.D.B.I.M.U.main()
    except (Exception,KeyboardInterrupt) as error:
        U=R33.S.C.D.B.I.M.U
        print(json.dumps(U.R.failure_report(error),indent=2),flush=True)
        U.R.phase('RECORDING SETTINGS UPDATE STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
