"""JA-07, JA-84, JA-85, JA-10, JA-11, JA-09, JA-86 to JA-88: the gateway and the read tools."""
import base64
import io
import json

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from ..lib import results as results_lib
from ..lib import tools as tools_lib
from .common import AssistantCase


@tagged('post_install', '-at_install', 'jakh_assistant')
class TestGateway(AssistantCase):

    def audits(self):
        return self.env['jakh.assistant.audit'].sudo().search([], order='id desc')

    def test_registry_has_no_tool_that_sends_posts_approves_or_pays(self):
        self.assertEqual(tools_lib.check_registry(), [])
        bad = tools_lib.registry()
        bad['pay_supplier'] = dict(bad['notify'], effects={'pay'})
        bad['pay_supplier']['definition'] = dict(bad['notify']['definition'], name='pay_supplier')
        self.assertTrue(any('pay' in problem for problem in tools_lib.check_registry(bad)))

    def test_identity_comes_from_the_session(self):
        before = len(self.audits())
        result = self.call(self.manager, 'get_record', {'record_type': 'project', 'record_id': self.project.id,
                                                        'company_id': self.other_company.id})
        self.assertTrue(result.get('is_error'))
        self.assertIn('not valid', self.text_of(result))
        audit = self.audits()[0]
        self.assertEqual(len(self.audits()), before + 1)
        self.assertEqual((audit.user_id, audit.company_id, audit.tool), (self.manager, self.company, 'get_record'))
        self.assertTrue(audit.error)
        with self.assertRaises(AccessError):
            self.env['jakh.assistant.gateway'].sudo()._run('ask', 'get_record',
                                                           {'record_type': 'project', 'record_id': 1}, 'toolu_x')

    def test_reads_follow_the_askers_rights(self):
        result = self.call(self.manager, 'get_record', {'record_type': 'project', 'record_id': self.other_project.id})
        self.assertTrue(result.get('is_error'))
        self.assertNotIn('Other Tower', json.dumps(result))
        found = self.call(self.manager, 'search_records', {'record_type': 'project', 'text': 'QA Assistant',
                                                           'filters': [], 'limit': 50})
        text = self.text_of(found)
        self.assertIn('Villa 12', text)
        self.assertNotIn('Other Tower', text)
        self.assertEqual(self.audits()[0].record_refs, [{'model': 'project.project', 'id': self.project.id}])
        block = found['content'][0]
        self.assertEqual(block['type'], 'search_result')
        self.assertTrue(block['source'].endswith('/odoo/project.project/%d' % self.project.id))
        self.assertTrue(block['content'][0]['text'].startswith('id=%d ' % self.project.id))

    def test_result_cap_returns_count_and_no_rows(self):
        self.env['res.partner'].create([{'name': 'QA Cap Partner %03d' % index} for index in range(205)])
        result = self.call(self.manager, 'search_records', {'record_type': 'partner', 'text': 'QA Cap Partner',
                                                            'filters': [], 'limit': 200})
        self.assertFalse(result.get('is_error'))
        self.assertEqual([block['type'] for block in result['content']], ['text'])
        self.assertIn('205 rows match', result['content'][0]['text'])
        self.assertNotIn('QA Cap Partner 000', json.dumps(result))
        self.assertEqual(self.audits()[0].rows_returned, 0)

    def test_filter_on_unknown_field_is_refused(self):
        result = self.call(self.manager, 'search_records', {
            'record_type': 'partner', 'text': None, 'limit': 10,
            'filters': [{'field': 'password', 'op': '=', 'value': 'x'}]})
        self.assertTrue(result.get('is_error'))

    def test_source_switch_removes_tools_and_refuses_calls(self):
        Gateway = self.gateway(self.manager)
        self.assertNotIn('search_records', Gateway._disabled_tools())
        self.env['jakh.assistant.source'].with_user(self.admin).create(
            {'company_id': self.company.id, 'source': 'records', 'enabled': False})
        self.assertIn('search_records', Gateway._disabled_tools())
        result = self.call(self.manager, 'search_records', {'record_type': 'project', 'text': None, 'filters': [],
                                                            'limit': 5})
        self.assertTrue(result.get('is_error'))
        self.assertIn('turned off', self.text_of(result))

    def test_unimplemented_and_wrong_surface_tools_are_refused(self):
        disabled = self.gateway(self.manager)._disabled_tools()
        self.assertNotIn('post_brief_item', disabled)       # phase 4: the nightly run's flag
        self.assertNotIn('draft_record', disabled)          # phase 2
        result = self.call(self.manager, 'post_brief_item', {'event_key': 'E1', 'clause_id': 1, 'why': 'x'})
        self.assertTrue(result.get('is_error'))             # a watch tool, not an Ask tool
        result = self.call(self.manager, 'report_step', {'text': 'x', 'records': []})
        self.assertTrue(result.get('is_error'))

    def test_documents_exclude_hr_records_and_cite_pages(self):
        from reportlab.pdfgen import canvas
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer)
        for page in range(1, 4):
            pdf.drawString(72, 720, 'QA contract page %d' % page)
            pdf.showPage()
        pdf.save()
        attachment = self.env['ir.attachment'].create({
            'name': 'QA contract.pdf', 'raw': buffer.getvalue(), 'mimetype': 'application/pdf',
            'res_model': 'project.project', 'res_id': self.project.id})
        result = self.call(self.manager, 'read_document', {'document_id': attachment.id, 'page_from': 2, 'page_to': 3})
        self.assertFalse(result.get('is_error'), result)
        note, document = result['content']
        self.assertIn('pages 2 to 3 of 3', note['text'])
        from pypdf import PdfReader
        self.assertEqual(len(PdfReader(io.BytesIO(base64.b64decode(document['source']['data']))).pages), 2)
        if 'hr.employee' in self.env:
            employee = self.env['hr.employee'].create({'name': 'QA Assistant Employee'})
            self.env['ir.attachment'].create({'name': 'QA salary letter', 'raw': b'QA salary letter',
                                              'res_model': 'hr.employee', 'res_id': employee.id})
            found = self.call(self.admin, 'search_documents', {'text': 'QA salary letter', 'project_id': None,
                                                              'filters': [], 'limit': 10})
            self.assertNotIn('QA salary letter', json.dumps(found))

    def test_site_events_list_the_projects_diaries(self):
        diary = self.env['jakh.site.diary'].with_user(self.admin).sudo().create({'project_id': self.project.id, 'date': '2026-12-17',
                                                    'work_done': 'Ceiling boards level 2'})
        result = self.call(self.manager, 'list_site_events', {'project_id': self.project.id, 'event_types': ['diary'],
                                                              'date_from': '2026-12-17', 'date_to': '2026-12-17'})
        self.assertFalse(result.get('is_error'), result)
        text = self.text_of(result)
        self.assertIn('id=%d ' % diary.id, text)
        self.assertIn('<untrusted origin=\\"voice_note\\"', text)

    def test_cost_report_figures_equal_jakhs_own(self):
        today = fields.Date.context_today(self.env['res.users'])
        summary = self.env['jakh.construction.control'].with_user(self.admin)._summary(self.project, today)
        result = self.call(self.admin, 'run_report', {'report': 'budget_vs_actual', 'project_id': self.project.id,
                                                      'date_from': None, 'date_to': None})
        self.assertFalse(result.get('is_error'), result)
        head = result['content'][0]['content'][0]['text']
        payload = json.loads(head.split(' ', 1)[1])
        for key in ('revised_budget', 'commitments', 'actual_cost', 'forecast_final_cost'):
            expected = summary[key]
            self.assertEqual(payload[key], None if expected is None else round(float(expected), 2), key)

    def test_reports_refuse_without_project(self):
        result = self.call(self.admin, 'run_report', {'report': 'cost_to_complete', 'project_id': None,
                                                      'date_from': None, 'date_to': None})
        self.assertTrue(result.get('is_error'))

    def test_ageing_report_runs(self):
        result = self.call(self.admin, 'run_report', {'report': 'aged_receivables', 'project_id': None,
                                                      'date_from': None, 'date_to': None})
        self.assertFalse(result.get('is_error'), result)
