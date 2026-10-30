"""r15 upgrade (30 October 2026): WBS lines handed over before budget lines existed get the approved
estimate's build-up by cost type, not one line of their cost code's type."""
import importlib.util
from pathlib import Path

from odoo import Command
from odoo.tests import TransactionCase, tagged

MIGRATION = Path(__file__).resolve().parents[1] / 'migrations/20.0.2.2.0/post-migrate.py'


def migrate(cr):
    spec = importlib.util.spec_from_file_location('jakh_workflow_budget_migration', MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.migrate(cr, '20.0.2.1.0')


@tagged('post_install', '-at_install', 'jakh')
class TestBudgetMigration(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        common = {'company_id': company.id, 'company_ids': [Command.set(company.ids)]}
        cls.manager = cls.env['res.users'].create({**common, 'name': 'Migration manager', 'login': 'jakh-budget-migration-manager',
                                                   'group_ids': [Command.set([cls.env.ref('base.group_user').id, cls.env.ref('jakh_core.group_manager').id])]})
        partner = cls.env['res.partner'].create({'name': 'Migration client', 'company_id': company.id})
        product = cls.env['product.product'].create({'name': 'Migration BOQ service', 'type': 'service', 'uom_id': cls.env.ref('uom.product_uom_unit').id,
                                                     'taxes_id': [Command.clear()]})
        # Like the sales demo's cost codes: no resource type given, so 'material'.
        code = cls.env['jakh.cost.code'].with_user(cls.manager).create({'name': 'Migration frame', 'code': 'MIG-FRAME', 'company_id': company.id})
        cls.env['product.pricelist'].create({'name': 'Migration company currency', 'currency_id': company.currency_id.id, 'company_id': company.id})
        estimate = cls.env['jakh.estimate'].with_user(cls.manager).create({
            'title': 'Migration estimate', 'partner_id': partner.id, 'company_id': company.id, 'unit_count': 1, 'indirect_amount': 500,
            'line_ids': [Command.create({'code': 'M1', 'name': 'Frame', 'cost_code_id': code.id, 'product_id': product.id, 'uom_id': product.uom_id.id,
                                         'quantity': 10, 'unit_cost': 100, 'resource_ids': [
                                             Command.create({'resource_type': 'material', 'name': 'Concrete', 'quantity': 1, 'unit_cost': 60}),
                                             Command.create({'resource_type': 'labour', 'name': 'Gang', 'quantity': 0.5, 'unit_cost': 40}),
                                             Command.create({'resource_type': 'subcontract', 'name': 'Rebar fixing', 'quantity': 1, 'unit_cost': 20})]})]})
        estimate.action_submit(); estimate.action_approve(); estimate.action_handover()
        cls.wbs = cls.env['jakh.wbs'].search([('project_id', '=', estimate.project_id.id)])
        cls.wbs.with_user(cls.manager).action_release()

    def as_before_r15(self, wbs, amount=None):
        """The state jakh_operations 20.0.6.0.0 leaves: one line of the cost code's type for the whole budget."""
        Line = self.env['jakh.wbs.budget.line'].with_context(jakh_budget_line_system=True)
        wbs.budget_line_ids.with_context(jakh_budget_line_system=True).unlink()
        Line.create({'wbs_id': wbs.id, 'cost_type': wbs._jakh_cost_type_of(wbs.cost_code_id), 'name': wbs.name,
                     'amount': wbs.budget_amount if amount is None else amount, 'source': 'upgrade'})

    def test_handed_over_lines_get_the_estimate_build_up_by_cost_type(self):
        self.as_before_r15(self.wbs)
        self.assertEqual(self.wbs.budget_line_ids.mapped('cost_type'), ['material'])
        migrate(self.env.cr)
        self.wbs.invalidate_recordset()
        amounts = {line.cost_type: line.amount for line in self.wbs.budget_line_ids}
        self.assertEqual(set(amounts), {'material', 'labour', 'subcontract', 'preliminaries'})
        self.assertEqual((amounts['material'], amounts['labour'], amounts['subcontract'], amounts['preliminaries']), (600, 200, 200, 500))
        self.assertEqual(set(self.wbs.budget_line_ids.mapped('source')), {'estimate'})
        self.assertFalse(self.wbs.breakdown_difference)
        migrate(self.env.cr)  # a second run changes nothing
        self.assertEqual(len(self.wbs.budget_line_ids), 4)

    def test_a_budget_changed_since_the_estimate_keeps_its_single_line(self):
        self.env.cr.execute('UPDATE jakh_wbs SET budget_amount = 1800 WHERE id = %s', [self.wbs.id])
        self.wbs.invalidate_recordset(['budget_amount'])
        self.as_before_r15(self.wbs)
        migrate(self.env.cr)
        self.wbs.invalidate_recordset()
        self.assertEqual([(line.source, line.cost_type, line.amount) for line in self.wbs.budget_line_ids], [('upgrade', 'material', 1800)])
