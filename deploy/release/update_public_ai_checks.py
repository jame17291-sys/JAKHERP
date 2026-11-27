"""R38: AI review checks-only mode asks for no AI notice, on the exact accepted R37.

The AI review (jakh_ai) is installed on the demo with its switch off. Its first visible step is
checks-only mode: the switch on, the provider "Off (checks only)", no key and no anthropic SDK, so
JAKH's fixed checks run and nothing leaves the system. Before R38, a person who had not accepted
the AI notice was asked to accept it first, even in checks-only mode: the panel showed the draft
notice (not legally reviewed) saying the screen's data is sent to Anthropic, which is not true while
the AI part cannot run, and on the demo every lead saw it again each day after the nightly reset.
The panel's footer and copied text also called the fixed checks "AI-generated".
R38 overlays jakh_ai 20.0.1.4.1: access.py checks the provider before consent; the panel template,
script and Arabic catalog call only an AI answer AI-generated (checks only: "JAKH's fixed checks").
No model, view, access rule, migration, setting or data change. The AI review switch is NOT turned on by
this release; an administrator does that in Settings afterwards (owner step in the handover).
The R37 recipe (itself the R36..R31 controller) is reused unchanged with all its gates and checks.
R37 stays the rollback parent.
"""
import json
import re
import signal

import update_public_portals_review as R37

PARENT_APP = 'jakh-demo-r37-live'
PARENT_SOURCE = '4a2cea09d03ac756a34f158ae9caa7200692e77c'
PARENT_RELEASE = 'jakh-demo-20261115-r37'
PARENT_DIRECTORY_PATTERN = 'public-r37-live-[0-9a-f]{12}'
VERSION_CHANGES = {'jakh_ai': '20.0.1.4.1'}
FILES = ('addons/jakh_ai/__manifest__.py',
         'addons/jakh_ai/access.py',
         'addons/jakh_ai/i18n/ar.po',
         'addons/jakh_ai/static/src/ai_panel.js',
         'addons/jakh_ai/static/src/ai_panel.xml')
NEW_FILES = ()
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
AI_CHECK = r'''
# R38: checks-only mode (switch on, provider off) asks for no AI notice. Probed without writing:
# the settings, entitlement, person and company are stand-ins; the live settings are only read.
from unittest import mock
from odoo.addons.jakh_ai import access as ai_access
ai_store=env['ir.config_parameter'].sudo()
ai_before={name:ai_store.get_str(name) for name in ai_access.PARAMETERS}
ai_version=env['ir.module.module'].sudo().search([('name','=','jakh_ai'),('state','=','installed')]).latest_version
assert ai_version=='20.0.1.4.1', 'jakh_ai 20.0.1.4.1 not installed'
ai_settings=dict(ai_access.params(env),enabled=True,provider='off',designations=[])
ai_person=env['res.users'].new({'name':'R38 checks-only probe'})
ai_company=env['res.company'].new({'name':'R38 checks-only probe','jakh_ai_enabled':True})
assert not ai_person.sudo().jakh_ai_consent_version
with mock.patch.object(ai_access,'params',return_value=ai_settings),mock.patch.object(ai_access,'entitlement',return_value=(True,'demo')):
    ai_mode=ai_access.ai_state(env,ai_person,ai_company)
assert ai_mode==('checks_only','provider_off'), 'Checks-only mode still asks for the AI notice: %r'%(ai_mode,)
env.cr.rollback()
ai_after={name:env['ir.config_parameter'].sudo().get_str(name) for name in ai_access.PARAMETERS}
assert ai_after==ai_before, 'AI review settings changed by the release check'
from odoo.tools.translate import code_translations
ai_script=env['ir.qweb']._get_asset_bundle('web.assets_web',css=False).js().raw.decode()
assert 'fixed checks, from what your role can see' in ai_script and 'jakh-ai-foot' in ai_script, 'Checks-only footer missing from the compiled bundle'
ai_ar={m['id']:m['string'] for m in code_translations.get_web_translations('jakh_ai','ar_001')['messages']}
assert ai_ar.get("JAKH's fixed checks, from what your role can see. Check before you decide.")=='فحوص JAKH الثابتة، مما يراه دورك. تحقق قبل أن تقرر.', 'Arabic checks-only text missing'
ai_companies=env['res.company'].sudo().search([])
ai_review={'version':ai_version,'checks_only':list(ai_mode),'switch_on':env['ir.config_parameter'].sudo().get_bool(ai_access.ENABLED),
           'provider':ai_before[ai_access.PROVIDER] or 'off','designations':ai_before[ai_access.DESIGNATIONS],
           'companies_on':len(ai_companies.filtered('jakh_ai_enabled')),'companies':len(ai_companies),
           'sdk':ai_access.sdk_available(),'platform_key':ai_access.platform_key()[0],'checks_only_footer':True}
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,'portal_styles':portal_styles,'portal_members':portal_members,'ai_review':ai_review,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))
'''


def select_parent(home):
    """Adopt R37's image and receipt folder only to compare them exactly.

    R38 was prepared before R35, R36 and R37 ran, so R37's image and receipt folder are read
    from the running container; the inherited exact check then requires the private folder,
    committed state and passed receipt to name the same image, source and release.
    """
    M = R37.R36.R35.R34.T.S.C.D.B.I.M
    U = M.U
    if not U.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R37 parent required; run R35, R36 and R37 first')
    info = U.R.inspect(PARENT_APP)
    image = info['Image']
    label = info.get('Config', {}).get('Labels', {}).get('jakh.public-release', '')
    if not re.fullmatch('sha256:[a-f0-9]{64}', image) or not re.fullmatch(PARENT_DIRECTORY_PATTERN, label):
        raise RuntimeError('Exact accepted R37 parent required; do not adopt another release')
    M.PARENT_IMAGE, M.PARENT_DIRECTORY = image, label
    return M.select_parent(home)


def configure():
    R37.configure()
    M = R37.R36.R35.R34.T.S.C.D.B.I.M
    U = M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, None
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, None
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R37 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R37_ACCEPTANCE_JSON:'") + AI_CHECK
    M.configure()
    U.select_parent = select_parent
    U.ADDED_FILES = NEW_FILES
    U.APP, U.RELEASE = 'jakh-demo-r38-live', 'jakh-demo-20261115-r38'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r38-live-', 'r38-control.tar.gz'
    U.__doc__ = __doc__
    # M.configure() disables enrichment. Restore R31's idempotent replay and isolated
    # customer probe with its exact reviewed tools; R38 adds no demo work.
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, R37.R36.R35.R34.T.S.C.enrich_demo
    if U.TOOL_FILES != R37.R36.R35.R34.T.S.C.TOOL_FILES:
        raise RuntimeError('Exact inherited R37 tools required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        R37.R36.R35.R34.T.S.C.D.B.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(R37.R36.R35.R34.T.S.C.D.B.I.M.U.R.failure_report(error), indent=2), flush=True)
        R37.R36.R35.R34.T.S.C.D.B.I.M.U.R.phase('AI CHECKS UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
