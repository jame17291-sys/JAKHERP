"""Receipt and installation portal decisions against actual synthetic stock movements."""
from odoo import Command, fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, HttpCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.safe_eval import safe_eval
from odoo.addons.jakh_operations.tests.test_material_lifecycle import TestMaterialLifecycle
from .common import PDF
from .construction_pdf import assert_construction_pdf


@tagged('post_install', '-at_install', 'jakh')
class TestExternalInspections(TestMaterialLifecycle, HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.module.module']._load_module_terms(['jakh_portal'], ['ar_001'], overwrite=True)
        firm = cls.env['res.partner'].create({'name': 'Synthetic inspecting engineer', 'is_company': True})
        cls.engineer = new_test_user(cls.env, login='inspection.external.engineer', groups='base.group_portal',
            context={'no_reset_password': True, 'mail_create_nolog': True}, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.engineer.partner_id.parent_id = firm
        cls.party = cls.env['jakh.project.party'].with_user(cls.manager).create({
            'project_id': cls.project.id, 'partner_id': firm.id, 'role': 'engineer'})
        cls.party.action_activate()
        cls.env['jakh.external.access'].with_user(cls.manager).create({'project_id': cls.project.id, 'party_id': cls.party.id,
            'contact_id': cls.engineer.partner_id.id, 'level': 'reviewer', 'send_invitation': False}).action_apply()
        cls.outsider = new_test_user(cls.env, login='inspection.external.other', groups='base.group_portal',
            context={'no_reset_password': True, 'mail_create_nolog': True})

    def _external_case(self, receipt=False, installation=False):
        case = self.env['jakh.assurance.case'].with_user(self.quality).create({
            'name': 'Receipt / installation consultant check', 'kind': 'inspection', 'project_id': self.project.id,
            'wbs_id': self.wbs.id, 'location_id': installation.location_id.id if installation else False,
            'due_date': fields.Date.today(), 'material_receipt_line_id': receipt.id if receipt else False,
            'material_installation_id': installation.id if installation else False,
            'description': '<p>Inspect the actual received or installed serial.</p>', 'resolution': '<p>Ready for consultant verification.</p>',
            'portal_inspection_party_id': self.party.id})
        file = self.env['ir.attachment'].create({'name': 'inspection-evidence.pdf', 'raw': PDF, 'mimetype': 'application/pdf',
                                                'res_model': case._name, 'res_id': case.id})
        case.portal_inspection_file_ids = [Command.set(file.ids)]
        case.action_submit(); case.action_start(); case.action_resolve(); case.action_request_portal_inspection()
        return case, file

    def _respond(self, case, decision, comment=''):
        return self.url_open('/my/jakh/inspections/%s/respond' % case.id,
            data={'csrf_token': self.csrf_token(), 'decision': decision, 'comment': comment}, allow_redirects=False)

    def _assert_inspection_menu(self, shortcut, case, link_field):
        menu = self.env.ref(f'jakh_operations.menu_{shortcut}').with_user(self.quality)
        action = menu.action.sudo()
        self.assertEqual(menu.parent_id, self.env.ref('jakh_assurance.menu_quality_control'))
        self.assertIn(menu.id, self.env['ir.ui.menu'].with_user(self.quality)._visible_menu_ids())
        self.assertEqual(action.res_model, case._name)
        self.assertEqual(safe_eval(action.context)['default_kind'], 'inspection')
        self.assertEqual(case.search([('id', '=', case.id), *safe_eval(action.domain)]), case)
        form_id = next(view_id for view_id, view_type in action.views if view_type == 'form')
        form = case.get_view(view_id=form_id, view_type='form')['arch']
        self.assertIn(f'name="{link_field}"', form)
        self.assertIn('name="action_request_portal_inspection"', form)
        self.assertIn('name="action_apply_portal_inspection"', form)

    def test_external_receipt_conditional_resubmission_final_release(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        case, file = self._external_case(receipt=incoming.move_line_ids[:1])
        self._assert_inspection_menu('mir', case, 'material_receipt_line_id')
        self.assertFalse(case.filtered_domain(safe_eval(self.env.ref('jakh_operations.action_wir').domain)))
        self.engineer.lang = 'en_US'  # Switch to Arabic for the same case below.
        self.authenticate(self.engineer.login, self.engineer.login)
        self.assertIn('Awaiting your decision', self.url_open('/my/jakh/inspections').text)
        page = self.url_open('/my/jakh/inspections/%s' % case.id)
        self.assertEqual(page.status_code, 200)
        self.assertIn(incoming.move_line_ids[:1].lot_id.name, page.text)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % file.id).status_code, 200)
        self.engineer.lang = 'ar_001'
        self.authenticate(self.engineer.login, self.engineer.login)
        arabic = self.url_open('/my/jakh/inspections/%s' % case.id)
        self.assertEqual(arabic.status_code, 200)
        self.assertIn('تسجيل القرار', arabic.text)
        self.assertIn('بانتظار قرارك', self.url_open('/my/jakh/inspections').text)
        self.assertIn('rtl', arabic.text)
        self.engineer.lang = 'en_US'
        self.authenticate(self.engineer.login, self.engineer.login)
        self._respond(case, 'conditional', '')
        self.assertFalse(case.portal_inspection_response_id)
        self._respond(case, 'conditional', 'Provide the missing test certificate and resubmit.')
        self.assertEqual(case.portal_inspection_response_id.decision, 'conditional')
        self.assertIn('Response recorded', self.url_open('/my/jakh/inspections').text)
        # Only the button that works is shown (docs/FAULTS.md, no. 26).
        self.assertFalse(case.portal_inspection_final)
        self.assertTrue(case.portal_inspection_resubmit)
        with self.assertRaises(UserError):
            case.action_apply_portal_inspection()
        action = case.action_resubmit_portal_inspection()
        case.invalidate_recordset(['portal_inspection_resubmit'])
        self.assertFalse(case.portal_inspection_resubmit)
        follow = self.env['jakh.assurance.case'].with_user(self.quality).browse(action['res_id'])
        self.assertEqual(follow.portal_inspection_previous_id, case)
        self.assertFalse(follow.portal_inspection_file_ids)
        follow_file = file.copy({'res_id': follow.id})
        file_token = follow_file.generate_access_token()[0]
        follow.write({'portal_inspection_file_ids': [Command.set(follow_file.ids)], 'resolution': '<p>Test certificate added.</p>'})
        follow.action_submit(); follow.action_start(); follow.action_resolve(); follow.action_request_portal_inspection()
        self._respond(follow, 'approved', 'Certificate verified.')
        follow.action_apply_portal_inspection()
        self.assertEqual((follow.material_result, follow.state), ('accepted', 'closed'))
        release.inspection_id = follow
        release.with_user(self.manager).action_release()
        self.assertEqual(release.state, 'released')
        self.authenticate(self.outsider.login, self.outsider.login)
        self.assertEqual(self.url_open('/my/jakh/inspections/%s' % follow.id).status_code, 404)
        self.assertEqual(self.url_open('/my/jakh/files/%s' % follow_file.id).status_code, 404)
        self.assertNotEqual(self.url_open('/web/content/%s?access_token=%s' % (follow_file.id, file_token)).status_code, 200)

    def test_external_installation_rejection_retains_item_and_history(self):
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        release.with_user(self.manager).action_release()
        issue = self._issue(demand); issue._action_done()
        item = self._installation(plan, issue, release)
        item.action_install()
        case, file = self._external_case(installation=item)
        self._assert_inspection_menu('wir', case, 'material_installation_id')
        self.assertFalse(case.filtered_domain(safe_eval(self.env.ref('jakh_operations.action_mir').domain)))
        self.authenticate(self.engineer.login, self.engineer.login)
        self.assertEqual(self.url_open('/my/jakh/inspections/%s' % case.id).status_code, 200)
        self._respond(case, 'rejected', 'Sealant joint is outside the approved tolerance.')
        self.assertFalse(case.portal_inspection_response_id.recorded_in_view_as, 'the Engineer signed in themselves')
        case.action_apply_portal_inspection()
        ncr = self.env['jakh.assurance.case'].with_user(self.quality).create({
            'name': 'Sealant rejection correction', 'kind': 'ncr', 'project_id': self.project.id,
            'wbs_id': self.wbs.id, 'location_id': self.location.id, 'due_date': fields.Date.today(),
            'description': '<p>Repair the rejected sealant.</p>'})
        item.ncr_id = ncr
        item.inspection_id = case
        item.with_user(self.manager).action_record_inspection()
        self.assertEqual(item.state, 'rejected')
        self.assertEqual(len(item.decision_ids), 1)
        self.assertEqual(item.decision_ids.result, 'rejected')
        self.assertEqual(issue.state, 'done', 'consultant response does not reverse posted stock movements')

    def test_mir_pdf_groups_distinct_receipts_without_releasing_stock(self):
        self.product.tracking = 'serial'
        plan = self._approve(self._plan())
        _demand, incoming, releases = self._receipt(plan)
        lines = incoming.move_line_ids[:2]
        companion = releases.filtered(lambda release: release.receipt_line_id == lines[1]).inspection_id
        case = self.env['jakh.assurance.case'].with_user(self.quality).create({
            'name': 'MIR-0009', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'due_date': fields.Date.today(), 'description': '<p>Check the delivery.</p>',
            'material_receipt_line_id': lines[0].id, 'mir_companion_ids': [Command.set(companion.ids)],
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            case.mir_companion_ids = [Command.set(case.ids)]
        self.assertEqual(case._mir_pdf_receipt()['held'], 1)
        assert_construction_pdf(self, case, 'mir', self.quality, 'Material Inspection Request',
                                'طلب فحص مواد', lines[1].lot_id.name, reference='MIR-0009')
        self.assertFalse(releases.filtered(lambda release: release.state == 'released'))

    def test_wir_pdf_uses_general_work_checklist_and_engineer_decision(self):
        case = self.env['jakh.assurance.case'].with_user(self.quality).create({
            'name': 'Level 12 pre-pour inspection', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'location_id': self.location.id, 'due_date': fields.Date.today(), 'work_request': True,
            'description': '<p>Inspect the slab reinforcement.</p>', 'resolution': '<p>Checked before concrete pour.</p>',
            'inspection_activity': 'Pre-pour reinforcement', 'inspection_appointment': fields.Datetime.now(),
            'inspection_itp_id': self.revisions['itp'].id, 'inspection_drawing_ids': [Command.set(self.revisions['drawing'].ids)],
            'portal_inspection_party_id': self.party.id, 'inspection_checkpoint_ids': [Command.create({
                'criterion': 'Concrete cover at least 25 mm', 'measured': '27 mm', 'result': 'pass', 'hold_point': True,
            })],
        })
        self.assertEqual(case._inspection_request_number('wir'), f'WIR-{case.id}')
        case.name = 'WIR-0012-R1'
        evidence = self.env['ir.attachment'].create({
            'name': 'reinforcement.pdf', 'raw': PDF, 'mimetype': 'application/pdf',
            'res_model': case._name, 'res_id': case.id,
        })
        case.portal_inspection_file_ids = [Command.set(evidence.ids)]
        case.action_submit()
        case.action_start()
        case.action_resolve()
        case.action_request_portal_inspection()
        self._assert_inspection_menu('wir', case, 'inspection_activity')
        self.authenticate(self.engineer.login, self.engineer.login)
        self.assertIn('Concrete cover at least 25 mm', self.url_open('/my/jakh/inspections/%s' % case.id).text)
        self._respond(case, 'approved', 'Ready for concrete pour.')
        case.action_apply_portal_inspection()
        self.assertEqual(case.state, 'closed')
        self.assertFalse(case.material_result)
        assert_construction_pdf(self, case, 'wir', self.quality, 'Work Inspection Request',
                                'طلب فحص أعمال', 'Concrete cover at least 25 mm', reference='WIR-0012-R1')

    def test_a_hold_point_stops_an_inspection_without_a_consultant(self):
        """Full test, no. 131: it closed with a hold point still pending when no portal was used."""
        case = self.env['jakh.assurance.case'].with_user(self.quality).create({
            'name': 'WIR-0014', 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'location_id': self.location.id,
            'due_date': fields.Date.today(), 'work_request': True, 'inspection_activity': 'Blockwork', 'resolution': '<p>Seen.</p>',
            'description': '<p>Blockwork of the lobby.</p>', 'inspection_appointment': fields.Datetime.now(),
            'inspection_itp_id': self.revisions['itp'].id,
            'inspection_checkpoint_ids': [Command.create({'criterion': 'Wall ties fixed', 'hold_point': True}),
                                          Command.create({'criterion': 'Joints clean'})]})
        self.env['ir.attachment'].create({'name': 'lobby.pdf', 'raw': PDF, 'mimetype': 'application/pdf',
                                          'res_model': case._name, 'res_id': case.id})
        case.action_submit()
        case.action_start()
        hold = case.inspection_checkpoint_ids.filtered('hold_point')
        for result in ('pending', 'fail', 'na'):
            hold.result = result
            with self.subTest(result), self.assertRaisesRegex(UserError, 'Wall ties fixed'), self.env.cr.savepoint():
                case.action_resolve()
        hold.result = 'pass'
        case.action_resolve()
        hold.result = 'fail'  # found bad afterwards: it is open to change until the inspection closes
        with self.assertRaisesRegex(UserError, 'Wall ties fixed'), self.env.cr.savepoint():
            case.action_close()
        hold.result = 'pass'
        case.action_close()
        self.assertEqual(case.state, 'closed')

    def test_work_inspection_is_written_and_submitted_on_the_screen(self):
        engineer = new_test_user(self.env, login='inspection.site.engineer', groups='jakh_core.group_technical',
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.project.sudo().message_subscribe(partner_ids=engineer.partner_id.ids)
        action = self.env.ref('jakh_operations.action_wir')
        Case = self.env['jakh.assurance.case'].with_user(engineer).with_context(**safe_eval(action.context))
        with Form(Case, view='jakh_operations.wir_form') as form:
            form.name = 'WIR-0013'
            form.project_id = self.project
            form.wbs_id = self.wbs
            form.location_id = self.location
            form.due_date = fields.Date.today()
            form.inspection_activity = 'Slab reinforcement'
            form.inspection_itp_id = self.revisions['itp']
            form.inspection_appointment = fields.Datetime.now()
            form.description = '<p>Ready for inspection.</p>'
            with form.inspection_checkpoint_ids.new() as line:
                line.criterion = 'Concrete cover'
        case = form.record
        case.action_submit()
        self.assertEqual((case.state, case.location_id), ('submitted', self.location))

    def test_view_as_inspection_decision_is_marked_in_the_audit(self):
        """A decision recorded while an administrator views as the demonstration Engineer is never presented
        as the party's own answer (as for RFI, submittal and NCR answers)."""
        plan = self._approve(self._plan())
        demand, incoming, release = self._receipt(plan)
        case, file = self._external_case(receipt=incoming.move_line_ids[:1])
        self.authenticate(self.engineer.login, self.engineer.login,
                          session_extra={'jakh_view_as': {'origin_uid': self.manager.id, 'demo_uid': self.engineer.id}})
        from lxml import html
        page = html.fromstring(self.url_open('/my/jakh/inspections/%s' % case.id).text)
        self.assertEqual(page.xpath('string(//h3/following-sibling::p[1])').strip(), self.project.name,
                         'a receipt inspection without a location shows no dangling separator')
        self._respond(case, 'approved', 'Checked during a demonstration.')
        response = case.portal_inspection_response_id
        self.assertEqual((response.decision, response.user_id, response.recorded_in_view_as), ('approved', self.engineer, True))
