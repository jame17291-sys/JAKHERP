"""Rehearse only on a network-isolated restored December demo, always roll back.

Run with the ERP shell. The backup, original attachments and posted accounts
are inputs, never destinations. No customer migration or reset hook.
"""
import io
import json
from decimal import Decimal


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rehearse(env):
    from odoo import Command
    from odoo.tools.safe_eval import safe_eval
    from odoo.tools.pdf import PdfReader
    require(env.cr.dbname == 'jakh_staging_a' and env.su, 'Disposable staging shell only')
    env.cr.execute("SELECT inet_server_addr()::text, inet_server_port()")
    require(env.cr.fetchone() == ('127.0.0.1/32', 17929), 'Wrong staging cluster')
    params = env['ir.config_parameter']
    manifest = json.loads(params.get_str('jakh.sales_demo.manifest') or '{}')
    require(params.get_bool('jakh_branding.demonstration_database')
            and manifest.get('scenario') == 'jakh-sales-demo-v3', 'Demo identity mismatch')
    company = env['res.company'].browse(manifest['company_id'])
    require(company.name == 'Sandstone Contracting LLC' and company.currency_id.name == 'AED', 'Issuer mismatch')
    companies = env['res.company'].search([])
    require(len(companies) == 2, 'Expected two demo companies')
    for model in ('hr.employee', 'hr.employee.public'):
        person = env[model].search([('name', '=', 'Fictional demonstration presenter')])
        require(len(person) == 1 and not person.work_email, 'Presenter privacy')
    receipt = env['jakh.site.receipt'].search([('name', '=', 'SR/2026/0001')])
    po = receipt.request_id.purchase_order_id
    require(len(receipt) == 1 and po.name == 'P00019' and po.company_id == company
            and receipt.picking_id.name == 'JSD/IN/00010' and receipt.picking_id.partner_id == po.partner_id
            and receipt.current_supplier == po.partner_id.name, 'Receipt chain mismatch')
    for key in ('jakh_estimate.action_estimate', 'jakh_operations.action_payment_certificates',
                'jakh_operations.action_subcontract_agreements', 'jakh_operations.action_vat_summary',
                'account.open_account_journal_dashboard_kanban'):
        action = env.ref(key)
        for current in companies:
            ids = [current.id] + (companies - current).ids
            model = env[action.res_model].with_context(allowed_company_ids=ids)
            rows = model.search(safe_eval(action.domain, {'allowed_company_ids': ids}))
            require(all(row.company_id == current for row in rows), key)
            if key.endswith('agreements'):
                totals = {}
                for row in rows:
                    code = row.currency_id.name
                    totals[code] = totals.get(code, Decimal(0)) + Decimal(str(row.amount_total))
                print('CHECK separate currencies', current.id, {k: str(v) for k,v in totals.items()})
    vat = env['jakh.vat.return.summary'].search([('company_id', '=', company.id)])
    def amount(rows, field):
        return sum(Decimal(str(x)) for x in rows.mapped(field)).quantize(Decimal('.01'))
    require(amount(vat.filtered(lambda r:r.box == 'uae_1b'), 'tax_amount') == Decimal('3212745.43')
            and amount(vat.filtered(lambda r:r.box == 'uae_9'), 'tax_amount') == Decimal('3081.54')
            and amount(vat, 'net_tax_amount') == Decimal('3209663.89'), 'Snapshot VAT differs')

    for box in ('uae_1b', 'uae_9'):
        rows = vat.filtered(lambda r: r.box == box)
        for label in ('base', 'tax'):
            expression = rows.report_line_id.expression_ids.filtered(
                lambda x: x.label == label and x.engine == 'tax_tags')
            require(len(expression) == 1, 'Ambiguous VAT expression')
            items = env['account.move.line'].search([
                ('company_id', '=', company.id), ('parent_state', '=', 'posted'),
                ('tax_tag_ids', 'in', expression._get_matching_tags().ids)])
            sign = -1 if expression.formula.startswith('-') else 1
            require(sign * amount(items, 'balance') == amount(rows, label + '_amount'), 'Journal mismatch')
    order = env['sale.order'].search([('company_id', '=', company.id), ('name', '=', 'S00010')])
    require(len(order) == 1, 'Quotation identity')
    for current in companies:
        ids = [current.id] + (companies - current).ids
        printer = env['ir.actions.report'].with_context(allowed_company_ids=ids, force_report_rendering=True)
        doc, fmt = printer._render_qweb_pdf('sale.action_report_saleorder', order.ids)
        page = ' '.join(PdfReader(io.BytesIO(doc), strict=False).pages[0].extract_text().split())
        require(fmt == 'pdf' and company.name in page and 'Fit-Out' not in page and order.name in page,
                'Quotation issuer mismatch')
    print('CHECK both PDF headers and VAT journal lines', flush=True)

    def ledger():
        env.flush_all()
        env.cr.execute("""SELECT count(*), sum(debit), sum(credit), md5(string_agg(md5(row_to_json(l)::text),''
                          ORDER BY l.id)) FROM account_move_line l WHERE parent_state='posted'""")
        return env.cr.fetchone()
    before = ledger()
    jobs = {j['key']: j['project_id'] for j in manifest['jobs']}
    require(set(jobs) == {'villas','tower','warehouse','school','retail'} and len(set(jobs.values())) == 5, 'Job scope')
    for key, rid in jobs.items():
        job = env['project.project'].browse(rid).with_context(tracking_disable=True)
        require(job.company_id == company and job.stage_id == env.ref('project.project_project_stage_0'), 'Project drift')
        job.stage_id = env.ref('project.project_project_stage_2' if key == 'retail' else 'project.project_project_stage_1')
        require(job.stage_id.fold == (key == 'retail'), 'Stage mismatch')
    print('CHECK stages', len(jobs), flush=True)
    readings = env['jakh.equipment.meter.reading'].search([('equipment_id','=',22)], order='id')
    require(readings.ids == [1,2,3,4] and readings.mapped('hours') == [8.,14.,21.,29.]
            and all(r.company_id == company and r.source == 'diary' and str(r.date)=='2026-11-13'
                    and r.diary_line_id.diary_id.state == 'approved' and r.diary_line_id.equipment_id == r.equipment_id
                    for r in readings), 'Unexpected meter history')
    running = 0
    for i, reading in enumerate(readings.sorted(lambda r:r.diary_line_id.diary_id.date)):
        line = reading.diary_line_id
        require(line.diary_id.id == 56-i and str(line.diary_id.date) == '2026-11-'+str(10+i), 'Diary drift')
        running += line.hours
        reading.write({'date':line.diary_id.date, 'hours':running})
    readings._check_sequence()
    require(running == readings.equipment_id.jakh_meter_hours == 29, 'Final hours changed')
    print('CHECK cumulative hours', readings.sorted('date').mapped('hours'), flush=True)
    tender = env['crm.lead'].search([('jakh_tender_reference','=','CT-PODIUM-RFP-01')])
    require(tender.ids == [17] and tender.company_id == company and not tender.jakh_estimate_ids
            and tender.jakh_estimator_id, 'Tender drift')
    lead = tender.with_user(tender.jakh_estimator_id).with_company(company)
    study = lead.env['jakh.estimate'].browse(lead.action_jakh_new_estimate()['res_id'])
    study.write({'line_ids':[Command.create({'code':'CT-PODIUM-01','name':'Podium glazing survey and coordination',
        'quantity':1,'uom_id':env.ref('uom.product_uom_unit').id,
        'resource_ids':[Command.create({'name':'Survey crew','resource_type':'labour','quantity':10,'unit_cost':850})]})]})
    require(tender.jakh_estimate_ids.ids == study.ids and study.state == 'draft', 'Tender estimate mismatch')
    require(ledger() == before, 'Posted journal lines changed')
    print('CHECK draft study and unchanged posted ledger', before[0], flush=True)


if __name__ == '__main__':
    try:
        rehearse(env)
    finally:
        env.cr.rollback()
