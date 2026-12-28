"""Schedules from P6 and MS Project (30 October 2026): WBS matching, activities, progress."""
from datetime import date

from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.binary import BinaryBytes

from odoo.addons.jakh_operations.models.schedule_import import detect_format, parse_msp_xml, parse_p6_xml, parse_xer, planned_fraction

XER = '\n'.join('\t'.join(row) for row in [
    ['ERMHDR', '19.12', '2026-10-01', 'Project', 'admin', 'Planner', 'dbxDatabaseNoName', 'Project Management', 'AED'],
    ['%T', 'PROJECT'], ['%F', 'proj_id', 'proj_short_name', 'last_recalc_date'], ['%R', '7', 'MARINA', '2026-10-01 00:00'],
    ['%T', 'PROJWBS'], ['%F', 'wbs_id', 'proj_id', 'parent_wbs_id', 'proj_node_flag', 'wbs_short_name', 'wbs_name'],
    ['%R', '100', '7', '', 'Y', 'MARINA', 'Marina Gate'],
    ['%R', '101', '7', '100', 'N', 'SCH-01', 'Substructure'],
    ['%R', '102', '7', '100', 'N', 'SCH-02', 'Superstructure'],
    ['%R', '103', '7', '102', 'N', 'L1', 'Level 1 frame'],
    ['%T', 'TASK'], ['%F', 'task_id', 'proj_id', 'wbs_id', 'task_code', 'task_name', 'task_type', 'status_code', 'complete_pct_type',
                     'phys_complete_pct', 'target_drtn_hr_cnt', 'remain_drtn_hr_cnt', 'target_start_date', 'target_end_date',
                     'act_start_date', 'act_end_date', 'early_start_date', 'early_end_date', 'total_float_hr_cnt'],
    ['%R', '1', '7', '101', 'A1000', 'Excavation', 'TT_Task', 'TK_Complete', 'CP_Phys', '100', '80', '0', '2026-09-01 08:00', '2026-09-10 17:00',
     '2026-09-01 08:00', '2026-09-12 17:00', '', '', '0'],
    ['%R', '2', '7', '101', 'A1010', 'Raft foundation', 'TT_Task', 'TK_Active', 'CP_Phys', '50', '160', '80', '2026-09-11 08:00', '2026-10-10 17:00',
     '2026-09-14 08:00', '', '2026-10-02 08:00', '2026-10-14 17:00', '-16'],
    ['%R', '3', '7', '103', 'A2000', 'Level 1 columns', 'TT_Task', 'TK_NotStart', 'CP_Phys', '0', '80', '80', '2026-10-11 08:00', '2026-10-20 17:00',
     '', '', '2026-10-15 08:00', '2026-10-24 17:00', '40'],
    ['%T', 'TASKPRED'], ['%F', 'task_pred_id', 'task_id', 'pred_task_id', 'pred_type', 'lag_hr_cnt'], ['%R', '9', '2', '1', 'PR_FS', '16'],
    ['%E'],
])

P6_XML = b'''<?xml version="1.0" encoding="UTF-8"?>
<APIBusinessObjects xmlns="http://xmlns.oracle.com/Primavera/P6/V19.12/API/BusinessObjects">
  <Project><ObjectId>7</ObjectId><Id>MARINA</Id><Name>Marina Gate</Name><DataDate>2026-10-01T00:00:00</DataDate>
    <WBS><ObjectId>101</ObjectId><ParentObjectId>7</ParentObjectId><Code>SCH-01</Code><Name>Substructure</Name></WBS>
    <Activity><ObjectId>1</ObjectId><Id>A1000</Id><Name>Excavation</Name><WBSObjectId>101</WBSObjectId><Status>Completed</Status>
      <PlannedStartDate>2026-09-01T08:00:00</PlannedStartDate><PlannedFinishDate>2026-09-10T17:00:00</PlannedFinishDate>
      <PlannedDuration>80</PlannedDuration><PhysicalPercentComplete>1</PhysicalPercentComplete><TotalFloat>0</TotalFloat></Activity>
    <Activity><ObjectId>2</ObjectId><Id>A1010</Id><Name>Raft foundation</Name><WBSObjectId>101</WBSObjectId><Status>In Progress</Status>
      <PlannedStartDate>2026-09-11T08:00:00</PlannedStartDate><PlannedFinishDate>2026-10-10T17:00:00</PlannedFinishDate>
      <FinishDate>2026-10-14T17:00:00</FinishDate><PlannedDuration>160</PlannedDuration><PhysicalPercentComplete>0.5</PhysicalPercentComplete>
      <TotalFloat>-16</TotalFloat></Activity>
    <Relationship><PredecessorActivityObjectId>1</PredecessorActivityObjectId><SuccessorActivityObjectId>2</SuccessorActivityObjectId>
      <Type>Finish to Start</Type><Lag>0</Lag></Relationship>
  </Project>
</APIBusinessObjects>'''

MSP_XML = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Project xmlns="http://schemas.microsoft.com/project"><Name>Marina Gate</Name><StatusDate>2026-10-01T08:00:00</StatusDate>
  <Tasks>
    <Task><UID>0</UID><ID>0</ID><Name>Marina Gate</Name><OutlineNumber>0</OutlineNumber><Summary>1</Summary></Task>
    <Task><UID>1</UID><ID>1</ID><Name>Substructure</Name><WBS>SCH-01</WBS><OutlineNumber>1</OutlineNumber><OutlineLevel>1</OutlineLevel><Summary>1</Summary></Task>
    <Task><UID>2</UID><ID>2</ID><Name>Excavation</Name><WBS>1.1</WBS><OutlineNumber>1.1</OutlineNumber><OutlineLevel>2</OutlineLevel><Summary>0</Summary>
      <Start>2026-09-01T08:00:00</Start><Finish>2026-09-12T17:00:00</Finish><Duration>PT80H0M0S</Duration><PercentComplete>100</PercentComplete>
      <Baseline><Number>0</Number><Start>2026-09-01T08:00:00</Start><Finish>2026-09-10T17:00:00</Finish></Baseline></Task>
    <Task><UID>3</UID><ID>3</ID><Name>Raft foundation</Name><WBS>1.2</WBS><OutlineNumber>1.2</OutlineNumber><OutlineLevel>2</OutlineLevel><Summary>0</Summary>
      <Start>2026-09-14T08:00:00</Start><Finish>2026-10-14T17:00:00</Finish><Duration>PT160H0M0S</Duration><PercentComplete>50</PercentComplete>
      <Critical>1</Critical><Baseline><Number>0</Number><Start>2026-09-11T08:00:00</Start><Finish>2026-10-10T17:00:00</Finish></Baseline>
      <PredecessorLink><PredecessorUID>2</PredecessorUID><Type>1</Type><LinkLag>9600</LinkLag></PredecessorLink></Task>
  </Tasks>
</Project>'''


@tagged('post_install', '-at_install', 'jakh')
class TestScheduleImport(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.manager = new_test_user(cls.env, login='jakh.schedule.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'Marina schedule', 'company_id': cls.env.company.id})
        cls.substructure = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Substructure', 'code': 'SCH-01', 'project_id': cls.project.id,
                                                                               'budget_amount': 1000})
        cls.substructure.action_release()

    def upload(self, content, filename, **values):
        return self.env['jakh.schedule.import'].with_user(self.manager).create({
            'project_id': self.project.id, 'file': BinaryBytes(content), 'filename': filename, **values})

    def test_parsers_read_the_same_schedule_from_each_format(self):
        xer = parse_xer(XER)
        self.assertEqual(xer['data_date'], date(2026, 10, 1))
        self.assertEqual(sorted(code for code, _name, _parent in xer['nodes'].values()), ['SCH-01', 'SCH-02', 'SCH-02.L1'])
        raft = next(item for item in xer['activities'] if item['code'] == 'A1010')
        self.assertEqual((raft['percent'], raft['duration'], raft['critical'], raft['predecessors']), (50, 20, True, 'A1000 FS+2d'))
        self.assertEqual(raft['finish'], date(2026, 10, 14))
        p6 = parse_p6_xml(P6_XML)
        raft = next(item for item in p6['activities'] if item['code'] == 'A1010')
        self.assertEqual((raft['percent'], raft['critical'], raft['predecessors'], p6['data_date']), (50, True, 'A1000 FS', date(2026, 10, 1)))
        msp = parse_msp_xml(MSP_XML)
        raft = next(item for item in msp['activities'] if item['code'] == '1.2')
        self.assertEqual((raft['percent'], raft['duration'], raft['critical'], raft['planned_finish']), (50, 20, True, date(2026, 10, 10)))
        self.assertEqual(raft['predecessors'], '1.1 FS+2d')
        self.assertEqual([detect_format('a.xer', XER.encode()), detect_format('a.xml', P6_XML), detect_format('b.xml', MSP_XML)], ['xer', 'p6xml', 'msp'])
        self.assertEqual(planned_fraction(date(2026, 9, 1), date(2026, 9, 10), date(2026, 9, 5)), 0.5)
        with self.assertRaises(UserError):
            parse_p6_xml(b'<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><Project>&e;</Project>')

    def test_a_p6_schedule_matches_and_creates_wbs_lines_and_prepares_progress(self):
        schedule = self.upload(XER.encode(), 'marina.xer')
        schedule.action_check()
        self.assertEqual((schedule.state, schedule.file_format, schedule.data_date), ('checked', 'xer', date(2026, 10, 1)))
        self.assertIn((
            '1 عقد تطابق بنود هيكل تجزئة العمل'
            if self.env.lang == 'ar_001' else
            '1 WBS nodes match'), schedule.summary)
        schedule.action_apply()
        lines = self.env['jakh.wbs'].search([('project_id', '=', self.project.id)])
        self.assertEqual(sorted(lines.mapped('code')), ['SCH-01', 'SCH-02', 'SCH-02.L1'])
        level1 = lines.filtered(lambda line: line.code == 'SCH-02.L1')
        self.assertEqual((level1.state, level1.parent_id.code), ('draft', 'SCH-02'))
        activities = self.env['jakh.schedule.activity'].search([('project_id', '=', self.project.id)])
        self.assertEqual(len(activities), 3)
        raft = activities.filtered(lambda row: row.code == 'A1010')
        self.assertEqual((raft.wbs_id, raft.status, raft.finish_variance, raft.critical), (self.substructure, 'in_progress', 4, True))
        progress = schedule.progress_ids
        self.assertEqual(progress.wbs_id, self.substructure, 'Only released WBS lines get progress')
        # (100 x 10 days + 50 x 20 days) / 30 days = 66.67%; planned at 1 October: (10 + 20 x 21/30) / 30.
        self.assertAlmostEqual(progress.progress_percent, 66.6667, places=3)
        self.assertAlmostEqual(progress.earned_value, 666.67, places=2)
        self.assertAlmostEqual(progress.planned_value, 800.0, places=2)
        self.assertEqual((progress.state, progress.source_system, progress.forecast_finish), ('draft', 'p6', date(2026, 10, 14)))
        progress.action_submit(); progress.action_accept()
        self.assertEqual(progress.state, 'accepted')
        with self.assertRaises(UserError):
            schedule.write({'data_date': date(2026, 11, 1)})

    def test_apply_needs_a_checked_file_and_numbers_never_match_by_last_segment(self):
        schedule = self.upload(XER.encode(), 'marina.xer')
        with self.assertRaises(UserError):
            schedule.action_apply()
        numbered = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'One', 'code': '1', 'project_id': self.project.id})
        nodes = {'a': ('2.1', 'Other', None), 'b': ('MAR.SCH-01', 'Nested', None)}
        matched = schedule._match({'nodes': nodes})
        self.assertEqual((matched['a'], matched['b']), (False, self.substructure))
        self.assertTrue(numbered)

    def test_the_next_update_refreshes_activities_and_archives_removed_ones(self):
        first = self.upload(XER.encode(), 'marina.xer')
        first.action_check(); first.action_apply()
        update = self.upload(MSP_XML, 'marina.xml', create_missing_wbs=False, create_progress=False)
        update.action_check(); update.action_apply()
        Activity = self.env['jakh.schedule.activity']
        self.assertEqual(sorted(Activity.search([('project_id', '=', self.project.id)]).mapped('code')), ['1.1', '1.2'])
        self.assertEqual(Activity.with_context(active_test=False).search_count([('project_id', '=', self.project.id), ('active', '=', False)]), 3)
        self.assertFalse(update.progress_ids)

    def test_the_wbs_exports_as_ms_project_xml(self):
        child = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Raft', 'code': 'SCH-01.1', 'project_id': self.project.id,
                                                                     'parent_id': self.substructure.id})
        self.assertTrue(child)
        root = etree.fromstring(self.project._jakh_msp_xml())
        names = root.findall('.//{http://schemas.microsoft.com/project}Task/{http://schemas.microsoft.com/project}Name')
        self.assertEqual([name.text for name in names], ['Substructure', 'Raft'])
        parsed = parse_msp_xml(self.project._jakh_msp_xml())
        self.assertEqual([code for code, _name, _parent in parsed['nodes'].values()], ['SCH-01'])
        action = self.project.with_user(self.manager).action_jakh_export_wbs()
        self.assertTrue(action['url'].startswith('/web/content/'))
