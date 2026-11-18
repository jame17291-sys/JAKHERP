"""The review rules apply across report entry points, not a single screenshot."""
import ast
from pathlib import Path
import unittest
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
VIEWS = ROOT / 'addons/jakh_operations/views'


class CrossScreenReview(unittest.TestCase):
    def test_both_cvr_lists_flag_stale_forecast_overrun_and_loss(self):
        """R44 (owner, 18 November 2026): the numbers are red, not the row and its WBS name. The same three conditions
        as before decide it, now through the shared project problem rules (project_health.py): forecast below posted
        cost (a stale forecast), forecast above the revised budget, and a forecast loss."""
        doc = etree.parse(str(VIEWS / 'project_control_views.xml'))
        for key in ('control_report_form', 'control_report_line_list'):
            node = doc.xpath(f'//record[@id="{key}"]//list')[0]
            self.assertIsNone(node.get('decoration-danger'), 'The WBS name is never red')
            fields = {field.get('name'): field for field in node.findall('field')}
            self.assertEqual(fields['forecast_final_cost'].get('decoration-danger'), 'jakh_problem_forecast')
            self.assertEqual(fields['forecast_margin'].get('decoration-danger'), 'jakh_problem_margin')
            self.assertEqual(fields['cost_performance_index'].get('decoration-danger'), 'jakh_problem_cpi')
            self.assertEqual(fields['schedule_performance_index'].get('decoration-danger'), 'jakh_problem_spi')
            self.assertTrue({'forecast_final_cost', 'actual_cost', 'forecast_margin', 'revised_budget', 'jakh_attention'}.issubset(fields))
        rules = ast.literal_eval(next(node.value for node in ast.parse((ROOT / 'addons/jakh_operations/models/project_health.py').read_text()).body
                                      if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'RULES'))
        for rule in (('forecast_below_actual', 'forecast_final_cost'), ('overrun', 'forecast_final_cost'), ('margin', 'forecast_margin')):
            self.assertIn(rule, rules)
        # A negative ledger entry can be a valid credit/reversal, not an overrun.
        self.assertIsNone(doc.xpath('//record[@id="control_entry_list"]//list')[0].get('decoration-danger'))

    def test_earned_value_series_are_comparisons_not_stacked_totals(self):
        doc = etree.parse(str(VIEWS / 'cost_snapshot_views.xml'))
        graph = doc.xpath('//record[@id="earned_value_graph"]//graph')[0]
        self.assertEqual(graph.get('type'), 'line')
        self.assertEqual(graph.get('stacked'), '0')

    def test_portfolio_shows_company_currency_and_boq_shows_stale_forecast_warning(self):
        portfolio = etree.parse(str(VIEWS / 'report_dataset_views.xml'))
        self.assertTrue(portfolio.xpath('//record[@id="portfolio_summary_kanban"]//templates//field[@name="currency_id"]'))
        boq = etree.parse(str(VIEWS / 'construction_reporting_views.xml'))
        warning = boq.xpath('//record[@id="construction_report_form"]//div[@role="alert"]')[0]
        self.assertIn('forecast_final_cost >= actual_cost', warning.get('invisible'))
        self.assertIn('below posted actual cost', warning.text)

    def test_won_or_closed_tender_hides_bid_decisions(self):
        doc = etree.parse(str(ROOT / 'addons/jakh_estimate/views/tender_views.xml'))
        for method in ('action_jakh_bid', 'action_jakh_no_bid'):
            rule = doc.xpath(f'//button[@name="{method}"]')[0].get('invisible')
            self.assertIn('probability == 100', rule)
            self.assertIn("('won', 'lost', 'no_bid')", rule)
