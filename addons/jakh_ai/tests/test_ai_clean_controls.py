"""Ordinary, clean data gives no findings, through the real collector (not hand-written facts):
the facts each check depends on are derived here exactly as the review derives them. Each test
also seeds the real issue next to the clean control where the engine allows it."""
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from ..models.collect import Rollback
from .common import CONTEXT, AiCase


@tagged('post_install', '-at_install', 'jakh')
class TestAiCleanControls(AiCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.finance = new_test_user(cls.env, login='qa.ai.clean.finance', groups='jakh_core.group_finance', context=CONTEXT, **companies)
        cls.other_manager = new_test_user(cls.env, login='qa.ai.clean.director', groups='jakh_core.group_manager', context=CONTEXT,
                                          **companies)
        cls.quality = new_test_user(cls.env, login='qa.ai.clean.quality', groups='jakh_core.group_quality', context=CONTEXT, **companies)
        cls.project.sudo().write({'privacy_visibility': 'employees'})
        cls.project.sudo().message_subscribe(partner_ids=(cls.technical | cls.finance | cls.other_manager | cls.quality).partner_id.ids)
        cls.subcontractor = cls.env['res.partner'].create({'name': 'QA AI Formwork Subcontractor LLC'})

    # ------------------------------------------------------------ helpers

    def collect(self, user, screen):
        Collector = self.env['jakh.ai.pack'].with_user(user)
        clean = Collector._jakh_ai_screen(screen)
        holder = {}
        try:
            with self.env.cr.savepoint():
                holder.update(Collector.with_context(allowed_company_ids=clean['company_ids'])._jakh_ai_collect(clean))
                raise Rollback()
        except Rollback:
            pass
        return holder

    def check(self, holder, check_id):
        return next(check for check in holder['checks'] if check['id'] == check_id)

    def hits(self, holder):
        return {check['id'] for check in holder['checks'] if check['result'] == 'hit'}

    def new_contract(self, policy='finance_only', independent=False, lines=1):
        income = self.contract.income_account_id
        return self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'QA AI clean contract', 'project_id': self.project.id, 'partner_id': self.customer.id,
            'journal_id': self.contract.journal_id.id, 'income_account_id': income.id,
            'certificate_review_policy': policy, 'certificate_independent_review': independent,
            'line_ids': [Command.create({'code': 'QAI-C%d' % number, 'name': 'Clean scope %d' % number, 'wbs_id': self.wbs.id,
                                         'quantity': 10, 'unit_price': 10, 'uom_id': self.env.ref('uom.product_uom_unit').id})
                         for number in range(lines)]})

    def certificate(self, contract, user=None):
        return self.env['jakh.payment.certificate'].with_user(user or self.manager).create({
            'contract_id': contract.id,
            'line_ids': [Command.create({'contract_line_id': line.id, 'cumulative_quantity': 2}) for line in contract.line_ids]})

    def age(self, record, column, days):
        self.env.flush_all()
        self.env.cr.execute('UPDATE "%s" SET "%s" = "%s" - %%s::interval WHERE id = %%s' % (record._table, column, column),
                            ['%d days' % days, record.id])
        self.env.invalidate_all()

    # ------------------------------------------------------------ certificates: independent review

    def test_a_certificate_created_and_submitted_by_one_person_is_clean(self):
        """The normal flow: the quantity surveyor creates and submits, a second person accepts the
        technical stage and a third approves finance. Independent review is on."""
        contract = self.new_contract('technical_finance', independent=True)
        contract.action_activate()
        certificate = self.certificate(contract)
        certificate.action_submit()
        holder = self.collect(self.manager, self.form_screen(certificate))
        self.assertEqual(self.check(holder, 'ipc.independent_review')['result'], 'clear')
        certificate.with_user(self.technical).action_review_approve()
        holder = self.collect(self.manager, self.form_screen(certificate))
        review = self.check(holder, 'ipc.independent_review')
        self.assertEqual((review['result'], review['measured']['policy']), ('clear', 'required'))
        certificate.with_user(self.finance).action_approve()
        self.assertEqual(certificate.state, 'approved')
        holder = self.collect(self.manager, self.form_screen(certificate))
        self.assertEqual(self.check(holder, 'ipc.independent_review')['result'], 'clear', 'Approved by three people: clean')

    def test_a_submitter_who_accepts_the_same_stage_is_caught(self):
        # Without independent review the engine allows it: the policy state is reported, low.
        contract = self.new_contract('technical_finance', independent=False)
        contract.action_activate()
        certificate = self.certificate(contract)
        certificate.with_user(self.other_manager).action_submit()
        certificate.with_user(self.other_manager).action_review_approve()
        holder = self.collect(self.manager, self.form_screen(certificate))
        review = self.check(holder, 'ipc.independent_review')
        self.assertEqual((review['result'], review['severity'], review['measured']['policy']), ('hit', 'low', 'not_required'))
        self.assertEqual(len(review['measured']['same_person_steps']), 1)
        self.assertTrue(review['measured']['same_person_steps'][0].startswith('technical:accepted:person_'))
        # With independent review on, the engine refuses that acceptance; a recorded one (an import, a
        # script) is a breach of the contract's rule, high.
        independent = self.new_contract('technical_finance', independent=True)
        independent.action_activate()
        breach = self.certificate(independent)
        breach.with_user(self.other_manager).action_submit()
        self.env['jakh.certificate.review'].with_user(self.other_manager)._append_review(breach, 'technical', 'accepted')
        holder = self.collect(self.manager, self.form_screen(breach))
        review = self.check(holder, 'ipc.independent_review')
        self.assertEqual((review['result'], review['severity']), ('hit', 'high'))

    def test_a_draft_missing_a_boq_line_will_be_refused_at_submission(self):
        contract = self.new_contract(lines=2)
        contract.action_activate()
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'contract_id': contract.id,
            'line_ids': [Command.create({'contract_line_id': contract.line_ids[0].id, 'cumulative_quantity': 2})]})
        holder = self.collect(self.manager, self.form_screen(certificate))
        dry = self.check(holder, 'ipc.dry_run')
        self.assertEqual((dry['result'], dry['severity']), ('hit', 'medium'))
        self.assertIn('every BOQ line', dry['measured']['refusal'])
        complete = self.certificate(contract)
        self.assertEqual(self.check(self.collect(self.manager, self.form_screen(complete)), 'ipc.dry_run')['result'], 'clear')

    # ------------------------------------------------------------ purchase orders

    def test_a_service_order_past_its_date_is_not_late(self):
        expense = self.env['account.account'].create({'code': 'QAI9003', 'name': 'QA AI crane hire', 'account_type': 'expense',
                                                      'company_ids': [Command.set(self.company.ids)]})
        crane = self.env['product.product'].create({'name': 'QA AI crane hire (day)', 'type': 'service', 'purchase_ok': True,
                                                    'property_account_expense_id': expense.id, 'supplier_taxes_id': [Command.clear()]})
        order = self.env['purchase.order'].create({
            'partner_id': self.subcontractor.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': crane.id, 'product_qty': 1, 'price_unit': 400, 'tax_ids': [Command.clear()],
                                           'date_planned': fields.Datetime.now() - timedelta(days=10), 'jakh_wbs_id': self.wbs.id})]})
        order.button_confirm()
        self.assertEqual(order.state, 'purchase')
        holder = self.collect(self.manager, self.form_screen(order))
        self.assertNotIn('po.late_delivery', self.hits(holder))
        self.assertEqual(self.check(holder, 'po.late_delivery')['reason'], 'not_applicable')
        lines = self.collect(self.manager, self.list_screen('purchase.order.line', [('order_id', '=', order.id)]))
        self.assertNotIn('gen.overdue_date', self.hits(lines), 'The line\'s planned date is the order\'s delivery check')
        self.assertNotIn('gen.stale_state', self.hits(lines))

    # ------------------------------------------------------------ document control

    def revision(self, document, name, issued):
        revision = self.env['jakh.document.revision'].with_user(self.technical).create({
            'document_id': document.id, 'name': name, 'summary': 'QA AI issue %s' % name, 'reviewer_id': self.quality.id,
            'due_date': fields.Date.today(), 'issued_for_construction': issued})
        self.env['ir.attachment'].with_user(self.technical).create({
            'name': 'QA AI drawing %s.pdf' % name, 'res_model': revision._name, 'res_id': revision.id,
            'raw': b'Synthetic drawing fixture only', 'mimetype': 'application/pdf'})
        revision.action_submit()
        revision.with_user(self.quality).action_approve()
        return revision

    def test_superseded_construction_issues_are_history_unless_they_are_the_site_issue(self):
        document = self.env['jakh.document'].with_user(self.technical).create({'name': 'QA AI piling layout', 'code': 'QAI-DRW-01',
                                                                                 'project_id': self.project.id})
        first = self.revision(document, 'A', True)
        second = self.revision(document, 'B', True)
        self.assertEqual((first.register_status, second.register_status), ('superseded', 'current'))
        holder = self.collect(self.manager, self.form_screen(first))
        self.assertEqual(self.check(holder, 'doc.superseded_ifc')['result'], 'clear', 'Rev A after an IFC rev B: history')
        listed = self.collect(self.manager, self.list_screen('jakh.document.revision', [('document_id', '=', document.id)]))
        self.assertNotIn('doc.superseded_ifc', self.hits(listed), 'A register of IFC revisions is clean')
        # Rev B approved for information only: the site still builds from rev A, which is superseded.
        other = self.env['jakh.document'].with_user(self.technical).create({'name': 'QA AI pile caps', 'code': 'QAI-DRW-02',
                                                                              'project_id': self.project.id})
        issued = self.revision(other, 'A', True)
        self.revision(other, 'B', False)
        holder = self.collect(self.manager, self.form_screen(issued))
        found = self.check(holder, 'doc.superseded_ifc')
        self.assertEqual((found['result'], found['measured']['current_revision']), ('hit', 'B'))

    # ------------------------------------------------------------ change events and variations

    def variation(self, event=None, kind='subcontract', amount=40000.0, cost=0.0, effect='addition'):
        values = {'name': 'QA AI %s variation' % kind, 'variation_type': kind, 'effect': effect, 'project_id': self.project.id,
                  'wbs_id': self.wbs.id, 'description': 'QA AI change in formwork', 'quantity': 1, 'unit_price': amount,
                  'uom_id': self.env.ref('uom.product_uom_unit').id, 'change_event_id': event.id if event else False}
        if kind == 'subcontract':
            values['partner_id'] = self.subcontractor.id
        else:
            values.update(contract_id=self.contract.id, estimated_cost=cost)
        return self.env['jakh.project.variation'].with_user(self.manager).create(values)

    def event(self, scope, days=5):
        return self.env['jakh.change.event'].with_user(self.manager).create({
            'title': 'QA AI %s change' % scope, 'project_id': self.project.id, 'contract_id': self.contract.id, 'scope': scope,
            'description': 'Engineer instruction', 'date': fields.Date.today() - timedelta(days=days)})

    def test_an_in_scope_change_priced_with_a_subcontract_variation_is_not_underpriced(self):
        event = self.event('in')
        self.variation(event)
        holder = self.collect(self.manager, self.form_screen(event))
        self.assertNotIn('chg.negative_margin', self.hits(holder))
        self.assertEqual(self.check(holder, 'chg.negative_margin')['reason'], 'not_applicable')
        # An out-of-scope change whose owner variation is priced below its cost is the real issue.
        priced = self.event('out')
        self.variation(priced, kind='owner', amount=100.0, cost=150.0)
        holder = self.collect(self.manager, self.form_screen(priced))
        self.assertIn('chg.negative_margin', self.hits(holder))

    def test_an_approved_subcontract_variation_is_never_awaiting_certification(self):
        variation = self.variation()
        variation.action_submit()
        variation.action_price()
        variation.action_approve()
        self.assertEqual(variation.state, 'approved')
        self.age(variation, 'approved_at', 60)
        holder = self.collect(self.manager, self.form_screen(variation))
        self.assertNotIn('var.approved_not_certified', self.hits(holder))
        self.assertNotIn('gen.stale_state', self.hits(holder))

    # ------------------------------------------------------------ site diaries

    def diary(self, project, days):
        return self.env['jakh.site.diary'].with_user(self.manager).create({
            'project_id': project.id, 'date': fields.Date.today() - timedelta(days=days), 'work_done': 'Pile caps poured',
            'delays': 'No access to grid C: the employer has not handed over the area', 'lost_hours': 4})

    def test_a_continuing_delay_covered_by_an_open_change_event_is_clean(self):
        self.event('tbd', days=25)                          # the change event opened for the access delay
        holder = self.collect(self.manager, self.form_screen(self.diary(self.project, 10)))
        self.assertNotIn('dia.delay_no_event', self.hits(holder))
        self.assertEqual(self.check(holder, 'dia.delay_no_event')['result'], 'clear')
        # The same delay on a project without any change event is the real issue.
        other = self.env['project.project'].with_user(self.manager).create({'name': 'QA AI second site', 'company_id': self.company.id})
        holder = self.collect(self.manager, self.form_screen(self.diary(other, 10)))
        self.assertIn('dia.delay_no_event', self.hits(holder))

    # ------------------------------------------------------------ steady states

    def test_released_wbs_lines_and_an_active_contract_are_not_stale(self):
        self.age(self.wbs, 'write_date', 90)
        self.age(self.contract, 'write_date', 90)
        holder = self.collect(self.manager, self.list_screen('jakh.wbs', [('id', '=', self.wbs.id)]))
        self.assertNotIn('gen.stale_state', self.hits(holder))
        holder = self.collect(self.manager, self.form_screen(self.contract))
        self.assertNotIn('gen.stale_state', self.hits(holder))
        # A draft that nobody touched for 90 days is still reported.
        draft = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'QA AI forgotten line', 'code': 'QAI-99',
                                                                     'project_id': self.project.id, 'budget_amount': 10})
        self.age(draft, 'write_date', 90)
        holder = self.collect(self.manager, self.list_screen('jakh.wbs', [('id', '=', draft.id)]))
        self.assertIn('gen.stale_state', self.hits(holder))

    def test_a_summary_line_is_steady_and_its_lines_carry_the_cost(self):
        # A summary WBS line (the preliminaries section or a BOQ group of an itemised handover, plan M1) is never
        # released or forecast: its figures are the totals of the released lines under it, which are reviewed themselves.
        Wbs = self.env['jakh.wbs'].with_user(self.manager)
        section = Wbs.create({'name': 'QA AI preliminaries', 'code': 'QAI-P', 'project_id': self.project.id, 'jakh_is_summary': True})
        cabins = Wbs.create({'name': 'QA AI site cabins', 'code': 'QAI-P1', 'project_id': self.project.id, 'parent_id': section.id,
                             'budget_amount': 500})
        cabins.action_release()
        self.env['jakh.project.control.entry'].sudo()._record(
            name='QA AI cabins', company=self.company, project=self.project, wbs=cabins, entry_type='commitment', amount=200,
            source_model='jakh.wbs', source_id=cabins.id, source_key='qa-ai-summary:cabins')
        self.age(section, 'write_date', 90)
        holder = self.collect(self.manager, self.form_screen(section))
        self.assertEqual(section.control_committed, 200)
        self.assertFalse({'wbs.draft_with_cost', 'wbs.no_forecast', 'gen.stale_state'} & self.hits(holder))
        self.assertEqual(self.check(holder, 'wbs.draft_with_cost')['reason'], 'not_applicable')
        # The line that carries the cost is still asked for its forecast.
        self.assertIn('wbs.no_forecast', self.hits(self.collect(self.manager, self.form_screen(cabins))))

    def test_a_confirmed_sale_order_validity_date_is_not_overdue(self):
        if 'sale.order' not in self.env:
            self.skipTest('sale is not installed')
        seller = self.manager           # sales manager through the JAKH manager role
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'company_id': self.company.id,
                                               'validity_date': fields.Date.today() - timedelta(days=40)})
        holder = self.collect(seller, self.form_screen(order))
        self.assertIn('gen.overdue_date', self.hits(holder), 'An open quotation past its validity is worth a look')
        order.sudo().write({'state': 'sale'})
        holder = self.collect(seller, self.form_screen(order))
        self.assertNotIn('gen.overdue_date', self.hits(holder), 'A confirmed order: the quotation validity no longer matters')

    # ------------------------------------------------------------ the person's today

    def test_today_follows_the_persons_time_zone(self):
        """Kiritimati (UTC+14) and Pago Pago (UTC-11) are 25 hours apart: their dates always differ."""
        claim = self.claim(awareness_date=fields.Date.today())
        due = claim._next_due()
        days = {}
        for login, zone in (('qa.ai.east', 'Pacific/Kiritimati'), ('qa.ai.west', 'Pacific/Pago_Pago')):
            user = new_test_user(self.env, login=login, groups='jakh_core.group_manager', tz=zone, context=CONTEXT,
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
            today = fields.Date.context_today(self.env['res.users'].with_user(user))
            found = self.check(self.collect(user, self.form_screen(claim)), 'clm.time_bar')
            self.assertEqual(found['measured']['days_left'], (due - today).days, zone)
            days[zone] = found['measured']['days_left']
        self.assertNotEqual(days['Pacific/Kiritimati'], days['Pacific/Pago_Pago'])
