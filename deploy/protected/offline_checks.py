"""Actual ORM checks on the new synthetic rehearsal database only.

No external integration is contacted. All changes roll back with the shell.
This is neither a browser sweep nor a hostile-host/hardware acceptance test.
"""
import base64
import json
from pathlib import Path
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .execution_policy import canonical
from .policy_snapshot import collect


def run(env, build):
    import jakh_runtime_protection as guard
    from jakh_runtime_protection.execution_policy import Refused
    from odoo.tools.safe_eval import safe_eval
    build=Path(build)
    expected=json.loads((build/'distribution.json').read_text())
    release=expected['source_commit']
    installed=env['ir.module.module'].sudo().search([('state','=','installed')]).mapped('name')
    if not set(expected['modules']).issubset(installed):
        raise ValueError('all_jakh_modules_must_be_installed')
    action=env['ir.actions.server'].sudo().create({'name':'Synthetic protection action',
        'model_id':env['ir.model']._get_id('res.partner'),'state':'code','code':'pass'})
    view=env['ir.ui.view'].sudo().create({'name':'Synthetic protection template',
        'key':'jakh_protection.synthetic','type':'qweb',
        'arch_db':'<t t-name="jakh_protection.synthetic"><span>Protected synthetic result</span></t>'})
    spec=collect(env,release)
    signer=Ed25519PrivateKey.from_private_bytes((build/'private/release-signer.bin').read_bytes())
    envelope={'policy':spec,'signature':base64.b64encode(signer.sign(canonical(spec))).decode()}
    policy=build/'authority/runtime-policy.json'
    with policy.open('x') as stream:
        stream.write(json.dumps(envelope,indent=2)+'\n')
    guard.configure(envelope,signer.public_key(),release,guard._vault)
    checks={}
    def denied(label, operation):
        try:
            operation()
        except Refused:
            checks[label]=True
        else:
            checks[label]=False
    checks['all_13_jakh_modules_installed']=True
    checks['jakh_packages_use_encrypted_importer']=all(
        type(sys.modules['odoo.addons.'+name].__loader__).__name__=='Vault'
        for name in expected['modules'])
    from odoo.addons.jakh_estimate.services.costing import calculate_estimate
    checks['real_estimate_runs_from_source_free_filename']=(
        calculate_estimate({'unit_count':1,'lines':[]}) is not None and
        calculate_estimate.__code__.co_filename.startswith('<jakh-protected:'))
    checks['approved_action_still_runs']=action.run() is False
    checks['literal_configuration_still_works']=safe_eval("[('active','=',True)]")==[('active','=',True)]
    checks['approved_template_still_renders']='Protected synthetic result' in str(
        env['ir.qweb']._render(view.id,{}))
    # SQL writes deliberately bypass the ERP's normal administrator forms.
    env.cr.execute('UPDATE ir_act_server SET code=%s WHERE id=%s',
                   ("action = {'type': 'ir.actions.act_window_close'}",action.id))
    action.invalidate_recordset(['code'])
    denied('unapproved_action_changed_via_sql_refused',action.run)
    denied('module_install_even_for_superuser_refused',
           lambda: env['ir.module.module'].sudo().update_list())
    denied('arbitrary_expression_refused',lambda:safe_eval("env['res.partner'].search([])",{'env':env}))
    view.write({'arch_db':'<t t-name="jakh_protection.synthetic"><t t-out="47"/></t>'})
    denied('modified_database_template_refused',lambda:guard.require_template(env['ir.qweb'],view.id))
    return {'schema':1,'synthetic_only':True,'checks':checks,'all_checks_passed':all(checks.values()),
        'installed_native_and_jakh_modules':len(installed),'approved_expression_hashes':len(spec['expressions']),
        'approved_template_hashes':len(spec['templates']),'hardware_extraction_tested':False,
        'full_browser_workflows_tested':False,'customer_distribution_approved':False}


def run_startup(env):
    """Called after internal_entry activated the signed policy before import."""
    import odoo.addons
    from odoo.modules.module import load_openerp_module
    from odoo.tools import config
    from jakh_runtime_protection import require_active
    from jakh_runtime_protection.execution_policy import Refused
    from odoo.addons.jakh_estimate.services.costing import calculate_estimate
    require_active()
    checks={'signed_policy_loaded_before_registry':True,
        'native_registry_read_works':bool(env['res.company'].search([])),
        'customer_addon_directory_excluded':str(config.addons_data_dir) not in list(odoo.addons.__path__),
        'estimate_works_after_signed_restart':calculate_estimate({'unit_count':1,'lines':[]}) is not None}
    try:
        load_openerp_module('customer_injected_code')
    except Refused:
        checks['actual_startup_loader_refuses_unapproved_module']=True
    else:
        checks['actual_startup_loader_refuses_unapproved_module']=False
    return {'checks':checks,'all_checks_passed':all(checks.values()),'hardware_extraction_tested':False}
