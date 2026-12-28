"""Itemised preliminaries in the estimate (1 November 2026, plan M1): lines by heading priced once or by the
month, the indirect cost pool they make, their place in study versions and revisions, and who reads their cost."""
import json
from decimal import Decimal

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestEstimatePrelims(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.manager = new_test_user(cls.env, login='estimate.prelims.director', groups='jakh_core.group_manager', context=context)
        cls.estimator = new_test_user(cls.env, login='estimate.prelims.estimator', groups='jakh_core.group_estimator', context=context)
        cls.technical = new_test_user(cls.env, login='estimate.prelims.technical', groups='jakh_core.group_technical', context=context)
        cls.client = cls.env['res.partner'].create({'name': 'Synthetic estimate preliminaries client', 'company_id': cls.company.id})
        cls.service = cls.env['product.product'].create({'name': 'Synthetic estimate work', 'type': 'service',
                                                         'uom_id': cls.env.ref('uom.product_uom_unit').id, 'taxes_id': [Command.clear()]})
        cls.code = cls.env['jakh.cost.code'].with_user(cls.manager).create({'name': 'Synthetic estimate code', 'code': 'EST-PRL',
                                                                            'company_id': cls.company.id})

    def _line(self, code, name, quantity, cost):
        return Command.create({'code': code, 'name': name, 'cost_code_id': self.code.id, 'product_id': self.service.id,
                               'uom_id': self.service.uom_id.id, 'quantity': quantity, 'unit_cost': cost})

    def _estimate(self, **values):
        return self.env['jakh.estimate'].with_user(self.estimator).create({
            'title': 'Synthetic preliminaries study', 'partner_id': self.client.id, 'company_id': self.company.id,
            'line_ids': [self._line('W1', 'Works', 10, 100)], **values})

    def _prelim(self, estimate, **values):
        return self.env['jakh.estimate.prelim'].with_user(self.estimator).create({
            'estimate_id': estimate.id, 'heading': 'site_establishment', 'name': 'Site cabins', 'charge_type': 'time_related',
            'quantity': 2, 'unit_cost': 50, 'recovery': 'rates', **values})

    def test_preliminaries_make_the_pool_of_an_itemised_estimate(self):
        pool = self._estimate(indirect_amount=250)
        with self.assertRaisesRegex(ValidationError, 'المفصّلة' if self.env.lang == 'ar_001' else 'itemised'), self.cr.savepoint():
            self._prelim(pool)
        estimate = self._estimate(prelims_mode='itemised', duration_months=12)
        cabins = self._prelim(estimate)
        self.assertEqual((cabins.uom, cabins.effective_months, cabins.cost_total), ('month', 12, 1200))
        fee = self._prelim(estimate, heading='fees_charges', name='Permits', charge_type='fixed', quantity=1, unit_cost=300)
        self.assertEqual((fee.uom, fee.effective_months, fee.cost_total), ('item', 0, 300))
        self.assertEqual(estimate.indirect_amount, 1500)
        self.assertEqual(estimate.budget_amount, 2500)
        self.assertEqual(estimate.line_ids.indirect_allocated, 1500)
        self.assertEqual(estimate.line_ids.budget_total, 1000, 'itemised preliminaries are budgeted on their own WBS lines')
        self.assertEqual(cabins.sell_total + fee.sell_total, 1500)
        cabins.write({'months': 6})
        self.assertEqual((cabins.cost_total, estimate.indirect_amount), (600, 900))
        # The pool follows its lines: a typed amount is refused, the same amount (an Excel row) passes.
        estimate.write({'indirect_amount': 900})
        with self.assertRaisesRegex(UserError, 'المفصّلة' if self.env.lang == 'ar_001' else 'itemised'), self.cr.savepoint():
            estimate.write({'indirect_amount': 1})
        with self.assertRaisesRegex(ValidationError, (
            'احذف بنود الأعمال التمهيدية'
            if self.env.lang == 'ar_001' else
            'Remove the preliminaries')), self.cr.savepoint():
            estimate.write({'prelims_mode': 'pool'})
        for values in ({'charge_type': 'fixed', 'uom': 'month'}, {'recovery': 'boq_item'}, {'heading': 'unknown'}):
            with self.subTest(values=values), self.assertRaises((ValidationError, ValueError)), self.cr.savepoint():
                fee.write(values)
        # People without financial data read the lines but never their cost.
        technical = cabins.with_user(self.technical)
        self.assertEqual(technical.read(['name'])[0]['name'], 'Site cabins')
        with self.assertRaises(AccessError):
            technical.read(['cost_total'])

    def test_preliminaries_are_audited_versioned_locked_and_revised(self):
        estimate = self._estimate(prelims_mode='itemised', line_ids=[self._line('P1', 'Mobilisation', 1, 0), self._line('W1', 'Works', 10, 100)])
        priced = estimate.line_ids.filtered(lambda line: line.code == 'P1')
        mobilise = self._prelim(estimate, heading='mobilisation', name='Mobilise', charge_type='fixed', quantity=1, unit_cost=400,
                                recovery='boq_item', boq_line_uuid=priced.line_uuid)
        cabins = self._prelim(estimate)
        self.assertEqual(mobilise.boq_line_id, priced)
        self.assertEqual(priced.cost_amount, 400, 'the priced item costs what its preliminaries lines cost')
        # The priced item cannot go while lines recover through it, alone or by a save of the study; a save that deletes
        # both together passes.
        with self.assertRaisesRegex(UserError, ('لم يعد في الدراسة' if self.env.lang == 'ar_001' else 'no longer in the study')), self.cr.savepoint():
            priced.unlink()
        with self.assertRaisesRegex(UserError, ('لم يعد في الدراسة' if self.env.lang == 'ar_001' else 'no longer in the study')), self.cr.savepoint():
            estimate.write({'line_ids': [Command.delete(priced.id)]})
        other = self._estimate(prelims_mode='itemised', line_ids=[self._line('P9', 'Mobilisation', 1, 0), self._line('W1', 'Works', 10, 100)])
        item = other.line_ids.filtered(lambda line: line.code == 'P9')
        dropped = self._prelim(other, heading='mobilisation', name='Mobilise', charge_type='fixed', quantity=1, unit_cost=400,
                               recovery='boq_item', boq_line_uuid=item.line_uuid)
        other.write({'line_ids': [Command.delete(item.id)], 'prelim_ids': [Command.delete(dropped.id)]})
        self.assertEqual((other.line_ids.mapped('code'), other.prelim_ids), (['W1'], self.env['jakh.estimate.prelim']))
        with self.assertRaisesRegex(UserError, ('مدة دراسة التكاليف' if self.env.lang == 'ar_001' else 'duration')), self.cr.savepoint():
            estimate.action_submit()
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.estimate.prelim'), ('resource_id', '=', cabins.id)])
        cabins.write({'quantity': 3})
        edited = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.estimate.prelim'), ('resource_id', '=', cabins.id)]) - events
        self.assertEqual(json.loads(edited.details)['changes']['quantity'], {'before': 2.0, 'after': 3.0})
        estimate.write({'duration_months': 4, 'version_label': 'Round 1'})
        estimate.action_save_version()
        cabins.write({'unit_cost': 60})
        estimate.write({'version_label': 'Round 2'})
        estimate.action_save_version()
        latest = estimate.version_ids.sorted('number')[-1]
        self.assertEqual(latest.comparison_json['prelims']['modified'][0]['changed_fields'], ['unit_cost'])
        # A version that changed only preliminaries counts that change (critique 50).
        self.assertEqual((latest.added_count, latest.removed_count, latest.modified_count), (0, 0, 1))
        self.assertEqual(estimate.version_ids.sorted('number')[0].added_count, 4, 'two BOQ lines and two preliminaries lines')
        self.assertIn((
            'أعمال تمهيدية معدّلة: Site cabins'
            if self.env.lang == 'ar_001' else
            'Modified preliminaries: Site cabins'), latest.comparison_text)
        estimate.action_submit()
        estimate.with_user(self.manager).action_approve()
        snapshot = estimate.approved_version_id.snapshot_json
        self.assertEqual((snapshot['prelims_mode'], Decimal(snapshot['duration_months'])), ('itemised', 4))
        self.assertEqual([prelim['cost_total'] for prelim in snapshot['prelims']], ['400.00', '720.00'])
        with self.assertRaises(UserError), self.cr.savepoint():
            cabins.write({'quantity': 1})
        revision = self.env['jakh.estimate'].with_user(self.estimator).browse(estimate.action_new_revision()['res_id'])
        self.assertEqual(revision.prelims_mode, 'itemised')
        self.assertEqual(len(revision.prelim_ids), 2)
        copied = revision.prelim_ids.filtered(lambda row: row.recovery == 'boq_item')
        self.assertEqual(copied.boq_line_id, revision.line_ids.filtered(lambda line: line.code == 'P1'))
        self.assertEqual(copied.prelim_uuid, mobilise.prelim_uuid)
