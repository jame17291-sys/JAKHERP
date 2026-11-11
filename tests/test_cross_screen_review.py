"""The review rules apply across report entry points, not a single screenshot."""
from pathlib import Path
import unittest
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
VIEWS = ROOT / 'addons/jakh_operations/views'


class CrossScreenReview(unittest.TestCase):
    def test_both_cvr_lists_flag_stale_forecast_overrun_and_loss(self):
        doc = etree.parse(str(VIEWS / 'project_control_views.xml'))
        for key in ('control_report_form', 'control_report_line_list'):
            node = doc.xpath(f'//record[@id="{key}"]//list')[0]
            expression = node.get('decoration-danger')
            self.assertIn('forecast_final_cost < actual_cost', expression)
            self.assertIn('forecast_final_cost > revised_budget', expression)
            self.assertIn('forecast_margin < 0', expression)
            names = {field.get('name') for field in node.findall('field')}
            self.assertTrue({'forecast_final_cost', 'actual_cost', 'forecast_margin', 'revised_budget'}.issubset(names))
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
