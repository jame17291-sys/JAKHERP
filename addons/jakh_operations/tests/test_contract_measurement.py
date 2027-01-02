"""Contract measurement methods (1 November 2026, plan M2; critique 49). Fresh synthetic database only: each method
proposes its cumulative quantity on a certificate (milestones achieved, months elapsed or the physical progress of the
lines a schedule measures, accepted progress, actual cost plus markup without allocated overhead, rounded down); a
proposal never passes the contract quantity and says when the item needs a variation, until approved variations cover
it, without amounts or markups; the QS can still change it within the existing checks; milestones are set in Finance
configuration, confirmed with evidence that is then locked, certified only when a certificate bills them, and not
reopened while a submitted certificate waits; mobilisation above the contract's cap warns before completion, with its
figures for financial users only."""
from datetime import date
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.models.contract_measurement import months_elapsed


@tagged('post_install', '-at_install', 'jakh')
class TestContractMeasurement(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        user = lambda login, groups: new_test_user(cls.env, login='qa.measure.' + login, groups=groups, context=context)
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.qs = user('qs', 'jakh_core.group_commercial')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.income = cls.env['account.account'].create({'name': 'QA measured revenue', 'code': 'QMS901', 'account_type': 'income',
                                                        'company_ids': [Command.set(cls.company.ids)]})
        cls.journal = cls.env['account.journal'].create({'name': 'QA measured sales', 'code': 'QMSJ', 'type': 'sale',
                                                         'company_id': cls.company.id, 'default_account_id': cls.income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'QA measured client'})
        cls.unit = cls.env.ref('uom.product_uom_unit')
        cls.project = cls._project('QA measured tower')

    @classmethod
    def _project(cls, name):
        project = cls.env['project.project'].with_user(cls.director).create({
            'name': name, 'company_id': cls.company.id, 'privacy_visibility': 'employees', 'user_id': cls.pm.id})
        project.message_subscribe(partner_ids=(cls.engineer | cls.pm | cls.qs | cls.finance).partner_id.ids)
        return project

    def _wbs(self, code, budget=100000, project=None, **values):
        wbs = self.env['jakh.wbs'].with_user(self.director).create({'name': 'QA ' + code, 'code': code, 'project_id': (project or self.project).id,
                                                                   'budget_amount': budget, **values})
        wbs.action_release()
        return wbs

    def _contract(self, lines, project=None, **values):
        return self.env['jakh.project.contract'].with_user(self.director).create({
            'name': 'QA measured contract', 'project_id': (project or self.project).id, 'partner_id': self.customer.id,
            'journal_id': self.journal.id, 'income_account_id': self.income.id, **values,
            'line_ids': [Command.create({'uom_id': self.unit.id, **line}) for line in lines]})

    def _certificate(self, contract, day, user=None):
        certificate = self.env['jakh.payment.certificate'].with_user(user or self.qs).create({
            'name': 'QA certificate %s' % day, 'contract_id': contract.id, 'date': day})
        certificate.action_prepare_lines()
        return certificate

    def _approve(self, certificate):
        certificate.with_user(self.qs).action_submit()
        certificate.with_user(self.finance).action_approve()
        self.assertEqual(certificate.state, 'approved')

    def _fact(self, wbs, amount, key, day, contract_line=None, **values):
        return self.env['jakh.project.control.entry'].with_user(self.director)._record(
            name='QA cost ' + key, company=self.company, project=wbs.project_id, wbs=wbs, entry_type='actual_cost', amount=amount,
            source_model=wbs._name, source_id=wbs.id, source_key='qa-measure:' + key, entry_date=day,
            contract=contract_line.contract_id if contract_line else False, contract_line=contract_line or False, **values)

    def _progress(self, wbs, percent, day):
        status = self.env['jakh.project.schedule.progress'].with_user(self.director).create({
            'project_id': wbs.project_id.id, 'wbs_id': wbs.id, 'source_system': 'verified', 'external_id': 'qa-measure-%s-%s' % (wbs.id, day),
            'source_reference': 'QA site measurement', 'planned_value': 0, 'earned_value': 0, 'progress_percent': percent, 'as_of_date': day})
        status.action_submit()
        status.action_accept()
        return status

    def _confirm(self, milestone, day):
        """The project manager records the day and evidence of a milestone, and the QS confirms it achieved."""
        milestone.with_user(self.pm).write({'achieved_on': day, 'evidence_note': 'QA site photographs'})
        attachment = self.env['ir.attachment'].with_user(self.pm).create({'name': 'QA photo.jpg', 'raw': b'synthetic',
                                                                          'res_model': milestone._name, 'res_id': milestone.id})
        milestone.with_user(self.pm).write({'evidence_ids': [Command.set(attachment.ids)]})
        milestone.with_user(self.qs).action_confirm_achieved()

    def test_lump_sum_proposes_the_milestones_achieved(self):
        wbs = self._wbs('QA-LS')
        contract = self._contract([{'code': 'LS', 'name': 'Site establishment', 'wbs_id': wbs.id, 'quantity': 1, 'unit_price': 50000,
                                    'measurement_method': 'lump_sum'}])
        line = contract.line_ids
        Milestone = self.env['jakh.contract.line.milestone']
        # Milestones are set in Finance configuration, by the QS, Finance or a Director; they total 100% of the item.
        with self.assertRaises(AccessError), self.cr.savepoint():
            Milestone.with_user(self.engineer).create({'contract_line_id': line.id, 'name': 'QA engineer', 'percent': 10})
        first, second = Milestone.with_user(self.qs).create([
            {'contract_line_id': line.id, 'name': 'Cabins installed', 'percent': 30, 'sequence': 1},
            {'contract_line_id': line.id, 'name': 'Utilities connected', 'percent': 50, 'sequence': 2}])
        with self.assertRaisesRegex(ValidationError, ('مجموع معالمه الرئيسية 100' if self.env.lang == 'ar_001' else 'total 100')), self.cr.savepoint():
            contract.action_activate()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Milestone.with_user(self.qs).create({'contract_line_id': line.id, 'name': 'Too much', 'percent': 30})
        third = Milestone.with_user(self.qs).create({'contract_line_id': line.id, 'name': 'Hoarding complete', 'percent': 20, 'sequence': 3})
        self.assertEqual(line.milestone_percent, 100)
        contract.action_activate()
        # Once Finance approved the contract, its milestones are fixed.
        with self.assertRaises(UserError), self.cr.savepoint():
            first.with_user(self.qs).write({'percent': 40})
        with self.assertRaises(UserError), self.cr.savepoint():
            Milestone.with_user(self.qs).create({'contract_line_id': line.id, 'name': 'Late', 'percent': 1})
        # The project manager confirms one achieved, on its day and with its evidence.
        first.with_user(self.pm).write({'achieved_on': date(2026, 10, 10)})
        with self.assertRaisesRegex(UserError, ('يثبت تحقق المعلم' if self.env.lang == 'ar_001' else 'evidence')), self.cr.savepoint():
            first.with_user(self.pm).action_confirm_achieved()
        # A file of another record is not locked with the milestone, so it cannot be its evidence.
        letter = self.env['ir.attachment'].with_user(self.director).create({'name': 'QA project letter.pdf', 'raw': b'synthetic',
                                                                            'res_model': self.project._name, 'res_id': self.project.id})
        first.with_user(self.pm).write({'evidence_ids': [Command.set(letter.ids)]})
        with self.assertRaisesRegex(UserError, ('بالمعلم الرئيسي نفسه' if self.env.lang == 'ar_001' else 'milestone itself')), self.cr.savepoint():
            first.with_user(self.pm).action_confirm_achieved()
        # A file uploaded before it was linked to anything becomes the milestone's own when it is confirmed.
        evidence = self.env['ir.attachment'].with_user(self.pm).create({'name': 'QA cabins handover.pdf', 'raw': b'synthetic'})
        first.with_user(self.pm).write({'evidence_ids': [Command.set(evidence.ids)]})
        with self.assertRaises(AccessError), self.cr.savepoint():
            first.with_user(self.engineer).action_confirm_achieved()
        with self.assertRaises(AccessError), self.cr.savepoint():
            first.with_user(self.pm).write({'state': 'achieved'})
        first.with_user(self.pm).action_confirm_achieved()
        self.assertEqual((first.state, first.achieved_by, evidence.res_model, evidence.res_id), ('achieved', self.pm, first._name, first.id))
        with self.assertRaises(UserError), self.cr.savepoint():
            first.with_user(self.pm).write({'achieved_on': date(2026, 10, 11)})
        # The certificate proposes the share achieved by its date; the QS can still change it, but not the proposal.
        certificate = self._certificate(contract, date(2026, 10, 31))
        row = certificate.line_ids
        self.assertEqual((row.measurement_method, row.proposed_quantity, row.cumulative_quantity, row.needs_variation),
                         ('lump_sum', 0.3, 0.3, False))
        self.assertEqual(row.proposal_basis, (
            'تحقق 1 من 3 من المعالم الرئيسية: 30% من البند.'
            if self.env.lang == 'ar_001' else
            '1 of 3 milestones achieved: 30% of the item.'))
        row.with_user(self.qs).write({'cumulative_quantity': 0.35})
        with self.assertRaises(AccessError), self.cr.savepoint():
            row.with_user(self.qs).write({'proposed_quantity': 1})
        certificate.with_user(self.qs).action_propose_quantities()
        self.assertEqual(row.cumulative_quantity, 0.3)
        # Confirmed evidence is locked: its files cannot be deleted or replaced, by the project manager or anyone.
        with self.assertRaises(ValidationError), self.cr.savepoint():
            evidence.with_user(self.pm).unlink()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            evidence.with_user(self.pm).write({'raw': b'replaced'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['ir.attachment'].with_user(self.pm).create({'name': 'QA late photo.jpg', 'raw': b'synthetic',
                                                                 'res_model': first._name, 'res_id': first.id})
        # While the certificate that bills it waits for approval, the milestone cannot be reopened.
        certificate.with_user(self.qs).action_submit()
        with self.assertRaisesRegex(UserError, (
            'أعد المستخلص للتصحيح'
            if self.env.lang == 'ar_001' else
            'return the certificate for correction')), self.cr.savepoint():
            first.with_user(self.pm).action_reopen()
        # A milestone confirmed after the certificate was prepared is not billed by it, so its approval leaves it achieved.
        self._confirm(second, date(2026, 10, 20))
        certificate.with_user(self.finance).action_approve()
        self.assertEqual(certificate.state, 'approved')
        self.assertEqual((first.state, first.certified_on, first.certificate_id), ('certified', date(2026, 10, 31), certificate))
        self.assertEqual((second.state, second.certificate_id, third.state), ('achieved', self.env['jakh.payment.certificate'], 'planned'))
        with self.assertRaises(UserError), self.cr.savepoint():
            first.with_user(self.pm).action_reopen()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            evidence.with_user(self.pm).unlink()
        events = self.env['jakh.audit.event'].search([('resource_model', '=', first._name), ('resource_id', '=', first.id)])
        self.assertEqual(set(events.mapped('operation')), {'contract_milestone.achieved', 'contract_milestone.certified'})
        # A confirmation can be undone until a certificate certifies it, and its evidence corrected again.
        self._confirm(third, date(2026, 10, 25))
        third.with_user(self.pm).action_reopen()
        self.assertEqual((third.state, third.achieved_by), ('planned', self.env['res.users']))
        # R44: evidence files are kept (attachments are deleted by the ERP administrator only); a correction is a
        # new upload.
        with self.assertRaises(AccessError), self.cr.savepoint():
            third.evidence_ids.with_user(self.pm).unlink()
        self.assertTrue(third.evidence_ids)
        # The next certificate proposes what was achieved; where the QS certifies less (the Engineer has not accepted
        # its evidence), the milestone it leaves out stays achieved.
        later = self._certificate(contract, date(2026, 11, 1))
        self.assertEqual((later.line_ids.cumulative_quantity, later.line_ids.proposal_basis),
                         (0.8, (
            'تحقق 2 من 3 من المعالم الرئيسية: 80% من البند.'
            if self.env.lang == 'ar_001' else
            '2 of 3 milestones achieved: 80% of the item.')))
        later.line_ids.with_user(self.qs).write({'cumulative_quantity': 0.3})
        self._approve(later)
        self.assertEqual((second.state, second.certificate_id), ('achieved', self.env['jakh.payment.certificate']))
        last = self._certificate(contract, date(2026, 11, 1))
        self.assertEqual(last.line_ids.cumulative_quantity, 0.8)
        self._approve(last)
        self.assertEqual((second.state, second.certified_on, second.certificate_id, third.state),
                         ('certified', date(2026, 11, 1), last, 'planned'))
        # Milestones of a contract still in Finance configuration go with their evidence.
        draft = self._contract([{'code': 'LS2', 'name': 'Second establishment', 'wbs_id': wbs.id, 'quantity': 1, 'unit_price': 100,
                                 'measurement_method': 'lump_sum'}])
        planned = Milestone.with_user(self.qs).create({'contract_line_id': draft.line_ids.id, 'name': 'QA planned', 'percent': 100})
        photo = self.env['ir.attachment'].with_user(self.qs).create({'name': 'QA plan.jpg', 'raw': b'synthetic',
                                                                     'res_model': planned._name, 'res_id': planned.id})
        planned.with_user(self.qs).unlink()
        self.assertFalse(photo.exists())

    def test_time_related_follows_months_elapsed_or_progress_and_stops_at_its_duration(self):
        self.assertEqual(months_elapsed(date(2026, 1, 1), date(2026, 3, 31)), 3)
        self.assertAlmostEqual(months_elapsed(date(2026, 1, 15), date(2026, 3, 31)), 2 + 17 / 31)
        self.assertEqual(months_elapsed(date(2026, 4, 1), date(2026, 3, 31)), 0)
        wbs = self._wbs('QA-TR')
        contract = self._contract([{'code': 'TR', 'name': 'Site staff', 'wbs_id': wbs.id, 'quantity': 12, 'unit_price': 10000,
                                    'measurement_method': 'time_related', 'duration_months': 12}])
        with self.assertRaisesRegex(ValidationError, ('تاريخ بدايته' if self.env.lang == 'ar_001' else 'start date')), self.cr.savepoint():
            contract.action_activate()
        contract.line_ids.write({'start_date': date(2025, 8, 1)})
        contract.action_activate()
        first = self._certificate(contract, date(2026, 1, 31))
        self.assertEqual((first.line_ids.cumulative_quantity, first.line_ids.proposal_basis, first.line_ids.needs_variation),
                         (6, ('6 من 12 شهراً.' if self.env.lang == 'ar_001' else '6 of 12 months.'), False))
        self.assertFalse(first.variation_warning)
        self._approve(first)
        # Past its duration it stops at the contract quantity: an extension of time is certified through a variation.
        later = self._certificate(contract, date(2026, 10, 31))
        row = later.line_ids
        self.assertEqual((row.cumulative_quantity, row.needs_variation, later.variation_warning), (12, True, 'TR'))
        self.assertIn(('15 من 12 شهراً.' if self.env.lang == 'ar_001' else '15 of 12 months.'), row.proposal_basis)
        self.assertIn(('عبر أمر تغيير' if self.env.lang == 'ar_001' else 'through a variation'), row.proposal_basis)
        self._approve(later)
        self.assertTrue(later.message_ids.filtered(lambda message: (
            'البنود التي تحتاج إلى أمر تغيير لإدراج المزيد في المستخلص: TR.'
            if self.env.lang == 'ar_001' else
            'Items that need a variation to certify more: TR.') in message.body))
        # Once an approved owner variation on the item covers the extension, it no longer asks for one: three months
        # past its duration at 10,000 a month, the variation certified through its own line.
        def extend(months, day):
            extension = self.env['jakh.project.variation'].with_user(self.director).create({
                'name': 'QA extension of time', 'variation_type': 'owner', 'project_id': self.project.id, 'wbs_id': wbs.id,
                'contract_id': contract.id, 'contract_line_id': contract.line_ids.id, 'quantity': months, 'unit_price': 10000,
                'uom_id': self.unit.id, 'date': day, 'description': 'QA months of site staff.'})
            extension.action_submit()
            extension.with_user(self.qs).action_price()
            extension.with_user(self.finance).action_approve()

        extend(2, date(2026, 10, 15))
        short = self._certificate(contract, date(2026, 10, 31))
        self.assertTrue(short.line_ids.needs_variation, 'two months do not cover three')
        extend(1, date(2026, 10, 20))
        short.with_user(self.qs).action_propose_quantities()
        self.assertEqual((short.line_ids.cumulative_quantity, short.line_ids.needs_variation, short.variation_warning), (12, False, False))
        self.assertIn((
            'تغطي أوامر التغيير المعتمدة التمديد'
            if self.env.lang == 'ar_001' else
            'approved variations cover the extension'), short.line_ids.proposal_basis)
        # Where the contract says so, time-related items follow the project's physical progress instead, measured on
        # the lines a schedule measures: not the item's own line, nor a preliminaries line.
        project = self._project('QA measured progress')
        staff = self._wbs('QA-TP', budget=1000, project=project)
        works = self._wbs('QA-TW', budget=3000, project=project)
        self._wbs('QA-TE', budget=500, project=project, jakh_is_prelims=True, prelims_charge_type='fixed')
        by_progress = self._contract([{'code': 'TP', 'name': 'Site staff by progress', 'wbs_id': staff.id, 'quantity': 12, 'unit_price': 1000,
                                       'measurement_method': 'time_related'},
                                      {'code': 'TW', 'name': 'Frame', 'wbs_id': works.id, 'quantity': 10, 'unit_price': 300}],
                                     project=project, time_related_basis='progress')
        by_progress.action_activate()
        waiting = self._certificate(by_progress, date(2026, 10, 31))
        row = waiting.line_ids.filtered(lambda line: line.contract_line_id.code == 'TP')
        self.assertEqual(row.cumulative_quantity, 0)
        self.assertIn((
            'لا توجد نسبة إنجاز فعلي كاملة'
            if self.env.lang == 'ar_001' else
            'no complete physical progress'), row.proposal_basis)
        self._progress(works, 40, date(2026, 10, 15))
        waiting.with_user(self.qs).action_propose_quantities()
        self.assertEqual((row.cumulative_quantity, row.proposal_basis), (4.8, (
            'نسبة الإنجاز الفعلي للمشروع: 40%.'
            if self.env.lang == 'ar_001' else
            'Physical progress of the project: 40%.')))
        # The dashboard's measure still waits for every budgeted line.
        self.assertIsNone(self.env['jakh.construction.control'].sudo()._summaries(project, date(2026, 10, 31))[project.id]['physical_percent'])

    def test_percent_complete_follows_the_accepted_progress_of_its_wbs_line(self):
        wbs = self._wbs('QA-PC')
        contract = self._contract([{'code': 'PC', 'name': 'Temporary works', 'wbs_id': wbs.id, 'quantity': 5, 'unit_price': 2000,
                                    'measurement_method': 'percent_complete'},
                                   {'code': 'RM', 'name': 'Measured work', 'wbs_id': self._wbs('QA-RM').id, 'quantity': 10, 'unit_price': 100}])
        contract.action_activate()
        self._progress(wbs, 60, date(2026, 10, 15))
        self._progress(wbs, 90, date(2026, 11, 1))
        certificate = self._certificate(contract, date(2026, 10, 31))
        rows = {row.contract_line_id.code: row for row in certificate.line_ids}
        self.assertEqual((rows['PC'].cumulative_quantity, rows['PC'].proposal_basis), (3, (
            'نسبة الإنجاز المقبولة لبند هيكل تجزئة العمل الخاص به: 60%.'
            if self.env.lang == 'ar_001' else
            'Accepted progress of its WBS line: 60%.')))
        # A remeasured item is the QS's: nothing is proposed, and proposing again keeps what was entered.
        self.assertEqual((rows['RM'].measurement_method, rows['RM'].cumulative_quantity, rows['RM'].proposal_basis), ('remeasured', 0, False))
        rows['RM'].with_user(self.qs).write({'cumulative_quantity': 4})
        certificate.with_user(self.qs).action_propose_quantities()
        self.assertEqual((rows['RM'].cumulative_quantity, rows['PC'].cumulative_quantity), (4, 3))
        # The QS certifies more than the progress shows; the next proposal never goes below it.
        rows['PC'].with_user(self.qs).write({'cumulative_quantity': 4})
        self._approve(certificate)
        lower = self._certificate(contract, date(2026, 10, 31))
        row = lower.line_ids.filtered(lambda line: line.contract_line_id.code == 'PC')
        self.assertEqual(row.cumulative_quantity, 4)
        self.assertIn((
            'أقل مما أُدرج في المستخلصات السابقة'
            if self.env.lang == 'ar_001' else
            'Below what was certified before'), row.proposal_basis)
        lower.with_user(self.qs).write({'date': date(2026, 11, 1)})
        lower.with_user(self.qs).action_propose_quantities()
        self.assertEqual((row.cumulative_quantity, row.proposal_basis), (4.5, (
            'نسبة الإنجاز المقبولة لبند هيكل تجزئة العمل الخاص به: 90%.'
            if self.env.lang == 'ar_001' else
            'Accepted progress of its WBS line: 90%.')))

    def test_reimbursable_proposes_cost_plus_markup_up_to_the_item_value(self):
        wbs = self._wbs('QA-RB')
        contract = self._contract([{'code': 'RB', 'name': 'Reimbursable temporary services', 'wbs_id': wbs.id, 'quantity': 1,
                                    'unit_price': 10000, 'measurement_method': 'reimbursable', 'reimbursable_markup_percent': 10}])
        contract.action_activate()
        line = contract.line_ids
        self._fact(wbs, 3000, 'rb-1', date(2026, 9, 10), contract_line=line)
        # The item is alone on its WBS line: cost there that names no item is its cost too.
        self._fact(wbs, 2000, 'rb-2', date(2026, 9, 20))
        self._fact(wbs, 700, 'rb-later', date(2026, 10, 5))
        # Head-office overhead allocated to the line is never billed to the client.
        self._fact(wbs, 50000, 'rb-overhead', date(2026, 9, 25), cost_type='overhead')
        # A contract still in Finance configuration with an item on the same line does not change what this one bills.
        self._contract([{'code': 'RX', 'name': 'Draft item on the same line', 'wbs_id': wbs.id, 'quantity': 1, 'unit_price': 100}])
        # A site engineer prepares the certificate without reading what it is worth, nor its markup.
        certificate = self._certificate(contract, date(2026, 9, 30), user=self.engineer)
        row = certificate.line_ids
        self.assertEqual((row.cumulative_quantity, row.needs_variation), (0.55, False))
        self.assertEqual(row.with_user(self.engineer).proposal_basis, (
            'التكلفة الفعلية حتى تاريخه مضافاً إليها هامشها، مقسومة على سعر البند.'
            if self.env.lang == 'ar_001' else
            "Actual cost to date with its markup, over the item's rate."))
        self.assertEqual(row.with_user(self.qs).proposed_value, 5500)
        self.assertNotIn('proposed_value', row.with_user(self.engineer).fields_get())
        self._approve(certificate)
        # Cost and markup past the item's value: the proposal stops at the contract quantity and asks for a variation,
        # without saying by how much.
        self._fact(wbs, 6000, 'rb-3', date(2026, 10, 20))
        later = self._certificate(contract, date(2026, 10, 31))
        row = later.line_ids
        self.assertEqual((row.cumulative_quantity, row.needs_variation, later.variation_warning), (1, True, 'RB'))
        self.assertEqual(row.sudo().proposed_value, 12870)
        self.assertIn((
            'يحتاج إدراج المزيد في المستخلص إلى أمر تغيير'
            if self.env.lang == 'ar_001' else
            'needs a variation'), row.proposal_basis)
        self.assertNotIn('%', row.proposal_basis)
        # More than the contract quantity is refused when it is sent (January 2027), not only when it is approved.
        row.with_user(self.qs).write({'cumulative_quantity': 1.2})
        with self.assertRaises(UserError), self.cr.savepoint():
            later.with_user(self.qs).action_submit()
        self.assertEqual(later.state, 'draft')
        # The approval keeps its own check, for a certificate that was sent before.
        with patch.object(type(later), '_jakh_check_measured_quantities'):
            later.with_user(self.qs).action_submit()
        with self.assertRaises(UserError), self.cr.savepoint():
            later.with_user(self.finance).action_approve()
        # A quantity holds six decimals: it is rounded down, so the client is never billed above cost plus markup.
        lump = self._wbs('QA-RD', budget=3000000)
        sum_contract = self._contract([{'code': 'RD', 'name': 'Reimbursable provisional sum', 'wbs_id': lump.id, 'quantity': 1,
                                        'unit_price': 2000000, 'measurement_method': 'reimbursable'}])
        sum_contract.action_activate()
        self._fact(lump, 1234567.89, 'rd-1', date(2026, 10, 10), contract_line=sum_contract.line_ids)
        rounded = self._certificate(sum_contract, date(2026, 10, 31)).line_ids
        self.assertEqual((rounded.cumulative_quantity, rounded.sudo().proposed_value), (0.617283, 1234567.89))
        self.assertLessEqual(rounded.cumulative_quantity * 2000000, 1234567.89)

    def test_activation_checks_and_terms_fixed_once_active(self):
        wbs = self._wbs('QA-AC')
        Milestone = self.env['jakh.contract.line.milestone'].with_user(self.qs)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self._contract([{'code': 'NG', 'name': 'Negative markup', 'wbs_id': wbs.id, 'quantity': 1, 'unit_price': 10,
                             'measurement_method': 'reimbursable', 'reimbursable_markup_percent': -5}])
        contract = self._contract([{'code': 'RB0', 'name': 'Reimbursable without rate', 'wbs_id': wbs.id, 'quantity': 1, 'unit_price': 0,
                                    'measurement_method': 'reimbursable'}])
        with self.assertRaisesRegex(ValidationError, ('يحتاج إلى سعر' if self.env.lang == 'ar_001' else 'needs a rate')), self.cr.savepoint():
            contract.action_activate()
        line = contract.line_ids
        line.write({'unit_price': 100, 'measurement_method': 'remeasured'})
        Milestone.create({'contract_line_id': line.id, 'name': 'Orphan', 'percent': 100})
        with self.assertRaisesRegex(ValidationError, ('معالم رئيسية' if self.env.lang == 'ar_001' else 'has milestones')), self.cr.savepoint():
            contract.action_activate()
        line.milestone_ids.with_user(self.qs).unlink()
        contract.write({'mobilisation_cap_percent': 15})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            contract.write({'mobilisation_cap_percent': 120})
        contract.action_activate()
        with self.assertRaises(UserError), self.cr.savepoint():
            line.with_user(self.qs).write({'measurement_method': 'reimbursable'})
        with self.assertRaises(UserError), self.cr.savepoint():
            contract.with_user(self.qs).write({'mobilisation_cap_percent': 50})
        # Existing lines and certificates of remeasured items are unchanged: nothing is proposed.
        certificate = self._certificate(contract, date(2026, 10, 31))
        self.assertEqual((certificate.line_ids.cumulative_quantity, certificate.line_ids.proposed_quantity), (0, 0))

    def test_mobilisation_above_the_cap_warns_before_completion(self):
        mobilisation = self._wbs('QA-MOB', budget=20000, jakh_is_prelims=True, prelims_heading='mobilisation', prelims_charge_type='fixed')
        works = self._wbs('QA-WRK')
        contract = self._contract([{'code': 'M1', 'name': 'Mobilisation', 'wbs_id': mobilisation.id, 'quantity': 1, 'unit_price': 20000},
                                   {'code': 'W1', 'name': 'Works', 'wbs_id': works.id, 'quantity': 10, 'unit_price': 10000}],
                                  mobilisation_cap_percent=10)
        lines = {line.code: line for line in contract.line_ids}
        self.assertEqual((lines['M1'].is_mobilisation, lines['M1'].prelims_charge_type, lines['W1'].is_mobilisation), (True, 'fixed', False))
        contract.action_activate()
        certificate = self._certificate(contract, date(2026, 10, 31))
        rows = {row.contract_line_id.code: row for row in certificate.line_ids}
        rows['M1'].with_user(self.qs).write({'cumulative_quantity': 0.5})
        self.assertFalse(certificate.with_user(self.qs).mobilisation_warning, '10,000 of 120,000 is below the cap')
        rows['M1'].with_user(self.qs).write({'cumulative_quantity': 1})
        warning = ((
            'ما أُدرج في المستخلصات حتى تاريخه للتعبئة والحشد يبلغ 16.67% من قيمة العقد المعدّلة، متجاوزاً الحد الأقصى في العقد البالغ 10% قبل الإنجاز.'
            if self.env.lang == 'ar_001' else
            "Mobilisation certified to date is 16.67% of the revised contract value, above the contract's cap of 10% before completion."))
        self.assertEqual(certificate.with_user(self.qs).mobilisation_warning, warning)
        self.assertNotIn('mobilisation_warning', certificate.with_user(self.engineer).fields_get())
        # A warning, not a block: the certificate goes on, and its history says so without the figures, which everyone
        # who reads the certificate (site engineers too) reads.
        self._approve(certificate)
        notes = certificate.sudo().message_ids.mapped('body')
        self.assertEqual(len([body for body in notes if (
            'ما أُدرج في المستخلصات حتى تاريخه للتعبئة والحشد يتجاوز الحد الأقصى في العقد'
            if self.env.lang == 'ar_001' else
            'Mobilisation certified to date is above the contract') in body]), 2)
        self.assertFalse([body for body in notes if '16.67' in body or '10%' in body])
        # From completion (an approved final account) it no longer warns.
        account = self.env['jakh.project.final.account'].with_user(self.director).create({
            'name': 'QA final account', 'contract_id': contract.id, 'reason': 'QA completion'})
        account.sudo()._transition(state='approved')
        certificate.invalidate_recordset(['mobilisation_warning'])
        self.assertFalse(certificate.with_user(self.qs).mobilisation_warning)
