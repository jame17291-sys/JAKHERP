"""Findings 1 and 14 of the demo walkthrough of 17 November 2026 (release R43).

1 a tender clarification's question and answer are plain text: markup pasted or imported with them is kept
as its readable text, also for rows saved before (the 20.0.2.9.0 upgrade step); 14 a tender shows one status
at the top of its form, the tender status, and its pipeline stage in the Tender tab.
"""
import importlib.util
from pathlib import Path

from lxml import etree

from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..models.tender import plain_text


@tagged('post_install', '-at_install', 'jakh')
class TestWalkthroughR43(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.estimator = new_test_user(cls.env, login='jakh.r43.estimator', groups='jakh_core.group_estimator', context={'no_reset_password': True})
        cls.lead = cls.env['crm.lead'].with_user(cls.estimator).create({'name': 'R43 podium tender', 'type': 'opportunity', 'jakh_is_tender': True})

    def test_markup_in_questions_and_answers_is_kept_as_text(self):
        Clarification = self.env['jakh.tender.clarification'].with_user(self.estimator)
        row = Clarification.create({'lead_id': self.lead.id, 'question': '<p>Confirm the air/water-test standard and phased delivery access.</p>'})
        self.assertEqual(row.question, 'Confirm the air/water-test standard and phased delivery access.')
        row.write({'response': '<p>Use <b>AAMA 501.1</b>.</p><p>Access from gate 3.</p>'})
        self.assertNotIn('<', row.response)
        self.assertIn('AAMA 501.1', row.response)
        self.assertIn('Access from gate 3.', row.response)
        self.assertEqual(row.state, 'answered')
        typed = Clarification.create({'lead_id': self.lead.id, 'question': 'Is clause 3 < clause 4 in priority? Use A>B order.'})
        self.assertEqual(typed.question, 'Is clause 3 < clause 4 in priority? Use A>B order.', 'text without markup is kept as typed')
        self.assertEqual(plain_text(False), False)
        self.assertEqual(plain_text('<br/>'), '')

    def test_the_upgrade_step_cleans_rows_saved_before(self):
        row = self.env['jakh.tender.clarification'].create({'lead_id': self.lead.id, 'question': 'Placeholder'})
        self.env.flush_all()
        self.env.cr.execute("UPDATE jakh_tender_clarification SET question = %s, response = %s WHERE id = %s",
                            ('<p>Confirm the glass make-up.</p>', 'Plain answer', row.id))
        self.env.invalidate_all()
        path = Path(__file__).resolve().parents[1] / 'migrations/20.0.2.9.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_estimate_r43_migration', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, '20.0.2.8.0')
        self.env.invalidate_all()
        self.assertEqual((row.question, row.response), ('Confirm the glass make-up.', 'Plain answer'))

    def test_a_tender_shows_its_tender_status_at_the_top(self):
        arch = etree.fromstring(self.env['crm.lead'].get_view(self.env.ref('crm.crm_lead_view_form').id, 'form')['arch'])
        status = arch.xpath("//header/field[@name='jakh_tender_status']")
        self.assertEqual(len(status), 1)
        self.assertEqual(status[0].get('widget'), 'statusbar')
        stage = arch.xpath("//header/field[@name='stage_id']")[0]
        self.assertIn('jakh_is_tender', stage.get('invisible'))
        self.assertTrue(arch.xpath("//page[@name='jakh_tender']//field[@name='stage_id']"), 'the pipeline stage is still on the tender')
