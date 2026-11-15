"""Portal demo grants and the consultant's registers for the public demo (owner decisions, 15 November 2026).

The four View-as portal personas are fictional demo contacts with no password. The portals review
of 15 November 2026 left four owner decisions; the owner chose the recommended ones:

- Vinod Pillai (Demo), BlueShield Waterproofing: a Subcontractor reviewer grant on Marina Gate
  Residences G+4, the project of the firm's active subcontract agreement, so View as ->
  Subcontractor portal shows it (since jakh_portal 20.0.3 the page needs an explicit grant).
- Rania Saeed (Demo), Marina Gate Holdings: her Employer reviewer access gets the end date the
  other personas have, 12 February 2027 (it had none since its migration).
- Leila Mansour (Crescent Tower Engineer) and Maya Karim (Gulf Readymix supplier): confirmed as
  they are (the portal walkthrough gave both reviewer access to 12 February 2027). Crescent Tower gets two fictional RFIs, one fictional submittal and one
  fictional NCR shared with the Engineer, so the consultant's registers and My court are not empty.
- Firms without portal contacts are left alone.

Every grant goes through Give portal access (jakh.external.access) as a director, with no invitation
email; registers go through their normal actions as the technical engineer (the document controller reviews) and the
quality lead. Demo only (marked demonstration database, sales demo company), never as superuser,
offline, no mail, financial facts compared. Default rolls back. Recorded in
jakh.sales_demo.portal_grants.v1; a replay finds everything present and changes nothing.
The grants end on 12 February 2027: extend them before then (handover).
"""
from datetime import date, timedelta
import json
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.addons.jakh_portal.models.external_scope import order_project, supplier_orders
from demo_evidence import evidence_pdf
from expand_sales_demo import Coverage, financial_baseline, verify_financial_baseline
from extend_demo_readiness import PORTAL_KEY, require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.portal_grants.v1'
END = date(2027, 2, 12)
DECISION = 'Owner decisions, 15 November 2026: portal demo grants (recommended choices)'
PERSONAS = {'client': ('view-as.portal-client', 'employer'), 'consultant': ('view-as.portal-consultant', 'engineer'),
            'supplier': ('view-as.portal-supplier', 'supplier'), 'subcontractor': ('view-as.portal-subcontractor', 'subcontractor')}
RFIS = (
    {'subject': 'Curtain wall bracket spacing at level 12',
     'question': 'Shop drawing CW-210 shows brackets at 1.2 m, the structural note asks for 0.9 m at the corners. Which governs?',
     'spec_section': 'CW-210 / S-501', 'cost_impact': 'possible', 'time_impact': 'possible'},
    {'subject': 'Fire-stopping at the slab edge behind the spandrel',
     'question': 'Confirm the fire-stopping product and its depth at the slab edge before the spandrel panels close.',
     'spec_section': 'Section 07 84 00', 'cost_impact': 'none', 'time_impact': 'none'},
)
SUBMITTAL = {'document': 'Structural glazing sealant data sheet', 'code': 'CT-SUB-DEMO-01',
             'subject': 'Structural glazing sealant — product data'}
NCR = {'name': 'Sealant joint gaps at level 9 curtain wall (fictional)',
       'description': '<p>Fictional demonstration: three vertical joints on the level 9 east face show gaps of up to 4 mm.</p>',
       'resolution': '<p>Joints raked out and resealed with the approved sealant; photos and adhesion test attached in the '
                     'fictional site record.</p>'}


def persona(env, key):
    login, _role = PERSONAS[key]
    user = env['res.users'].sudo().with_context(active_test=False).search([('login', '=', login)])
    if len(user) != 1 or not user.active or not user.share or not user.jakh_view_as_demo:
        raise UserError('The demo persona %s needs review; its access is not changed.' % login)
    return user


def memberships(env, user, role):
    return env['jakh.project.party.member'].sudo().search(
        [('user_id', '=', user.id), ('role', '=', role), ('state', '=', 'active')], order='id')


def one_membership(env, key):
    user = persona(env, key)
    members = memberships(env, user, PERSONAS[key][1])
    if len(members) != 1:
        raise UserError('The %s persona must hold exactly one active %s access; found %d.' % (key, PERSONAS[key][1], len(members)))
    return user, members


def give_access(director, project, contact, *, party=None, partner=None, role=None):
    """Give portal access exactly as a director does in the project: reviewer, until END, no email."""
    values = {'project_id': project.id, 'contact_id': contact.id, 'level': 'reviewer', 'date_to': END, 'send_invitation': False}
    values.update({'party_id': party.id} if party else {'new_partner_id': partner.id, 'new_role': role})
    director['jakh.external.access'].create(values).action_apply()


def subcontract_scope(env, firm, project):
    """The firm's active subcontract finance agreements on this project (what the portal page lists)."""
    agreements = env['jakh.subcontract.finance.agreement'].sudo().search(
        [('purchase_order_id.partner_id', 'child_of', firm.id), ('state', '=', 'active')])
    return agreements.filtered(lambda agreement: order_project(agreement.purchase_order_id) == project)


def walkthrough_member(env, records, key, persona_key):
    """The Crescent Tower access the portal walkthrough gave this persona (confirmed as it is)."""
    row = records.get(key) or {}
    member = env['jakh.project.party.member'].sudo().browse(row.get('ids') or []).exists()
    if (len(member) != 1 or member.state != 'active' or member.user_id != persona(env, persona_key)
            or member.role != PERSONAS[persona_key][1] or member.level != 'reviewer'
            or not member.date_to or member.date_to < fields.Date.context_today(env.user)):
        raise UserError('The walkthrough %s access needs review; nothing is granted.' % persona_key)
    return member


def plan(env):
    """Read-only: the personas, their projects and what this step would do."""
    _client_user, client = one_membership(env, 'client')
    marina = client.project_id
    walkthrough = json.loads(env['ir.config_parameter'].sudo().get_str(PORTAL_KEY) or '{}').get('records') or {}
    consultant = walkthrough_member(env, walkthrough, 'glazing_engineer_member', 'consultant')
    supplier = walkthrough_member(env, walkthrough, 'supplier_member', 'supplier')
    crescent = consultant.project_id
    if supplier.project_id != crescent:
        raise UserError('The walkthrough supplier and consultant are not on the same project; nothing is granted.')
    sub_user = persona(env, 'subcontractor')
    firm = sub_user.partner_id.commercial_partner_id
    sub_members = memberships(env, sub_user, 'subcontractor').filtered(lambda member: member.project_id == marina)
    agreements = subcontract_scope(env, firm, marina)
    if not agreements:
        raise UserError('%s has no active subcontract agreement on %s; nothing is granted.' % (firm.name, marina.name))
    return {'marina': marina, 'crescent': crescent, 'client': client, 'consultant': consultant, 'supplier': supplier,
            'sub_user': sub_user, 'firm': firm, 'sub_member': sub_members, 'agreements': agreements}


def grants(c, p):
    director = c.actor('director')
    if not p['sub_member']:
        party = c.env['jakh.project.party'].sudo().search([('project_id', '=', p['marina'].id), ('partner_id', '=', p['firm'].id),
                                                          ('role', '=', 'subcontractor'), ('state', '=', 'active')], limit=1)
        if party:
            give_access(director, p['marina'], p['sub_user'].partner_id, party=party)
        else:
            give_access(director, p['marina'], p['sub_user'].partner_id, partner=p['firm'], role='subcontractor')
    client = p['client']
    if client.date_to != END or client.level != 'reviewer':
        give_access(director, client.project_id, client.partner_id, party=client.party_id)
    # The consultant and the supplier are confirmed as they are.
    _user, client = one_membership(c.env, 'client')
    _user, subcontractor = one_membership(c.env, 'subcontractor')
    return client | subcontractor | p['consultant'] | p['supplier']


def registers(c, project):
    env = c.env
    technical, quality = c.actor('technical_engineer'), c.actor('quality_hse')
    manager = c.people['project_manager']
    rfis = technical['jakh.rfi'].browse()
    for row in RFIS:
        rfis |= technical['jakh.rfi'].create({**row, 'project_id': project.id, 'manager_id': manager.id})
    rfis.action_submit()
    if technical['jakh.document'].search_count([('project_id', '=', project.id), ('code', '=', SUBMITTAL['code'])]):
        raise UserError('The fictional submittal document already exists; inspect rather than repeat.')
    document = technical['jakh.document'].create({'name': SUBMITTAL['document'], 'code': SUBMITTAL['code'],
                                                  'project_id': project.id, 'kind': 'submittal'})
    revision = technical['jakh.document.revision'].create({
        'document_id': document.id, 'name': '00', 'summary': 'Product data and adhesion test report (fictional)',
        'reviewer_id': c.people['document_controller'].id, 'due_date': c.today + timedelta(days=14)})
    pdf = evidence_pdf(SUBMITTAL['code'], 'Submittal - structural glazing sealant (fictional)', project=project.name, day=c.today,
                       metadata=[('Document', SUBMITTAL['code']), ('Revision', '00')],
                       notes=['Fictional demonstration submittal for the Engineer review in the portal.',
                              'No real product approval, manufacturer or test laboratory is represented.'])
    technical['ir.attachment'].create({'name': 'CT-SUB-DEMO-01-rev00.pdf', 'raw': pdf, 'mimetype': 'application/pdf',
                                       'res_model': revision._name, 'res_id': revision.id})
    revision.action_submit()
    submittal = technical['jakh.submittal'].create({'subject': SUBMITTAL['subject'], 'project_id': project.id,
                                                    'document_revision_id': revision.id, 'manager_id': manager.id})
    submittal.action_submit()
    ncr = quality['jakh.assurance.case'].create({
        'name': NCR['name'], 'kind': 'ncr', 'project_id': project.id, 'responsible_id': c.people['quality_hse'].id,
        'due_date': c.today + timedelta(days=7), 'severity': 'medium', 'description': NCR['description'], 'share_with_parties': True})
    ncr.action_submit()
    ncr.action_start()
    ncr.write({'resolution': NCR['resolution']})
    ncr.action_resolve()
    return rfis, document, revision, submittal, ncr


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        for row in result['records'].values():
            if len(env[row['model']].sudo().with_context(active_test=False).browse(row['ids']).exists()) != len(row['ids']):
                raise UserError('Saved portal demo records are missing; inspect rather than repeat.')
        return dict(result, already_present=True)
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        c = Coverage(env, manifest)
        p = plan(env)
        members = c.save('portal_members', grants(c, p))
        rfis, document, revision, submittal, ncr = registers(c, p['crescent'])
        c.save('consultant_rfis', rfis)
        c.save('consultant_submittal_document', document)
        c.save('consultant_submittal_revision', revision)
        c.save('consultant_submittal', submittal)
        c.save('consultant_shared_ncr', ncr)
        integrity = verify_financial_baseline(env, before)
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('Portal demo grants queued mail; the transaction is refused.')
        result = {'stage': 'demo-portal-grants', 'decision': DECISION, 'end_date': str(END), 'records': c.records,
                  'projects': {'marina_gate': p['marina'].name, 'crescent_tower': p['crescent'].name},
                  'subcontract_agreements': p['agreements'].ids, 'integrity': integrity, 'mail_queued': False,
                  'invitations_sent': False, 'customer_seeding': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: each persona's access, what the subcontractor and consultant pages now list, and a replay
    that creates nothing. The caller rolls back."""
    params, _manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('Portal demo grants have not been prepared; verification never grants.')
    p = plan(env)
    personas = {}
    for key in ('client', 'subcontractor'):
        _user, member = one_membership(env, key)
        if member.level != 'reviewer' or member.date_to != END:
            raise UserError('The %s persona does not have reviewer access until %s.' % (key, END))
        personas[key] = member
    personas.update(consultant=p['consultant'], supplier=p['supplier'])
    personas = {key: {'project': member.project_id.name, 'role': member.role, 'level': member.level, 'until': str(member.date_to)}
                for key, member in personas.items()}
    if not p['sub_member']:
        raise UserError('The subcontractor persona has no access on the agreement project.')
    listed = supplier_orders(env, user=p['sub_user'], tool='subcontract')
    if not (p['agreements'].purchase_order_id & listed):
        raise UserError('The subcontractor portal would still list no subcontract.')
    Court = env['jakh.ball.in.court'].sudo()
    court = {kind: Court.search_count([('project_id', '=', p['crescent'].id), ('item_type', '=', kind), ('court', '=', 'engineer')])
             for kind in ('rfi', 'submittal')}
    ncrs = env['jakh.assurance.case'].sudo().search([('project_id', '=', p['crescent'].id), ('kind', '=', 'ncr'),
                                                     ('share_with_parties', '=', True)])
    court['ncr'] = len(ncrs.filtered(lambda case: case._jakh_court() == 'engineer'))
    if court['rfi'] < 2 or court['submittal'] < 1 or court['ncr'] < 1:
        raise UserError("The consultant's court is still incomplete: %s" % court)
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The portal demo grants replay must create nothing.')
    return {'stage': 'demo-portal-grants-verification', 'personas': personas, 'end_date': str(END),
            'subcontract_orders_listed': len(p['agreements'].purchase_order_id & listed), 'consultant_court': court,
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
