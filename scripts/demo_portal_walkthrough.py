"""Fictional supplier evidence and consultant work on the new glazing project.

Normal portal submissions and explicit project invitations are used. No passwords,
API credentials, invitation messages or real external services are configured.
"""
from datetime import timedelta
from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools.binary import BinaryBytes
from odoo.addons.jakh_portal.models.external_scope import supplier_orders
from demo_evidence import evidence_pdf


def consultant_persona(coverage):
    """Keep an existing active demo persona, or explicitly prepare a missing one.

    Never repurpose an unmarked account or reactivate previously revoked access.
    Creation is inside the enclosing offline demo transaction and sends no invite.
    """
    env, save = coverage.env, coverage.save
    users = env['res.users'].with_context(active_test=False)
    consultant = users.search([('login', '=', 'view-as.portal-consultant')])
    if consultant:
        if len(consultant) != 1 or not consultant.active or not consultant.jakh_view_as_demo or not consultant.share:
            raise UserError('The reserved consultant account requires review; existing access will not be changed.')
        return save('consultant_persona', consultant)
    contact = save('consultant_contact', env['res.partner'].create({
        'name': 'Leila Mansour — fictional resident engineer', 'company_id': env.company.id}))
    consultant = env['jakh.view.as']._prepare_portal_persona('portal.consultant', contact)
    if (not consultant.active or not consultant.share or not consultant.jakh_view_as_demo
            or consultant.partner_id != contact
            or consultant.group_ids != env.ref('base.group_portal')):
        raise UserError('The new fictional consultant must have portal-only access.')
    return save('consultant_persona', consultant)


def create(coverage, material_records):
    env, save = coverage.env, coverage.save
    def material(key):
        row = material_records[key]
        return env[row['model']].browse(row['ids']).exists()
    project = material('glazing_project')
    product = material('glazing_product')
    order = material('glazing_purchase_order')
    vendor = order.partner_id
    if env['res.users'].with_context(active_test=False).search_count([('login', '=', 'view-as.portal-supplier')]):
        raise UserError('An existing supplier persona requires review; never take over or repurpose its access.')
    contact = save('supplier_contact', env['res.partner'].create({'name': 'Maya Karim — supplier demonstration contact',
        'parent_id': vendor.id, 'type': 'contact', 'company_id': env.company.id}))
    user = save('supplier_persona', env['jakh.view.as']._prepare_portal_persona('portal.supplier', contact))
    party = save('supplier_party', env['jakh.project.party'].create({'project_id': project.id,
        'partner_id': vendor.id, 'role': 'supplier', 'appointment_reference': 'Fictional Crescent Tower supply appointment'}))
    party.action_activate()
    env['jakh.external.access'].create({'project_id': project.id, 'party_id': party.id, 'contact_id': contact.id,
        'level': 'reviewer', 'send_invitation': False, 'date_to': fields.Date.today() + timedelta(days=90)}).action_apply()
    member = save('supplier_member', env['jakh.project.party.member'].search([
        ('party_id', '=', party.id), ('user_id', '=', user.id)]))
    rfq = save('supplier_rfq', env['purchase.order'].create({'partner_id': vendor.id, 'company_id': env.company.id,
        'jakh_portal_project_id': project.id, 'order_line': [Command.create({'product_id': product.id,
            'name': 'W01 maintenance spares — availability and delivery proposal', 'product_qty': 10,
            'price_unit': 1200, 'uom_id': product.uom_id.id, 'date_planned': fields.Datetime.now()})]}))
    external = env(user=user.id)
    source = supplier_orders(external).filtered(lambda po: po.id == rfq.id)
    submissions = external['jakh.supplier.submission']
    def document(reference, title, *, metadata=(), items=(), notes=()):
        return evidence_pdf(reference,title,project=project.name,day=fields.Date.today(),
                            metadata=metadata,items=items,currency=order.currency_id.name,notes=notes)
    quoted_items = [(product.display_name,10,product.uom_id.name,1200)]
    quote_a = document('CT-Q01-A','Supplier quotation - initial review',
        metadata=[('RFQ',rfq.name),('Supplier',vendor.name),('Valid until',fields.Date.today()+timedelta(days=30))],
        items=quoted_items,notes=['Six windows available now; four more available in ten days.',
        'Initial submission: frame-finish certificate outstanding. Internal buyer must review before acceptance.'])
    quote_b = document('CT-Q01-B','Supplier quotation - corrected submission',
        metadata=[('RFQ',rfq.name),('Corrects','CT-Q01-A'),('Supplier',vendor.name),
                  ('Valid until',fields.Date.today()+timedelta(days=30))],items=quoted_items,
        notes=['Six windows available now; remaining four due in ten days.',
               'Fictional frame-finish evidence reference: CT-SUBMITTAL revision C. Confirm site access and delivery slot.',
               'Scenario prices are before tax; the native order determines the final tax and total.'])
    lines = [(source.order_line, 10, 1200, 6, fields.Date.today() + timedelta(days=10))]
    quote = submissions._submit(source, member.with_env(external), 'quote', 'CT-Q01-A',
        'Six pieces available now; remaining four in ten days. Fictional demonstration quotation.',
        lines=lines, uploads=[('CT-quotation-A.pdf', quote_a, 'application/pdf')], valid_until=fields.Date.today()+timedelta(days=30))
    quote = save('supplier_quote_rejected', quote.with_env(env))
    quote.write({'review_note': 'Please include the frame-finish certificate and reconfirm the balance delivery date.'})
    quote.action_reject()
    corrected = submissions._submit(source, member.with_env(external), 'quote', 'CT-Q01-B',
        'Frame-finish evidence attached; six immediately available and four due in ten days.', lines=lines,
        uploads=[('CT-quotation-B.pdf', quote_b, 'application/pdf')], previous=quote.with_env(external),
        valid_until=fields.Date.today()+timedelta(days=30))
    corrected = save('supplier_quote_accepted', corrected.with_env(env))
    corrected.write({'review_note': 'Price, quantity, available balance and delivery dates checked. Internal buyer retains confirmation authority.'})
    corrected.action_accept(); corrected.action_apply_quote()
    save('supplier_message', submissions._submit(source, member.with_env(external), 'message', 'CT-DELIVERY-01',
        'Please confirm the site delivery slot and access requirements. This is a fictional supplier conversation.').with_env(env))
    confirmed = supplier_orders(external).filtered(lambda po: po.id == order.id)
    bill_lines = [(confirmed.order_line, 7, 1200, 7, fields.Date.today())]
    invoice_pdf = document('CT-SUP-INV-01','Supplier invoice - received windows',
        metadata=[('Purchase order',order.name),('Supplier',vendor.name),('Receipt quantity','Seven serial-numbered W01 windows')],
        items=[(product.display_name,7,product.uom_id.name,1200)],
        notes=['Serials CT-W01-0001 through CT-W01-0007 received against the purchase order.',
               'Quality release is a separate event. One received serial remains on inspection hold.',
               'This is the fictional supplier source for the native reviewed and posted bill, not an additional bill.'])
    invoice = submissions._submit(confirmed, member.with_env(external), 'invoice', 'CT-SUP-INV-01',
        'Seven serial-numbered windows received; supplier invoice submitted for internal matching.',
        lines=bill_lines, uploads=[('CT-supplier-invoice.pdf', invoice_pdf, 'application/pdf')], invoice_date=fields.Date.today())
    invoice = save('supplier_invoice_submission', invoice.with_env(env))
    invoice.write({'review_note': 'Seven receipts matched; prepare and review the native supplier bill before posting.'})
    invoice.action_accept(); invoice.action_prepare_bill()
    bill = save('supplier_bill', invoice.bill_id)
    bill.action_post()
    bank = env['account.journal'].search([('company_id', '=', env.company.id), ('type', '=', 'bank')], limit=1)
    register = env['account.payment.register'].with_context(active_model='account.move', active_ids=bill.ids).create({
        'journal_id': bank.id, 'payment_method_line_id': bank.outbound_payment_method_line_ids[:1].id,
        'payment_date': fields.Date.today(), 'amount': abs(bill.amount_residual)})
    payments = save('supplier_payment', register._create_payments())
    remittance_pdf = document('CT-REM-01','Remittance advice - fictional native payment',
        metadata=[('Supplier bill',bill.name),('Supplier invoice','CT-SUP-INV-01'),
                  ('Payment journal',bank.name),('Paid amount',f"{sum(payments.mapped('amount')):,.2f} {bill.currency_id.name}")],
        notes=['The ERP records the native bill, payment and reconciliation. Follow those records to inspect status.',
               'This is not a bank-issued confirmation. No real transfer or banking connection occurred.'])
    advice = save('supplier_remittance' , env['jakh.supplier.remittance'].create({'invoice_id': bill.id,
        'reference': 'CT-REM-01 — fictional demonstration payment', 'note': 'Native reconciled demonstration payment; this attachment is not a real bank confirmation.',
        'proof': BinaryBytes(remittance_pdf), 'filename': 'CT-fictional-payment-evidence.pdf'}))
    advice.action_publish()
    # Add an explicitly appointed task for the explicitly prepared fictional consultant,
    # never for an arbitrary external account or an unrelated existing project.
    consultant = consultant_persona(coverage)
    engineer = save('glazing_engineer_party', env['jakh.project.party'].create({'project_id': project.id,
        'partner_id': consultant.partner_id.commercial_partner_id.id, 'role': 'engineer',
        'appointment_reference': 'Fictional Crescent Tower resident-engineer appointment'}))
    engineer.action_activate()
    env['jakh.external.access'].create({'project_id': project.id, 'party_id': engineer.id,
        'contact_id': consultant.partner_id.id, 'level': 'reviewer', 'send_invitation': False,
        'date_to': fields.Date.today()+timedelta(days=90)}).action_apply()
    consultant_member = save('glazing_engineer_member', env['jakh.project.party.member'].search([
        ('party_id', '=', engineer.id), ('user_id', '=', consultant.id)]))
    installation = material('glazing_installations').filtered(lambda row: row.state == 'installed')[:1]
    quality = coverage.actor('quality_hse')
    case = save('consultant_installation_inspection', quality['jakh.assurance.case'].create({
        'name': 'W01 installation — consultant final test certificate review', 'kind': 'inspection',
        'project_id': project.id, 'wbs_id': installation.plan_id.wbs_id.id, 'location_id': installation.location_id.id,
        'material_installation_id': installation.id, 'portal_inspection_party_id': engineer.id,
        'due_date': fields.Date.today()+timedelta(days=3), 'description': '<p>Review the installed serial, opening, seal and air/water-test evidence.</p>',
        'resolution': '<p>Site checks complete; awaiting the appointed consultant response.</p>'}))
    inspection_metadata = [('Opening',installation.opening),('Lot / serial',installation.lot_id.name),
                           ('Location',installation.location_id.name),('Quantity','One W01 window')]
    inspection_pdf = document('CT-WIR-01','Installation inspection - initial submission',metadata=inspection_metadata,
        notes=['Inspect the identified installed window against CT-METHOD and CT-ITP revision C.',
               'Site evidence records seal, alignment and opening identification. Final air/water-test evidence is outstanding.',
               'An appointed consultant decides through the portal. Submission alone is not acceptance.'])
    conditional_pdf = document('CT-WIR-01-B','Consultant review - conditional response',metadata=inspection_metadata,
        notes=['Conditional response: provide the final air/water-test certificate and resubmit for final acceptance.',
               'Material is not released and installation is not finally accepted by this conditional decision.',
               'The responding identity, actual timestamp, comments and attachments remain in the native response history.'])
    revised_pdf = document('CT-WIR-01-R1','Installation reinspection - revised evidence',metadata=inspection_metadata,
        notes=['Fictional test-evidence reference CT-AW-01 has now been added for the consultant to review.',
               'This sample is not an accredited air/water test result. It illustrates evidence submission and traceability.',
               'Final decision remains pending on a new inspection; the original conditional response is retained.'])
    file = quality['ir.attachment'].create({'name': 'CT-inspection-evidence.pdf', 'raw': inspection_pdf,
        'mimetype': 'application/pdf', 'res_model': case._name, 'res_id': case.id})
    case.portal_inspection_file_ids = [Command.set(file.ids)]
    case.action_submit(); case.action_start(); case.action_resolve(); case.action_request_portal_inspection()
    # Mirror the portal route: a server-side target read, followed by the live
    # member check in _jakh_respond. The submitting identity remains consultant.
    target = case.with_user(consultant).sudo()
    if target._portal_inspection_member(consultant) != consultant_member:
        raise UserError('The consultant has no current grant for this exact inspection.')
    response = env['jakh.client.response'].with_user(consultant)._jakh_respond(target,
        'inspection', 'conditional', 'Provide the final air/water-test certificate and resubmit for final acceptance.',
        member=consultant_member.with_user(consultant), view_as=True,
        uploads=[('CT-conditional-response.pdf', conditional_pdf, 'application/pdf')])
    save('consultant_conditional_response', response.with_env(env))
    follow = quality['jakh.assurance.case'].browse(case.action_resubmit_portal_inspection()['res_id'])
    revised_file = file.copy({'name': 'CT-reinspection-test-certificate.pdf', 'raw': revised_pdf, 'res_id': follow.id})
    follow.write({'resolution': '<p>Missing test certificate attached; ready for final review.</p>',
        'portal_inspection_file_ids': [Command.set(revised_file.ids)]})
    follow.action_submit(); follow.action_start(); follow.action_resolve(); follow.action_request_portal_inspection()
    save('consultant_resubmission_pending', follow)
    return {'supplier_submissions': 4, 'published_remittances': 1, 'reconciled_native_payment': bool(payments),
            'consultant_conditional_responses': 1, 'consultant_pending_resubmissions': 1,
            'invitation_email_sent': False, 'real_bank_transport_used': False}
