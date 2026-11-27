"""Add one linked, fictional glazing walkthrough using native business actions.

Called by the offline demo-readiness extension only. Does not provision users,
change existing budgets, approve on behalf of another identity or send messages.
The caller enforces provenance, exclusivity, preservation, commit and rollback.
"""
from odoo import Command, fields
from odoo.exceptions import UserError
from demo_evidence import evidence_pdf


def create(coverage):
    # Product/store setup belongs to the actual normal platform owner, not a
    # director with an assumed product-administration permission. Reviews below
    # still use the independent named technical, director and finance identities.
    d = coverage.env
    technical = coverage.actor('technical_engineer')
    quality = coverage.actor('quality_hse')
    finance = coverage.actor('cfo')
    company = d.company
    save = coverage.save
    project = save('glazing_project', d['project.project'].create({
        'name': 'Crescent Tower — 20-floor glazing walkthrough', 'company_id': company.id,
        'user_id': coverage.people['project_manager'].id, 'privacy_visibility': 'employees'}))
    project._jakh_prepare_cost_centre()
    project.message_subscribe(partner_ids=(coverage.people['technical_engineer']
        | coverage.people['quality_hse'] | coverage.people['cfo']).partner_id.ids)
    warehouse = d['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
    category = d['product.category'].search([('property_valuation', '=', 'real_time')], limit=1)
    journal = d['account.journal'].search([('company_id', '=', company.id), ('type', '=', 'sale')], limit=1)
    purchase = d['account.journal'].search([('company_id', '=', company.id), ('type', '=', 'purchase')], limit=1)
    vendor = d['res.partner'].search([('company_id', '=', company.id), ('supplier_rank', '>', 0)], order='id', limit=1)
    customer = d['res.partner'].search([('company_id', '=', company.id), ('customer_rank', '>', 0)], order='id', limit=1)
    if not warehouse or not category or not journal.default_account_id or not purchase.default_account_id or not vendor or not customer:
        raise UserError('Retained sales-demo accounting, stores and partners are required.')
    product = save('glazing_product', d['product.product'].create({
        'name': 'W01 double-glazed window — 1200 × 1500 mm', 'default_code': 'SHOW-W01',
        'company_id': company.id, 'type': 'consu', 'is_storable': True, 'tracking': 'serial',
        'standard_price': 1200, 'purchase_method': 'receive', 'categ_id': category.id,
        'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]}))
    building = save('glazing_building', d['jakh.project.location'].create({
        'name': 'Crescent Tower', 'code': 'CT', 'kind': 'building', 'project_id': project.id}))
    floors = save('glazing_floors', d['jakh.project.location'].create([{
        'name': 'Floor %02d' % floor, 'code': 'CT-F%02d' % floor, 'kind': 'floor',
        'parent_id': building.id, 'project_id': project.id} for floor in range(1, 21)]))
    wbs = save('glazing_wbs', d['jakh.wbs'].create({
        'name': 'Façade / W01 windows', 'code': 'SHOW-WIN', 'project_id': project.id,
        'budget_amount': 1020000,
        'budget_line_ids': [Command.create({'cost_type': 'material', 'name': 'Approved W01 take-off plus allowance and spares',
            'product_id': product.id, 'uom_id': product.uom_id.id, 'quantity': 850, 'unit_rate': 1200})]}))
    wbs.action_release()
    budget = save('glazing_budget', wbs.budget_line_ids)
    contract = save('glazing_contract', d['jakh.project.contract'].create({
        'name': 'Crescent Tower glazing package', 'project_id': project.id, 'partner_id': customer.id,
        'journal_id': journal.id, 'income_account_id': journal.default_account_id.id,
        'line_ids': [Command.create({'code': 'CT-W01', 'name': 'Supply and install W01 windows',
            'wbs_id': wbs.id, 'location_id': floors[0].id, 'quantity': 800, 'unit_price': 1800,
            'uom_id': product.uom_id.id})]}))
    contract.action_activate()
    revisions = {}
    for kind, title in (('drawing', 'Window schedule / quantity study'), ('specification', 'Façade performance specification'),
                        ('submittal', 'Material approval: W01 glass and frame'), ('method', 'Window installation method'),
                        ('itp', 'Glazing inspection and test plan')):
        document = save('glazing_document_' + kind, technical['jakh.document'].create({
            'name': title, 'code': 'CT-' + kind.upper(), 'kind': kind, 'project_id': project.id, 'wbs_id': wbs.id}))
        revision = technical['jakh.document.revision'].create({'name': 'C', 'document_id': document.id,
            'summary': 'Fictional walkthrough: 20 floors × 40 W01 windows; specification and inspection evidence.',
            'reviewer_id': coverage.people['director'].id, 'due_date': fields.Date.today()})
        notes = {
            'drawing': ['Quantity basis: twenty floors with forty W01 openings per floor: 800 net windows.',
                        'Allow 5% for fabrication and handling: 40 windows. Add 10 maintenance spares: 850 budgeted.',
                        'Each floor allocation refers to this schedule revision C. Actual breakage is recorded separately; allowance is not permission to scrap.'],
            'specification': ['W01 scenario dimensions: 1200 x 1500 mm, double glazing and approved aluminium frame.',
                              'Compare manufacturer submission, finish, dimensions and project requirements before release.',
                              'This fictional example sets no certified structural, fire or thermal performance rating.'],
            'submittal': ['W01 glass and frame submission is linked to the controlled drawing and specification revision C.',
                         'Check manufacturer identity, finish, dimensions and supporting certificates before purchasing or installation.',
                         'Consultant conditions and revised submissions remain separate recorded decisions.'],
            'method': ['Identify the floor and opening, verify released serial, confirm handling and fixing preparation.',
                       'Install to the approved project method; record opening, installer and serial, then request inspection.',
                       'Rejected or damaged units require an NCR or removal decision and traceable return, replacement or approved scrap.'],
            'itp': ['Receipt hold point: inspect the delivered serial and approved material evidence before issue.',
                    'Installation hold point: verify opening identification, alignment, fixing and seal evidence.',
                    'Final consultant decision is separate from site completion. Conditional approval requires follow-up evidence and resubmission.'],
        }[kind]
        pdf = evidence_pdf('CT-' + kind.upper() + '-C', title, project=project.name, day=fields.Date.today(),
            metadata=[('Revision','C'),('Document type',kind),('Study author','Technical engineer'),
                      ('Review authority','Independent director; see native approval history')],
            items=[('Net W01 openings',800,'piece',1200),('5% handling allowance',40,'piece',1200),
                   ('Maintenance spares',10,'piece',1200)] if kind == 'drawing' else (), notes=notes)
        technical['ir.attachment'].create({'name': 'Crescent-' + kind + '-C.pdf',
            'mimetype': 'application/pdf', 'raw': pdf,
            'res_model': revision._name, 'res_id': revision.id})
        revision.action_submit()
        revision.with_user(coverage.people['director']).action_approve()
        revisions[kind] = save('glazing_revision_' + kind, revision)
    plan = save('glazing_plan', d['jakh.material.plan'].create({
        'name': 'W01 budget basis — 800 windows + 5% allowance + 10 spares', 'budget_line_id': budget.id,
        'study_revision_id': revisions['drawing'].id, 'specification_revision_id': revisions['specification'].id,
        'submittal_revision_id': revisions['submittal'].id, 'method_revision_id': revisions['method'].id,
        'itp_revision_id': revisions['itp'].id, 'manufacturer_reference': 'W01 approved aluminium frame / double glazing',
        'compliance_note': 'Compare approved glazing, frame finish, dimensions and installation test requirements against revision C.',
        'rate_reference': 'Fictional quotation CT-Q01 revision C', 'unit_rate': 1200, 'waste_percent': 5,
        'spare_quantity': 10, 'allowance_reason': '5% documented fabrication/handling allowance; 10 maintenance spares. Actual losses remain separately recorded.',
        'allocation_ids': [Command.create({'location_id': floor.id, 'quantity': 40,
            'takeoff_reference': 'Window schedule C / ' + floor.code}) for floor in floors]}))
    plan.action_submit()
    plan.with_env(finance).action_approve()
    consumption = save('glazing_consumption', d['stock.location'].create({
        'name': 'Crescent Tower / installed materials', 'usage': 'inventory', 'company_id': company.id,
        'valuation_account_id': purchase.default_account_id.id}))
    demand = save('glazing_demand', d['jakh.material.request'].create({
        'name': 'Floor 01 — first seven W01 windows', 'project_id': project.id, 'wbs_id': wbs.id,
        'contract_line_id': contract.line_ids.id, 'location_id': floors[0].id, 'product_id': product.id,
        'quantity': 7, 'source_location_id': warehouse.lot_stock_id.id, 'consumption_location_id': consumption.id,
        'reason': 'First-floor opening sequence; issue six after inspection, retain one on quality hold.'}))
    demand.action_submit(); demand.action_approve(); demand.action_prepare_shortage()
    request = save('glazing_purchase_request', demand.request_id)
    request.write({'supplier_id': vendor.id})
    d['jakh.purchase.request.cost'].create({'line_id': request.line_ids.id, 'unit_price': 1200})
    request.action_submit(); request.action_approve(); request.action_release()
    order = save('glazing_purchase_order', request.purchase_order_id)
    order.button_confirm()
    incoming = order.picking_ids.move_ids
    incoming.write({'quantity': 7, 'picked': True})
    incoming.move_line_ids.unlink()
    serials = save('glazing_serials', d['stock.lot'].create([{
        'name': 'CT-W01-%04d' % index, 'product_id': product.id, 'company_id': company.id} for index in range(1, 8)]))
    for serial in serials:
        d['stock.move.line'].create({'move_id': incoming.id, 'picking_id': incoming.picking_id.id,
            'product_id': product.id, 'uom_id': product.uom_id.id, 'quantity': 1, 'lot_id': serial.id,
            'location_id': incoming.location_id.id, 'location_dest_id': incoming.location_dest_id.id})
    incoming._action_done()
    save('glazing_receipt', incoming.picking_id)

    def inspection(label, result, receipt=False, installation=False, close=True):
        case = quality['jakh.assurance.case'].create({'name': label, 'kind': 'inspection',
            'project_id': project.id, 'wbs_id': wbs.id, 'location_id': floors[0].id,
            'due_date': fields.Date.today(), 'material_receipt_line_id': receipt.id if receipt else False,
            'material_installation_id': installation.id if installation else False,
            'description': '<p>Fictional inspection against the approved W01 specification and ITP revision C.</p>',
            'resolution': '<p>Authorised inspection response recorded; evidence remains linked.</p>',
            'material_result': result, 'consultant_reference': 'Walkthrough MIR/WIR response / ' + label})
        quality['ir.attachment'].create({'name': 'Fictional-inspection-response.txt',
            'raw': b'FICTIONAL DEMONSTRATION RESPONSE. This is a native workflow example, not real consultant certification.',
            'res_model': case._name, 'res_id': case.id})
        case.action_submit(); case.action_start()
        if close:
            case.action_resolve(); case.action_close()
        return save('inspection_' + label, case)

    releases = d['jakh.material.batch.release']
    for index, serial in enumerate(serials):
        receipt = incoming.move_line_ids.filtered(lambda row: row.lot_id == serial)
        values = {'plan_id': plan.id, 'receipt_line_id': receipt.id, 'manufacturer_batch': 'CT factory batch C / certificate W01-C'}
        values['inspection_id'] = inspection('MIR-%04d' % (index + 1),
            'accepted' if index < 6 else False, receipt=receipt, close=index < 6).id
        release = d['jakh.material.batch.release'].create(values)
        if index < 6:
            release.action_release()
        releases |= release
    save('glazing_batch_releases', releases)
    demand.write({'issue_quantity': 6})
    picking = d['stock.picking'].browse(demand.action_prepare_issue()['res_id'])
    issue = picking.move_ids
    issue.write({'quantity': 6, 'picked': True})
    issue.move_line_ids.unlink()
    for serial in serials[:6]:
        d['stock.move.line'].create({'move_id': issue.id, 'picking_id': picking.id,
            'product_id': product.id, 'uom_id': product.uom_id.id, 'quantity': 1, 'lot_id': serial.id,
            'location_id': issue.location_id.id, 'location_dest_id': issue.location_dest_id.id})
    issue._action_done()
    save('glazing_issue', picking)
    installations = d['jakh.material.installation']
    for index, serial in enumerate(serials[:5]):
        row = d['jakh.material.installation'].create({'plan_id': plan.id, 'location_id': floors[0].id,
            'opening': 'F01-East-W%03d' % (index + 1), 'quantity': 1,
            'issue_line_id': issue.move_line_ids.filtered(lambda line: line.lot_id == serial).id,
            'batch_release_id': releases.filtered(lambda release: release.lot_id == serial).id})
        row.action_install()
        if index in (0, 1, 2):
            result = 'accepted' if index == 0 else 'rejected'
            row.write({'inspection_id': inspection('WIR-%04d' % (index + 1), result, installation=row).id})
            if result == 'rejected':
                ncr = quality['jakh.assurance.case'].create({'name': 'W01 seal / alignment correction — opening %03d' % (index + 1),
                    'kind': 'ncr', 'project_id': project.id, 'wbs_id': wbs.id, 'location_id': floors[0].id,
                    'due_date': fields.Date.today(), 'description': '<p>Correct the seal or alignment and request reinspection. Do not erase the rejected decision.</p>'})
                row.write({'ncr_id': save('glazing_ncr_%s' % index, ncr).id})
            row.action_record_inspection()
            if index == 2:
                row.write({'inspection_id': inspection('WIR-0003-R1', 'accepted', installation=row).id})
                row.action_record_inspection()
        installations |= row
    save('glazing_installations', installations)
    # The fifth serial is broken after installation. Native return reverses the
    # issue before stock scrap posts its loss; installation never expenses twice.
    broken = installations[4]
    returned = save('glazing_return', d['jakh.material.return'].create({'name': 'Broken W01 window — return for controlled scrap',
        'issue_move_id': issue.id, 'quantity': 1, 'reason': 'Serial CT-W01-0005 broken during handling after installation; segregate and replace.'}))
    evidence = d['ir.attachment'].create({'name': 'Fictional-breakage-report.txt', 'raw': b'FICTIONAL: serial CT-W01-0005, floor 01, opening E-W005. One broken pane; reviewed return and native scrap required.',
        'res_model': returned._name, 'res_id': returned.id})
    returned.write({'evidence_attachment_ids': [Command.set(evidence.ids)]})
    returned.action_submit(); returned.action_approve()
    reverse = d['stock.picking'].browse(returned.action_prepare_picking()['res_id'])
    reverse.move_ids.write({'quantity': 1, 'picked': True})
    reverse.move_ids.move_line_ids.write({'lot_id': broken.lot_id.id})
    reverse.move_ids._action_done()
    loss_location = save('glazing_loss_location', d['stock.location'].create({
        'name': 'Crescent Tower / approved material loss', 'usage': 'inventory',
        'company_id': company.id, 'valuation_account_id': purchase.default_account_id.id}))
    scrap = save('glazing_scrap', d['stock.move'].create({'product_id': product.id, 'uom_id': product.uom_id.id,
        'quantity': 1, 'product_uom_qty': 1, 'company_id': company.id, 'location_id': warehouse.lot_stock_id.id,
        'location_dest_id': loss_location.id, 'lot_ids': [Command.set(broken.lot_id.ids)]}))
    scrap.action_scrap()
    broken.write({'removal_reason': 'Broken glazing; reviewed return and completed native scrap.',
        'disposition': 'scrap', 'disposition_line_id': scrap.move_line_ids.id})
    broken.action_remove()
    broken.action_record_scrap_cost()
    replacement = save('glazing_replacement', d['jakh.material.installation'].create({
        'plan_id': plan.id, 'location_id': floors[0].id, 'opening': broken.opening, 'quantity': 1, 'replaces_id': broken.id,
        'issue_line_id': issue.move_line_ids.filtered(lambda line: line.lot_id == serials[5]).id,
        'batch_release_id': releases.filtered(lambda release: release.lot_id == serials[5]).id}))
    replacement.action_install()
    replacement.write({'inspection_id': inspection('WIR-0005-R1', 'accepted', installation=replacement).id})
    replacement.action_record_inspection()
    return {'floors': len(floors), 'required_windows': plan.net_quantity, 'allowance_windows': plan.waste_quantity,
            'maintenance_spares': plan.spare_quantity, 'planned_purchase': plan.gross_quantity,
            'serials_received': len(serials), 'quality_holds': len(releases.filtered(lambda row: row.state != 'released')),
            'installation_decisions': len((installations | replacement).decision_ids), 'native_scrap_reconciled': bool(broken.loss_cost_entry_id)}
