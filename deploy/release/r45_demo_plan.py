"""R45 demo data rehearsal on a disposable, isolated R44 database copy.

The caller supplies an offline ERP shell that opens a fresh process and database
connection for every call. Take and verify the matched database and filestore
backup before starting. A phase commits independently; discard a failed copy.
"""
R45_PHASES = (
    'demo_r45_partners',
    'demo_r45_screens',
    'demo_r45_people',
    'demo_r45_employee',
    'demo_r45_pictures',
    'demo_r45_walkthrough',
)
INHERITED_PHASES = ('demo_walkthrough_fixes', 'demo_view_as_dashboards') + tuple(
    'demo_r44_' + name for name in (
        'approvers', 'team', 'leave', 'delegation', 'setup', 'studio', 'automation', 'clock',
        'history', 'budgets', 'settings', 'expenses',
    )
)
RESULT_MARKER = 'R45_DEMO_PHASE_JSON:'
SETUP = '''
import importlib, json, sys
from odoo import api
sys.path.insert(0, SCRIPTS)
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
owner = env.ref('base.user_admin')
manifest = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
if type(manifest.get('company_id')) is not int:
    raise RuntimeError('The source database has no demo company')
normal = api.Environment(env.cr, owner.id, {'allowed_company_ids': [manifest['company_id']], 'lang': 'en_US', 'tz': 'Asia/Dubai'})
store, _ = require_demo(normal)
'''


def phase_code(scripts, name, *, apply, expected_versions):
    if name not in R45_PHASES + INHERITED_PHASES or (apply and name not in R45_PHASES):
        raise ValueError('Unknown R45 rehearsal phase')
    code = SETUP.replace('SCRIPTS', repr(str(scripts)))
    code += f'''
with offline_only():
    versions = {expected_versions!r}
    installed = normal['ir.module.module'].sudo().search([('name', 'in', list(versions)), ('state', '=', 'installed')])
    if {{module.name: module.latest_version for module in installed}} != versions:
        raise RuntimeError('The rehearsal copy has a different JAKH addon inventory or version')
    inherited = {INHERITED_PHASES!r}
    if not all(store.get_str(importlib.import_module(module).KEY) for module in inherited):
        raise RuntimeError('The copy is missing an inherited R43 or R44 demo phase')
    module = importlib.import_module({name!r})
    evidence = {('module.run(normal, commit=True)' if apply else 'module.verify(normal)')}
    env.cr.rollback()
print({RESULT_MARKER!r} + json.dumps(evidence, sort_keys=True, default=str))
'''
    return code


def require_applied(name, result):
    if (not isinstance(result, dict) or result.get('mail_queued') is not False
            or result.get('accounting_and_project_facts_unchanged') is not True
            or (name != 'demo_r45_walkthrough' and result.get('invitations_sent') is not False)):
        raise RuntimeError(f'{name} did not report the required application checks')


def require_verified(name, result):
    if (not isinstance(result, dict) or result.get('read_only_transaction') is not True
            or result.get('new_rows_created') != 0
            or (name == 'demo_view_as_dashboards' and result.get('dashboards_without_figures') != 0)):
        raise RuntimeError(f'{name} did not pass read-only verification')


def rehearsal(shell, scripts, expected_versions):
    """Run the combined data recipe and return evidence counts for the release."""
    if not expected_versions:
        raise ValueError('Expected release addon versions are required')

    def run(name, *, apply=False):
        return shell(phase_code(scripts, name, apply=apply, expected_versions=expected_versions), RESULT_MARKER)

    done = {}
    for name in R45_PHASES:
        applied = run(name, apply=True)
        require_applied(name, applied)
        require_verified(name, run(name))
        done[name] = {'already_present': applied.get('already_present') is True, 'verified': True}
    for name in INHERITED_PHASES + R45_PHASES:
        require_verified(name, run(name))
    return {'r45_phases': done, 'inherited_and_r45_phases_reverified': list(INHERITED_PHASES + R45_PHASES)}
