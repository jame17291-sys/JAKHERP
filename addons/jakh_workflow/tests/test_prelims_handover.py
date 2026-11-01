"""Itemised preliminaries at handover (1 November 2026, plan M1): a preliminaries section of the WBS with a line
per heading, the client's priced preliminaries items inside it beside their contract lines (critique 48), no site
indirects spread over the measured lines, summary lines that take no cost and roll up (critique 52), and the
indirect cost pool handed over exactly as before (critique 51)."""
from decimal import Decimal

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_estimate.services.costing import calculate_estimate


@tagged('post_install', '-at_install', 'jakh')
class TestPrelimsHandover(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.manager = new_test_user(cls.env, login='prelims.director', groups='jakh_core.group_manager', context=context)
        cls.estimator = new_test_user(cls.env, login='prelims.estimator', groups='jakh_core.group_estimator', context=context)
        cls.client = cls.env['res.partner'].create({'name': 'Synthetic preliminaries client', 'company_id': cls.company.id})
        cls.service = cls.env['product.product'].create({'name': 'Synthetic BOQ work', 'type': 'service', 'uom_id': cls.env.ref('uom.product_uom_unit').id,
                                                         'taxes_id': [Command.clear()]})
        cls.code = cls.env['jakh.cost.code'].with_user(cls.manager).create({'name': 'Synthetic frame', 'code': 'PRL-FRAME', 'company_id': cls.company.id})
        cls.prelims_code = cls.env['jakh.cost.code'].with_user(cls.manager).create({'name': 'Synthetic preliminaries', 'code': 'PRL-PRE',
                                                                                    'company_id': cls.company.id, 'resource_type': 'preliminaries'})
        cls.env['product.pricelist'].create({'name': 'Synthetic preliminaries pricelist', 'currency_id': cls.company.currency_id.id,
                                             'company_id': cls.company.id})
        cls.cabins = cls.env['maintenance.equipment.category'].create({'name': 'Synthetic site cabins'})

    def _line(self, code, name, quantity, cost):
        return Command.create({'code': code, 'name': name, 'cost_code_id': self.code.id, 'product_id': self.service.id,
                               'uom_id': self.service.uom_id.id, 'quantity': quantity, 'unit_cost': cost})

    def _itemised(self):
        estimate = self.env['jakh.estimate'].with_user(self.estimator).create({
            'title': 'Synthetic itemised preliminaries', 'partner_id': self.client.id, 'company_id': self.company.id,
            'overhead_percent': 10, 'prelims_mode': 'itemised', 'duration_months': 10,
            'line_ids': [self._line('A1', 'Mobilisation and demobilisation', 1, 0), self._line('B1', 'Concrete frame', 10, 100),
                         self._line('B2', 'Blockwork', 5, 200)]})
        priced = estimate.line_ids.filtered(lambda line: line.code == 'A1')
        Prelim = self.env['jakh.estimate.prelim'].with_user(self.estimator)
        common = {'estimate_id': estimate.id, 'cost_code_id': self.prelims_code.id}
        Prelim.create([
            {**common, 'heading': 'site_establishment', 'name': 'Site cabins', 'charge_type': 'time_related', 'quantity': 2, 'unit_cost': 50,
             'recovery': 'rates', 'equipment_category_id': self.cabins.id},
            {**common, 'heading': 'management_staff', 'name': 'Project manager', 'charge_type': 'time_related', 'uom': 'week', 'quantity': 1,
             'unit_cost': 12, 'months': 6, 'cost_type': 'labour', 'recovery': 'rates'},
            {**common, 'heading': 'mobilisation', 'name': 'Mobilise', 'charge_type': 'fixed', 'unit_cost': 500, 'recovery': 'boq_item',
             'boq_line_uuid': priced.line_uuid},
            {**common, 'heading': 'demobilisation', 'name': 'Demobilise', 'charge_type': 'removal', 'unit_cost': 300, 'recovery': 'boq_item',
             'boq_line_uuid': priced.line_uuid},
        ])
        return estimate

    def _hand_over(self, estimate):
        estimate.action_submit()
        estimate = estimate.with_user(self.manager)
        estimate.action_approve()
        estimate.action_handover()
        return estimate

    def test_itemised_handover_creates_the_preliminaries_section(self):
        estimate = self._itemised()
        self.assertEqual(estimate.indirect_amount, 1312, 'the pool is the preliminaries spread into rates: 2 x 50 x 10 + 12 x 26')
        estimate = self._hand_over(estimate)
        # The approved snapshot carries the preliminaries (critique 50).
        snapshot = estimate.approved_version_id.snapshot_json
        self.assertEqual(snapshot['prelims_mode'], 'itemised')
        self.assertEqual({prelim['description']: prelim['cost_total'] for prelim in snapshot['prelims']},
                         {'Site cabins': '1000.00', 'Project manager': '312.00', 'Mobilise': '500.00', 'Demobilise': '300.00'})
        self.assertEqual(estimate.approved_version_id.comparison_json['prelims']['added'][0]['description'], 'Site cabins')
        wbs = {row.code: row for row in self.env['jakh.wbs'].with_user(self.manager).search([('project_id', '=', estimate.project_id.id)])}
        self.assertEqual(set(wbs), {'PRELIMS', 'PRELIMS.02', 'PRELIMS.03', 'A1', 'B1', 'B2'})
        section = wbs['PRELIMS']
        self.assertEqual(section.name, 'Preliminaries & site establishment')
        self.assertTrue(section.jakh_is_summary and section.jakh_is_prelims)
        self.assertEqual((section.budget_amount, section.budget_line_ids, section.state), (0, self.env['jakh.wbs.budget.line'], 'draft'))
        self.assertEqual(section.child_ids, wbs['PRELIMS.02'] | wbs['PRELIMS.03'] | wbs['A1'])
        staff, site = wbs['PRELIMS.02'], wbs['PRELIMS.03']
        self.assertEqual((staff.name, staff.prelims_heading, staff.prelims_charge_type, staff.budget_amount), ('Management and staff', 'management_staff', 'time_related', 312))
        self.assertEqual((site.prelims_heading, site.budget_amount, site.cost_code_id), ('site_establishment', 1000, self.prelims_code))
        self.assertEqual([(line.cost_type, line.amount, line.quantity, line.unit_rate) for line in staff.budget_line_ids], [('labour', 312, 26, 12)])
        self.assertEqual([(line.cost_type, line.amount, line.quantity) for line in site.budget_line_ids], [('preliminaries', 1000, 20)])
        # The client's priced item sits in the section and costs what its lines cost.
        priced = wbs['A1']
        self.assertEqual((priced.parent_id, priced.jakh_is_prelims, priced.budget_amount, priced.prelims_heading), (section, True, 800, False))
        self.assertEqual(sorted(priced.budget_line_ids.mapped('amount')), [300, 500])
        self.assertEqual(set(priced.budget_line_ids.mapped('estimate_line_ref')), {prelim['id'] for prelim in snapshot['prelims']
                                                                                  if prelim['recovery'] == 'boq_item'})
        # No site indirects spread over the measured lines: their budget is their direct cost.
        for code in ('B1', 'B2'):
            self.assertEqual(wbs[code].budget_amount, 1000)
            self.assertEqual(wbs[code].budget_line_ids.mapped('cost_type'), ['material'])
            self.assertFalse(wbs[code].parent_id or wbs[code].jakh_is_prelims)
        self.assertEqual(sum(row.budget_amount for row in wbs.values()), estimate.budget_amount)
        self.assertEqual(estimate.budget_amount, 4112)
        # The contract line of the priced item shares its WBS line, so its cost facts can name it (critique 48).
        contract = estimate.commercial_contract_id
        contract_line = contract.line_ids.filtered(lambda line: line.code == 'A1')
        self.assertEqual(contract_line.wbs_id, priced)
        self.assertEqual(contract_line.original_budget_total, 800)
        self.assertEqual(sum(contract.line_ids.mapped('original_budget_total')) + staff.budget_amount + site.budget_amount, 4112)

    def test_summary_lines_take_no_cost_and_roll_up(self):
        estimate = self._hand_over(self._itemised())
        Wbs = self.env['jakh.wbs'].with_user(self.manager)
        lines = Wbs.search([('project_id', '=', estimate.project_id.id)])
        section = lines.filtered('jakh_is_summary')
        with self.assertRaisesRegex(UserError, 'summary line'), self.cr.savepoint():
            section.action_release()
        lines.action_release()  # a project's lines together: the summary line stays a draft
        self.assertEqual(section.state, 'draft')
        self.assertEqual(set((lines - section).mapped('state')), {'released'})
        priced, site = lines.filtered(lambda row: row.code == 'A1'), lines.filtered(lambda row: row.code == 'PRELIMS.03')
        project, company = estimate.project_id, self.company
        Entry = self.env['jakh.project.control.entry'].sudo()

        def record(wbs, amount, key, **extra):
            return Entry._record(name=key, company=company, project=project, wbs=wbs, entry_type='commitment', amount=amount,
                                 source_model='jakh.wbs', source_id=wbs.id, source_key=key, **extra)
        with self.assertRaisesRegex(ValidationError, 'summary line'), self.cr.savepoint():
            record(section, 10, 'prelims-test:section')
        contract_line = estimate.commercial_contract_id.line_ids.filtered(lambda line: line.code == 'A1')
        fact = record(priced, 450, 'prelims-test:priced', contract=contract_line.contract_id, contract_line=contract_line)
        self.assertEqual(fact.contract_line_id, contract_line)
        record(site, 600, 'prelims-test:site')
        # The section shows the totals of the lines under it.
        self.assertEqual((section.control_budget, section.control_committed, section.control_remaining), (2112, 1050, 1062))
        self.assertEqual(priced.control_committed, 450)
        self.assertIn('Preliminaries', section.cost_breakdown_html)
        # A summary line holds no budget, a line with budget is not made one, and a released line keeps what it is.
        with self.assertRaisesRegex(ValidationError, 'holds a budget'), self.cr.savepoint():
            section.write({'budget_amount': 5})
        with self.assertRaisesRegex(ValidationError, 'summary line'), self.cr.savepoint():
            self.env['jakh.wbs.budget.line'].with_user(self.manager).create({'wbs_id': section.id, 'name': 'Typed', 'amount': 5})
        with self.assertRaisesRegex(ValidationError, 'holds a budget'), self.cr.savepoint():
            Wbs.create({'name': 'Draft with budget', 'code': 'PRL-Y', 'project_id': project.id, 'budget_amount': 5, 'jakh_is_summary': True})
        with self.assertRaisesRegex(ValidationError, 'released'), self.cr.savepoint():
            site.write({'jakh_is_summary': True})
        # Sub-lines from an Excel or schedule import keep their parent's own budget and cost, as before.
        Wbs.create({'name': 'Cabin hire detail', 'code': 'PRL-X', 'project_id': project.id, 'parent_id': site.id})
        self.assertFalse(site.jakh_is_summary)
        self.assertEqual(site.control_budget, 1000)
        # The cost report lists the lines that carry cost, each with its summary line, and no row for the section.
        report = self.env['jakh.project.control.report'].with_user(self.manager).create({'project_id': project.id})
        report.action_generate()
        rows = {row.wbs_id.code: row for row in report.line_ids}
        self.assertNotIn('PRELIMS', rows)
        self.assertEqual((rows['A1'].parent_wbs_id, rows['PRELIMS.03'].parent_wbs_id, rows['B1'].parent_wbs_id), (section, section, Wbs))
        self.assertEqual(rows['PRL-X'].parent_wbs_id, site)
        self.assertEqual(sum(report.line_ids.mapped('revised_budget')), estimate.budget_amount)
        self.assertEqual(sum(report.line_ids.mapped('commitments')), 1050)

    def test_material_requests_on_preliminaries_need_no_boq_item_or_building(self):
        estimate = self._hand_over(self._itemised())
        lines = self.env['jakh.wbs'].with_user(self.manager).search([('project_id', '=', estimate.project_id.id)])
        lines.action_release_selected()
        site, frame = lines.filtered(lambda row: row.code == 'PRELIMS.03'), lines.filtered(lambda row: row.code == 'B1')
        product = self.env['product.product'].create({'name': 'Synthetic hoarding panel', 'type': 'consu', 'is_storable': True})
        consumption = self.env['stock.location'].create({'name': 'Synthetic preliminaries use', 'usage': 'inventory', 'company_id': self.company.id})
        source = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1).lot_stock_id
        values = {'name': 'Hoarding', 'project_id': estimate.project_id.id, 'product_id': product.id, 'quantity': 4,
                  'source_location_id': source.id, 'consumption_location_id': consumption.id, 'reason': 'Site hoarding'}
        Request = self.env['jakh.material.request'].with_user(self.manager)
        request = Request.create({**values, 'wbs_id': site.id})
        self.assertTrue(request.wbs_is_prelims)
        request.action_submit()
        request.action_approve()
        self.assertEqual(request.state, 'approved')
        with self.assertRaisesRegex(ValidationError, 'BOQ item'), self.cr.savepoint():
            Request.create({**values, 'wbs_id': frame.id})
        Batch = self.env['jakh.material.request.batch'].with_user(self.manager)
        with self.assertRaisesRegex(ValidationError, 'BOQ item'), self.cr.savepoint():
            Batch.create({**{key: values[key] for key in ('project_id', 'source_location_id', 'consumption_location_id', 'reason')}, 'wbs_id': frame.id})
        batch = Batch.create({**{key: values[key] for key in ('project_id', 'source_location_id', 'consumption_location_id', 'reason')},
                              'wbs_id': site.id, 'line_ids': [Command.create({'product_id': product.id, 'quantity': 2})]})
        batch.action_submit()
        self.assertEqual((batch.request_ids.contract_line_id, batch.request_ids.location_id, batch.request_ids.state),
                         (self.env['jakh.project.contract.line'], self.env['jakh.project.location'], 'submitted'))

    def test_pool_handover_is_unchanged(self):
        estimate = self.env['jakh.estimate'].with_user(self.estimator).create({
            'title': 'Synthetic pool preliminaries', 'partner_id': self.client.id, 'company_id': self.company.id, 'indirect_amount': 300,
            'overhead_percent': 10, 'line_ids': [self._line('C1', 'Frame', 10, 100), self._line('C2', 'Walls', 5, 100)]})
        self.assertEqual(estimate.prelims_mode, 'pool')
        payload = estimate.sudo()._payload()
        self.assertFalse({'prelims', 'prelims_mode', 'duration_months'} & set(payload))
        self.assertEqual(calculate_estimate({**payload, 'prelims_mode': 'pool'}), calculate_estimate(payload))
        estimate = self._hand_over(estimate)
        snapshot = estimate.approved_version_id.snapshot_json
        self.assertFalse({'prelims', 'prelims_mode', 'duration_months'} & set(snapshot))
        self.assertNotIn('prelims', estimate.approved_version_id.comparison_json)
        lines = self.env['jakh.wbs'].with_user(self.manager).search([('project_id', '=', estimate.project_id.id)])
        self.assertEqual(sorted(lines.mapped('code')), ['C1', 'C2'])
        self.assertFalse(lines.filtered('jakh_is_summary') or lines.filtered('jakh_is_prelims') or lines.parent_id)
        # Site indirects stay spread over every line, as the budget line 'Allocated site indirects' (critique 51).
        frame = lines.filtered(lambda row: row.code == 'C1')
        self.assertEqual(frame.budget_amount, 1200)
        self.assertEqual([(line.cost_type, line.amount) for line in frame.budget_line_ids], [('material', 1000), ('preliminaries', 200)])
        self.assertEqual(frame.budget_line_ids[-1].name, 'Allocated site indirects')
        self.assertEqual(Decimal(snapshot['budget_total']), Decimal('1800.00'))
