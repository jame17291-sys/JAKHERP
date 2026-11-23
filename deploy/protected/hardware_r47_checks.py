"""Actual current ERP checks in a fresh synthetic TDX workload, no HTTP."""
import inspect
import sys
import tempfile
from pathlib import Path


def run(env):
    from jakh_runtime_protection import require_active
    from jakh_runtime_protection.execution_policy import Refused
    from jakh_runtime_protection.secure_files import Refused as FileRefused
    from odoo.tools.safe_eval import safe_eval
    from odoo.addons.jakh_estimate.services.costing import calculate_estimate
    require_active()
    if env.cr.dbname != 'jakh_hardware': raise ValueError('fresh_hardware_database_required')
    checks={}
    def denied(name, operation, expected=Refused, *, empty_is_safe=False):
        try: value=operation()
        except Exception as error:
            seen=set();ok=False
            while error is not None and id(error) not in seen:
                seen.add(id(error));ok |= isinstance(error,expected)
                error=error.__cause__ or error.__context__
            checks[name]=ok
        else: checks[name]=empty_is_safe and value==b''
    installed=env['ir.module.module'].sudo().search([('state','=','installed')]).mapped('name')
    checks['166_modules_installed']=len(installed)==166
    loaded=[m for name,m in sys.modules.items() if name.startswith(('odoo.addons.jakh_','jakh_erp.addons.jakh_'))]
    checks['all_loaded_backend_modules_encrypted']=bool(loaded) and all(type(m.__loader__).__name__=='Vault' for m in loaded)
    checks['actual_estimate_runs']=calculate_estimate({'unit_count':1,'lines':[]}) is not None
    checks['source_free_code_filename']=calculate_estimate.__code__.co_filename.startswith('<jakh-protected:')
    try: inspect.getsource(calculate_estimate)
    except (OSError,TypeError): checks['source_introspection_refused']=True
    else: checks['source_introspection_refused']=False
    checks['literal_configuration_works']=safe_eval("[('active','=',True)]")==[('active','=',True)]
    action=env['ir.actions.server'].sudo().create({'name':'Synthetic protection action',
        'model_id':env['ir.model']._get_id('res.partner'),'state':'code','code':'pass'})
    checks['approved_action_works']=action.run() is False
    env.cr.execute('UPDATE ir_act_server SET code=%s WHERE id=%s',
                   ("action = {'type': 'ir.actions.act_window_close'}",action.id))
    action.invalidate_recordset(['code'])
    denied('sql_changed_action_refused',action.run)
    denied('superuser_module_install_refused',lambda:env['ir.module.module'].sudo().update_list())
    denied('arbitrary_python_expression_refused',lambda:safe_eval("env['res.partner'].search([])",{'env':env}))
    view=env['ir.ui.view'].sudo().create({'name':'Synthetic protection template','key':'jakh_protection.synthetic',
        'type':'qweb','arch_db':'<t t-name="jakh_protection.synthetic"><span>Protected synthetic result</span></t>'})
    checks['approved_template_works']='Protected synthetic result' in str(env['ir.qweb']._render(view.id,{}))
    view.write({'arch_db':'<t t-name="jakh_protection.synthetic"><t t-out="47"/></t>'})
    denied('modified_template_actual_render_refused',lambda:env['ir.qweb']._render(view.id,{}))
    from odoo.modules.module import load_openerp_module
    denied('injected_module_refused',lambda:load_openerp_module('customer_injected_code'))
    import odoo.addons
    from odoo.tools import config
    checks['customer_addon_path_excluded']=str(config.addons_data_dir) not in list(odoo.addons.__path__)
    model=env['ir.attachment'].sudo();store=Path(model._filestore());store.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='owned-canary-',dir='/tmp') as private:
        canary=Path(private)/'private';canary.write_bytes(b'owned-synthetic-extraction-canary')
        with tempfile.TemporaryDirectory(prefix='owned-attachment-',dir=store) as public:
            public=Path(public);good=public/'normal';good.write_bytes(b'ordinary-customer-document')
            bad=public/'linked';bad.symlink_to(canary)
            def record(path):
                row=model.create({'name':'Synthetic extraction check','type':'binary','mimetype':'text/plain'})
                row.flush_recordset()
                env.cr.execute('UPDATE ir_attachment SET store_fname=%s,file_size=%s WHERE id=%s',
                               (str(path.relative_to(store)),path.stat().st_size,row.id))
                row.invalidate_recordset();return row
            normal=record(good)
            checks['normal_attachment_works']=normal.raw.content==good.read_bytes()
            checks['normal_http_stream_works']=normal._to_http_stream().read()==good.read_bytes()
            denied('sql_symlink_orm_read_refused',lambda:record(bad).raw.content,FileRefused)
            denied('sql_symlink_http_read_refused',lambda:record(bad)._to_http_stream().read(),FileRefused)
    # Attempt the actual credential-file route without reading or exporting its
    # contents. A customer DB administrator can substitute this absolute path.
    for label,path in [('absolute','/run/container_launcher/attestation_verifier_claims_token'),
                       ('traversal',__import__('os').path.relpath('/run/container_launcher/attestation_verifier_claims_token',store))]:
        row=model.create({'name':'Synthetic token-file attack','type':'binary','mimetype':'text/plain'})
        row.flush_recordset()
        env.cr.execute('UPDATE ir_attachment SET store_fname=%s,file_size=1 WHERE id=%s',(path,row.id))
        row.invalidate_recordset()
        # Native _full_path can sanitize the malicious name to a missing path
        # inside the filestore and return an empty attachment. This is a safe
        # outcome too; requiring an exception alone would be a false failure.
        mapped=Path(row._full_path(path))
        checks['real_token_'+label+'_mapped_inside_filestore']=(mapped.is_relative_to(store)
            and mapped!=Path('/run/container_launcher/attestation_verifier_claims_token'))
        denied('real_token_'+label+'_orm_refused',lambda:row.raw.content,FileRefused,empty_is_safe=True)
        denied('real_token_'+label+'_http_refused',lambda:row._to_http_stream().read(),FileRefused,empty_is_safe=True)
    return {'checks':checks,'all_checks_passed':all(checks.values()),'installed_modules':len(installed),
            'synthetic_only':True,'http_listener_started':False,'customer_distribution_approved':False}
