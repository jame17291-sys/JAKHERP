"""Collect policy inputs ONLY from an author-controlled synthetic baseline.

This function grants no trust to customer SQL: signing happens separately in the
private offline build after baseline creation, before any adversarial edits.
Never snapshot a customer-controlled database into a release signing authority.
"""
from .execution_policy import digest


def collect(env, release):
    expressions=set()
    templates=set()

    def add(value,purpose='data',target='',mode='eval'):
        if value and isinstance(value,str):
            expressions.add((purpose,target,mode,digest(value)))

    for row in env['ir.actions.server'].sudo().search([('state','=','code')]):
        add((row.code or '').strip(),'server_action',row.model_id.model,'exec')
    for row in env['ir.model.fields'].sudo().search([('state','=','manual'),('compute','!=',False)]):
        add(row.compute,'computed',row.model,'exec')
    # Odoo 20 stores access domains in ir.access. The native permission check
    # strips whitespace while the form validator receives the original value.
    for row in env['ir.access'].sudo().search([('active','=',True),('domain','!=',False)]):
        add(row.domain,'access_domain',row.model_id.model)
        add(row.domain.strip(),'access_domain',row.model_id.model)
    for model,fields in {
        'ir.actions.act_window':['domain','context'],
        'ir.filters':['domain','context'],
        'ir.actions.report':['print_report_name','attachment'],
    }.items():
        for row in env[model].sudo().search([]):
            for field in fields:
                if field in row._fields:
                    add(row[field])
    from jakh_runtime_protection import template_identity
    views=env['ir.ui.view'].sudo().search([('type','=','qweb'),('mode','=','primary'),('active','=',True)])
    # The baseline must have the requested languages installed first. Snapshot
    # only installed languages; acceptance reports account for any missing one.
    languages=env['res.lang'].sudo().search([('active','=',True)]).mapped('code')
    for language in languages:
        qweb=env['ir.qweb'].sudo().with_context(lang=language)
        for view in views:
            name,xml=template_identity(qweb,view.id)
            templates.add((name,digest(xml)))
    return {'schema':1,'release':release,
            'modules':sorted(env['ir.module.module'].sudo().search([('state','=','installed')]).mapped('name')),
            'expressions':[dict(zip(('purpose','target','mode','sha256'),row)) for row in sorted(expressions)],
            'templates':[dict(zip(('template','sha256'),row)) for row in sorted(templates)]}
