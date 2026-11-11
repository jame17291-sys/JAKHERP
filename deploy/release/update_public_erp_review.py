"""Owner-run R24 systemic navigation/report correction on the exact accepted R23.

Reuses the matched recovery, isolated rehearsal, access/Studio/data preservation,
PDF, response-time, backup and nightly-reset gates. No demo reseeding/enrichment.
"""
import ast
import json
from pathlib import Path
import signal

import update_public_form_navigation as U

PARENT_APP = 'jakh-demo-r23-live'
PARENT_IMAGE = 'sha256:7e30bbb9a47a537d83b628abb234951ca27d2d3b302c161b3c519d0e9d6c9907'
PARENT_SOURCE = '1d912265709ee59a0d929fc47908c7db32bf660e'
PARENT_DIRECTORY = 'public-r23-live-350f59b9a7f5'
PARENT_RELEASE = 'jakh-demo-20261110-r23'
VERSIONS = {'jakh_branding': '20.0.1.15.1', 'jakh_core': '20.0.2.27.1', 'jakh_estimate': '20.0.2.7.1', 'jakh_meeting': '20.0.1.0.1', 'jakh_migration': '20.0.1.1.1', 'jakh_operations': '20.0.6.22.1', 'jakh_portal': '20.0.2.0.1', 'jakh_resources': '20.0.1.19.1', 'jakh_workflow': '20.0.2.11.1'}
PARENT_VERSIONS = {'jakh_operations': '20.0.6.22.0', 'jakh_estimate': '20.0.2.7.0', 'jakh_workflow': '20.0.2.11.0', 'jakh_core': '20.0.2.27.0', 'jakh_resources': '20.0.1.19.0'}
FILES = ('addons/jakh_branding/__manifest__.py', 'addons/jakh_branding/static/src/readability.scss', 'addons/jakh_core/__manifest__.py', 'addons/jakh_core/i18n/ar.po', 'addons/jakh_core/models/access_setup.py', 'addons/jakh_core/models/approvals.py', 'addons/jakh_core/models/excel_transfer.py', 'addons/jakh_core/static/src/journey.js', 'addons/jakh_estimate/__manifest__.py', 'addons/jakh_estimate/models/crm_lead.py', 'addons/jakh_estimate/models/estimate.py', 'addons/jakh_estimate/models/tender.py', 'addons/jakh_estimate/views/tender_views.xml', 'addons/jakh_meeting/__manifest__.py', 'addons/jakh_meeting/models/call_history.py', 'addons/jakh_migration/__manifest__.py', 'addons/jakh_migration/migration.py', 'addons/jakh_operations/__manifest__.py', 'addons/jakh_operations/i18n/ar.po', 'addons/jakh_operations/models/boq_location_budget.py', 'addons/jakh_operations/models/change_control.py', 'addons/jakh_operations/models/closeout_workflow.py', 'addons/jakh_operations/models/construction_reporting.py', 'addons/jakh_operations/models/contract_revision.py', 'addons/jakh_operations/models/cost_control.py', 'addons/jakh_operations/models/cost_snapshot.py', 'addons/jakh_operations/models/material_workflow.py', 'addons/jakh_operations/models/process_navigation.py', 'addons/jakh_operations/models/project_control.py', 'addons/jakh_operations/models/report_distribution.py', 'addons/jakh_operations/models/schedule_import.py', 'addons/jakh_operations/models/stores.py', 'addons/jakh_operations/models/subcontract_cash_workflow.py', 'addons/jakh_operations/models/subcontract_workflow.py', 'addons/jakh_operations/static/src/project_workspace.scss', 'addons/jakh_operations/views/construction_reporting_views.xml', 'addons/jakh_operations/views/cost_snapshot_views.xml', 'addons/jakh_operations/views/project_control_views.xml', 'addons/jakh_operations/views/report_dataset_views.xml', 'addons/jakh_operations/wizard/financial_report.py', 'addons/jakh_portal/__manifest__.py', 'addons/jakh_portal/models/parties.py', 'addons/jakh_portal/models/portal.py', 'addons/jakh_portal/models/registers.py', 'addons/jakh_resources/__manifest__.py', 'addons/jakh_resources/models/assets.py', 'addons/jakh_resources/models/labour_costing.py', 'addons/jakh_resources/models/meters.py', 'addons/jakh_workflow/__manifest__.py', 'addons/jakh_workflow/journey.py', 'addons/jakh_workflow/onboarding.py')


def select_parent(home):
    if not U.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R23 parent required; do not adopt another release')
    info = U.R.inspect(PARENT_APP)
    folder = home / PARENT_DIRECTORY
    if folder.is_symlink() or folder.resolve() != folder or folder.stat().st_mode & 0o077:
        raise RuntimeError('Exact private R23 receipt directory required')
    state = json.loads((folder / 'state.private.json').read_text())
    receipt = json.loads((folder / 'public-result.private.json').read_text())
    if (info['Image'] != PARENT_IMAGE or not info['State']['Running']
            or info['Config']['Labels'].get('jakh.public-release') != PARENT_DIRECTORY
            or state.get('committed') is not True or state.get('image') != PARENT_IMAGE
            or state.get('source') != PARENT_SOURCE or receipt.get('passed') is not True
            or receipt.get('image') != PARENT_IMAGE or receipt.get('source') != PARENT_SOURCE
            or receipt.get('release') != PARENT_RELEASE):
        raise RuntimeError('R23 runtime and completed receipt differ; inspect before retrying')
    return PARENT_APP, PARENT_IMAGE, PARENT_RELEASE, {**U.P.guard.VERSIONS, **PARENT_VERSIONS}


def derive_guard(original, image, release, changes):
    """Change only named version values, including versions shared by two addons."""
    if original.count(U.BASE_R19) != 1 or original.count(U.P.guard.RELEASE) != 1:
        raise RuntimeError('Exact accepted foundation guard required')
    text = original.replace(U.BASE_R19, image).replace(U.P.guard.RELEASE, release)
    tree = ast.parse(text)
    versions = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == 'VERSIONS' for target in node.targets))
    mapping = {key.value: value for key, value in zip(versions.keys, versions.values)}
    lines = text.encode().splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    replacements = []
    for module, version in changes.items():
        node = mapping[module]
        if node.value != U.P.guard.VERSIONS[module]:
            raise RuntimeError('Foundation addon version differs')
        replacements.append((offsets[node.lineno - 1] + node.col_offset,
                             offsets[node.end_lineno - 1] + node.end_col_offset, repr(version).encode()))
    raw = text.encode()
    for start, end, value in sorted(replacements, reverse=True):
        raw = raw[:start] + value + raw[end:]
    result = raw.decode()
    ast.parse(result)
    return result


ACCEPTANCE = r'''
import json
from pathlib import Path
from jakh_erp import api
from jakh_erp.tools.translate import get_translation
from jakh_erp.addons.jakh_operations.models.cost_control import _cost_breakdown_row
owner=env.ref('base.user_admin')
user=api.Environment(env.cr,owner.id,{'allowed_company_ids':owner.company_ids.ids,'lang':'en_US','tracking_disable':True,'mail_create_nosubscribe':True})
checked=[]
for model in sorted(env.registry.models):
    if not model.startswith('jakh.') or not user[model].has_access('read') or user[model]._abstract:
        continue
    for lang in ('en_US','ar_001'):
        user[model].with_context(lang=lang).get_view(view_type='form')
    checked.append(model)
assert len(checked)>20, 'Broad native form coverage required'
projects=user['project.project'].search([('company_id','in',owner.company_ids.ids)],limit=20)
opened=0
for project in projects:
    for step in project.jakh_journey:
        action=project.action_jakh_journey(step['key'])
        if not action:continue
        if action.get('type')=='ir.actions.act_window':
            assert action.get('views'), 'Window action missing browser views'
            target=user[action['res_model']]
            target.check_access('read')
            if action.get('res_id'):target.browse(action['res_id']).check_access('read')
            for view_id,kind in action['views']:target.get_view(view_id=view_id or None,view_type=kind)
        opened+=1
for lang in ('en_US','ar_001'):
    scoped=user(context=dict(user.context,lang=lang))
    currency=scoped.company.currency_id
    # Real report renderer, intentionally independent of the retained demo amounts.
    rendered,negative=_cost_breakdown_row('Review fixture',[100,0,0,125],currency)
    assert negative and 'table-danger' in rendered and 'text-danger' in rendered
    # This script runs as __main__, so env._ would infer the base catalogue.
    # The renderer runs inside jakh_operations and must use that addon label.
    expected=get_translation('jakh_operations',lang,'Over budget',())
    assert lang=='en_US' or expected!='Over budget', 'Arabic overrun label must be translated'
    assert expected in rendered, 'Rendered overrun label differs from its addon catalogue'
    normal,negative=_cost_breakdown_row('Review fixture',[100,0,0,50],currency)
    assert not negative and 'table-danger' not in normal
source=Path('/opt/jakh-runtime/addons/jakh_core/static/src/journey.js').read_text()
assert 'doActionButton' in source and 'this.orm.call' not in source
# All transient report generation above is discarded; business facts are untouched.
env.cr.rollback()
print('ERP_REVIEW_JSON:'+json.dumps({'native_models_compiled_bilingually':len(checked),'project_workflow_actions_checked':opened,'window_views_valid':True,'budget_alerts_bilingual':True,'transient_changes_rolled_back':True,'browser_acceptance_completed':False}))
'''


def configure():
    U.APP = 'jakh-demo-r24-live'
    U.RELEASE = 'jakh-demo-20261111-r24'
    U.RELEASE_DIR_PREFIX = 'public-r24-live-'
    U.ROLLBACK_PARENTS = (PARENT_APP,)
    U.CONTROL_ARCHIVE = 'r24-control.tar.gz'
    U.ENRICH_DEMO = False
    U.AFTER_UPGRADE_CHECK = ACCEPTANCE
    U.FILES = FILES
    U.VERSIONS = VERSIONS
    U.select_parent = select_parent
    U.derive_guard = derive_guard


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        import cleanup_failed_r24_rehearsal
        cleanup_failed_r24_rehearsal.run()
        U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(U.R.failure_report(error), indent=2), flush=True)
        U.R.phase('ERP REVIEW UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
