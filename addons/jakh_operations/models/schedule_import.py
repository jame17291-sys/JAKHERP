"""Schedules from Primavera P6 and Microsoft Project (30 October 2026).

A planner uploads the schedule exported from P6 (XER or P6 XML) or MS Project (XML). JAKH
reads its WBS and activities: schedule WBS nodes are matched to the project's WBS lines by
code (missing ones can be created as draft lines), activities are kept in the project's
schedule register, and each released WBS line gets a draft progress update (progress and
planned progress at the data date, weighted by duration, valued on the WBS budget). Those
updates follow the usual validate and accept steps before they reach earned value.

The project's WBS can be exported as MS Project XML, which both MS Project and P6 import, so
a schedule can start from the budgeted WBS.
"""
from datetime import date, datetime

from lxml import etree

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools import float_round

from .procurement import lock_records, require_role

PLANNERS = ['group_manager', 'group_project_manager', 'group_planner']
FORMATS = [('xer', 'Primavera P6 XER'), ('p6xml', 'Primavera P6 XML'), ('msp', 'MS Project XML')]
MAX_BYTES = 20 * 1024 * 1024
MAX_ACTIVITIES = 20000


def _date(value):
    """A schedule date ('2026-10-01 08:00', '2026-10-01T08:00:00') as a date, or None."""
    value = (value or '').strip()
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace('T', ' ')[:19]).date()
    except ValueError:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None


def _number(value, default=0.0):
    try:
        return float(str(value).strip()) if value not in (None, '') else default
    except ValueError:
        return default


def _activity(code, name, wbs_key, **values):
    return {'code': (code or '').strip()[:64], 'name': (name or code or '').strip()[:255], 'wbs_key': wbs_key, **values}


def parse_xer(text):
    """{'data_date', 'nodes': {key: (code, name, parent key)}, 'activities': [...]} from a P6 XER export."""
    tables, current, columns = {}, None, None
    for line in text.splitlines():
        parts = line.rstrip('\r').split('\t')
        if parts[0] == '%T' and len(parts) > 1:
            current, columns = parts[1].strip(), None
            tables.setdefault(current, [])
        elif parts[0] == '%F':
            columns = [part.strip() for part in parts[1:]]
        elif parts[0] == '%R' and current and columns:
            tables[current].append(dict(zip(columns, parts[1:])))
    projects = tables.get('PROJECT', [])
    tasks = tables.get('TASK', [])
    if not projects or 'PROJWBS' not in tables:
        raise UserError(_('This is not a P6 XER export with a project and its WBS.'))
    # An XER can hold several projects: take the one with the most activities.
    counts = {row.get('proj_id'): 0 for row in projects}
    for task in tasks:
        counts[task.get('proj_id')] = counts.get(task.get('proj_id'), 0) + 1
    project = max(projects, key=lambda row: counts.get(row.get('proj_id'), 0))
    proj_id = project.get('proj_id')
    rows = {row['wbs_id']: row for row in tables['PROJWBS'] if row.get('proj_id') == proj_id and row.get('wbs_id')}
    root = {key for key, row in rows.items() if row.get('proj_node_flag') == 'Y'}
    nodes = {}
    for key, row in rows.items():
        if key in root:
            continue
        parts, cursor, seen = [], row, set()
        while cursor and cursor['wbs_id'] not in root and cursor['wbs_id'] not in seen:
            seen.add(cursor['wbs_id'])
            parts.insert(0, (cursor.get('wbs_short_name') or '').strip())
            cursor = rows.get(cursor.get('parent_wbs_id'))
        parent = row.get('parent_wbs_id')
        nodes[key] = ('.'.join(part for part in parts if part), (row.get('wbs_name') or '').strip(), parent if parent in rows and parent not in root else None)
    codes = {task.get('task_id'): task.get('task_code') for task in tasks}
    links = {}
    for link in tables.get('TASKPRED', []):
        lag = _number(link.get('lag_hr_cnt')) / 8
        kind = (link.get('pred_type') or 'PR_FS').replace('PR_', '')
        text_link = '%s %s%s' % (codes.get(link.get('pred_task_id'), '?'), kind, ('%+gd' % lag) if lag else '')
        links.setdefault(link.get('task_id'), []).append(text_link)
    activities = []
    for task in tasks:
        if task.get('proj_id') != proj_id or task.get('task_type') in ('TT_WBS', 'TT_LOE'):
            continue
        status = task.get('status_code')
        target = _number(task.get('target_drtn_hr_cnt'))
        if status == 'TK_Complete':
            percent = 100.0
        elif task.get('complete_pct_type') == 'CP_Drtn' and target:
            percent = max(0.0, min(100.0, (1 - _number(task.get('remain_drtn_hr_cnt')) / target) * 100))
        else:
            percent = _number(task.get('phys_complete_pct'))
        start = _date(task.get('act_start_date')) or _date(task.get('early_start_date')) or _date(task.get('target_start_date'))
        finish = _date(task.get('act_end_date')) or _date(task.get('early_end_date')) or _date(task.get('target_end_date'))
        float_days = _number(task.get('total_float_hr_cnt'), None)
        float_days = float_days / 8 if float_days is not None else None
        activities.append(_activity(
            task.get('task_code'), task.get('task_name'), task.get('wbs_id') if task.get('wbs_id') in nodes else None,
            planned_start=_date(task.get('target_start_date')), planned_finish=_date(task.get('target_end_date')),
            start=start, finish=finish, actual_start=_date(task.get('act_start_date')), actual_finish=_date(task.get('act_end_date')),
            percent=percent, duration=target / 8, total_float=float_days,
            critical=float_days is not None and float_days <= 0 and status != 'TK_Complete',
            milestone=task.get('task_type') in ('TT_Mile', 'TT_FinMile'), predecessors=', '.join(links.get(task.get('task_id'), []))))
    data_date = _date(project.get('last_recalc_date')) or _date(project.get('next_data_date'))
    return {'data_date': data_date, 'nodes': nodes, 'activities': activities,
            'name': (project.get('proj_short_name') or '').strip()}


def _xml(data):
    if b'<!DOCTYPE' in data[:65536].upper() or b'<!ENTITY' in data[:65536].upper():
        raise UserError(_('Schedule files with document type or entity declarations are not accepted.'))
    parser = etree.XMLParser(resolve_entities=False, no_network=True, remove_comments=True, huge_tree=False)
    try:
        return etree.fromstring(data, parser)
    except etree.XMLSyntaxError as error:
        raise UserError(_('The schedule file is not valid XML: %s', error)) from error


def _children(element, name):
    return [child for child in element if isinstance(child.tag, str) and etree.QName(child).localname == name]


def _text(element, name):
    found = _children(element, name)
    return (found[0].text or '').strip() if found else ''


def parse_p6_xml(data):
    root = _xml(data)
    projects = [element for element in root.iter() if isinstance(element.tag, str) and etree.QName(element).localname == 'Project']
    if not projects:
        raise UserError(_('This is not a P6 XML export with a project.'))
    project = max(projects, key=lambda element: len(_children(element, 'Activity')))
    project_key = _text(project, 'ObjectId')
    wbs = {_text(node, 'ObjectId'): node for node in _children(project, 'WBS')}
    nodes = {}
    for key, node in wbs.items():
        parts, cursor, seen = [], node, set()
        while cursor is not None and _text(cursor, 'ObjectId') not in seen:
            seen.add(_text(cursor, 'ObjectId'))
            parts.insert(0, _text(cursor, 'Code'))
            cursor = wbs.get(_text(cursor, 'ParentObjectId'))
        parent = _text(node, 'ParentObjectId')
        nodes[key] = ('.'.join(part for part in parts if part), _text(node, 'Name'), parent if parent in wbs and parent != project_key else None)
    raw = _children(project, 'Activity')
    percents = [_number(_text(element, 'PhysicalPercentComplete') or _text(element, 'PercentComplete')) for element in raw]
    scale = 100.0 if percents and max(percents) <= 1.0 else 1.0
    codes = {_text(element, 'ObjectId'): _text(element, 'Id') for element in raw}
    links = {}
    for link in _children(project, 'Relationship') + _children(root, 'Relationship'):
        successor = _text(link, 'SuccessorActivityObjectId')
        if successor in codes:
            kind = ''.join(word[0] for word in _text(link, 'Type').split() if word[0].isupper()) or 'FS'
            lag = _number(_text(link, 'Lag')) / 8
            links.setdefault(successor, []).append('%s %s%s' % (codes.get(_text(link, 'PredecessorActivityObjectId'), '?'), kind,
                                                                ('%+gd' % lag) if lag else ''))
    activities = []
    for element, percent in zip(raw, percents):
        if _text(element, 'Type') in ('WBS Summary', 'Level of Effort'):
            continue
        status = _text(element, 'Status')
        float_hours = _text(element, 'TotalFloat')
        float_days = _number(float_hours) / 8 if float_hours else None
        activities.append(_activity(
            _text(element, 'Id'), _text(element, 'Name'), _text(element, 'WBSObjectId') if _text(element, 'WBSObjectId') in nodes else None,
            planned_start=_date(_text(element, 'PlannedStartDate')), planned_finish=_date(_text(element, 'PlannedFinishDate')),
            start=_date(_text(element, 'ActualStartDate') or _text(element, 'StartDate') or _text(element, 'PlannedStartDate')),
            finish=_date(_text(element, 'ActualFinishDate') or _text(element, 'FinishDate') or _text(element, 'PlannedFinishDate')),
            actual_start=_date(_text(element, 'ActualStartDate')), actual_finish=_date(_text(element, 'ActualFinishDate')),
            percent=100.0 if status == 'Completed' else min(100.0, percent * scale),
            duration=_number(_text(element, 'PlannedDuration')) / 8, total_float=float_days,
            critical=float_days is not None and float_days <= 0 and status != 'Completed',
            milestone='Milestone' in _text(element, 'Type'), predecessors=', '.join(links.get(_text(element, 'ObjectId'), []))))
    return {'data_date': _date(_text(project, 'DataDate')), 'nodes': nodes, 'activities': activities, 'name': _text(project, 'Id')}


def _msp_hours(value):
    """MS Project durations: PT16H0M0S."""
    value = (value or '').upper()
    if not value.startswith('PT'):
        return 0.0
    hours = minutes = 0.0
    number = ''
    for char in value[2:]:
        if char.isdigit() or char == '.':
            number += char
        else:
            amount = _number(number)
            hours += amount if char == 'H' else 0
            minutes += amount if char == 'M' else 0
            number = ''
    return hours + minutes / 60


def parse_msp_xml(data):
    root = _xml(data)
    if etree.QName(root).localname != 'Project':
        raise UserError(_('This is not an MS Project XML file.'))
    tasks = [task for container in _children(root, 'Tasks') for task in _children(container, 'Task')]
    by_outline, summaries = {}, {}
    for task in tasks:
        if _text(task, 'UID') == '0' or _text(task, 'IsNull') == '1':
            continue
        by_outline[_text(task, 'OutlineNumber')] = task
        if _text(task, 'Summary') == '1':
            summaries[_text(task, 'OutlineNumber')] = task
    def parent_of(outline):
        while '.' in outline:
            outline = outline.rsplit('.', 1)[0]
            if outline in summaries:
                return outline
        return None
    nodes = {outline: (_text(task, 'WBS') or outline, _text(task, 'Name'), parent_of(outline)) for outline, task in summaries.items()}
    codes = {_text(task, 'UID'): (_text(task, 'WBS') or _text(task, 'ID')) for task in tasks}
    kinds = {'0': 'FF', '1': 'FS', '2': 'SF', '3': 'SS'}
    activities = []
    for outline, task in by_outline.items():
        if outline in summaries:
            continue
        baseline = next((item for item in _children(task, 'Baseline') if _text(item, 'Number') in ('', '0')), None)
        links = []
        for link in _children(task, 'PredecessorLink'):
            lag = _number(_text(link, 'LinkLag')) / 600 / 8  # tenths of minutes
            links.append('%s %s%s' % (codes.get(_text(link, 'PredecessorUID'), '?'), kinds.get(_text(link, 'Type'), 'FS'), ('%+gd' % lag) if lag else ''))
        activities.append(_activity(
            _text(task, 'WBS') or _text(task, 'ID'), _text(task, 'Name'), parent_of(outline),
            planned_start=_date(_text(baseline, 'Start')) if baseline is not None else _date(_text(task, 'Start')),
            planned_finish=_date(_text(baseline, 'Finish')) if baseline is not None else _date(_text(task, 'Finish')),
            start=_date(_text(task, 'ActualStart') or _text(task, 'Start')), finish=_date(_text(task, 'ActualFinish') or _text(task, 'Finish')),
            actual_start=_date(_text(task, 'ActualStart')), actual_finish=_date(_text(task, 'ActualFinish')),
            percent=_number(_text(task, 'PercentComplete')), duration=_msp_hours(_text(task, 'Duration')) / 8, total_float=None,
            critical=_text(task, 'Critical') == '1' and _number(_text(task, 'PercentComplete')) < 100,
            milestone=_text(task, 'Milestone') == '1', predecessors=', '.join(links)))
    return {'data_date': _date(_text(root, 'StatusDate')), 'nodes': nodes, 'activities': activities, 'name': _text(root, 'Name')}


def detect_format(filename, data):
    head = data[:4096].lstrip()
    if head.startswith(b'ERMHDR') or (filename or '').lower().endswith('.xer'):
        return 'xer'
    if b'schemas.microsoft.com/project' in head:
        return 'msp'
    if b'APIBusinessObjects' in head or b'Primavera' in head:
        return 'p6xml'
    return False


def parse_schedule(file_format, data):
    if file_format == 'xer':
        for encoding in ('utf-8-sig', 'cp1252', 'latin-1'):
            try:
                return parse_xer(data.decode(encoding))
            except UnicodeDecodeError:
                continue
    if file_format == 'p6xml':
        return parse_p6_xml(data)
    if file_format == 'msp':
        return parse_msp_xml(data)
    raise UserError(_('Upload a P6 XER, P6 XML or MS Project XML file.'))


def planned_fraction(start, finish, day):
    if not start or not finish or not day:
        return 0.0
    if day >= finish:
        return 1.0
    if day < start:
        return 0.0
    return min(1.0, ((day - start).days + 1) / ((finish - start).days + 1))


class ScheduleActivity(models.Model):
    _name = 'jakh.schedule.activity'
    _rec_names_search = ['code', 'name']  # people type codes in pickers and search
    _description = 'Schedule activity'
    _order = 'project_id, start, code'

    project_id = fields.Many2one('project.project', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', index=True, ondelete='set null')
    schedule_wbs = fields.Char(string='Schedule WBS')
    code = fields.Char(string='Activity ID', required=True)
    name = fields.Char(required=True)
    planned_start = fields.Date()
    planned_finish = fields.Date()
    start = fields.Date()
    finish = fields.Date()
    actual_start = fields.Date()
    actual_finish = fields.Date()
    duration = fields.Float(string='Duration (days)', digits=(16, 2))
    percent_complete = fields.Float(string='% complete', digits=(16, 2))
    total_float = fields.Float(string='Total float (days)', digits=(16, 2))
    critical = fields.Boolean()
    milestone = fields.Boolean()
    predecessors = fields.Char()
    status = fields.Selection([('not_started', 'Not started'), ('in_progress', 'In progress'), ('complete', 'Complete')],
                              compute='_compute_status', store=True)
    finish_variance = fields.Integer(string='Finish variance (days)', compute='_compute_status', store=True,
                                     help='Current finish minus planned finish: positive is late.')
    import_id = fields.Many2one('jakh.schedule.import', string='Imported by', readonly=True, ondelete='set null')
    active = fields.Boolean(default=True)

    _one_code = models.UniqueIndex('(project_id, code)', 'An activity ID appears once per project schedule.')

    @api.depends('percent_complete', 'actual_start', 'finish', 'planned_finish')
    def _compute_status(self):
        for row in self:
            row.status = 'complete' if row.percent_complete >= 100 else 'in_progress' if row.percent_complete > 0 or row.actual_start else 'not_started'
            row.finish_variance = (row.finish - row.planned_finish).days if row.finish and row.planned_finish else 0


class ScheduleImport(models.Model):
    _name = 'jakh.schedule.import'
    _description = 'Schedule import from P6 or MS Project'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'create_date desc, id desc'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: _('New'))
    project_id = fields.Many2one('project.project', required=True, index=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    file = fields.Binary(string='Schedule file', attachment=True, required=True, copy=False)
    filename = fields.Char()
    file_format = fields.Selection(FORMATS, string='Format', readonly=True)
    data_date = fields.Date(string='Data date', help='The schedule status date. Progress is measured at this date.')
    create_missing_wbs = fields.Boolean(string='Create missing WBS lines', default=True,
                                        help='Schedule WBS nodes without a matching WBS code become draft WBS lines of the project.')
    create_progress = fields.Boolean(string='Prepare progress updates', default=True,
                                     help='One draft progress update per released WBS line, for validation and acceptance.')
    state = fields.Selection([('draft', 'Draft'), ('checked', 'Checked'), ('applied', 'Applied')], default='draft', required=True,
                             readonly=True, tracking=True, string='Status')
    summary = fields.Text(readonly=True)
    activity_count = fields.Integer(compute='_compute_counts')
    progress_ids = fields.One2many('jakh.project.schedule.progress', 'schedule_import_id', string='Progress updates', readonly=True)

    def _compute_counts(self):
        for row in self:
            row.activity_count = self.env['jakh.schedule.activity'].search_count([('import_id', '=', row.id)])

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, PLANNERS)
        for values in values_list:
            if values.get('name', _('New')) in (_('New'), 'New', False):
                values['name'] = self.env['ir.sequence'].next_by_code('jakh.schedule.import') or _('New')
        return super().create(values_list)

    def write(self, values):
        require_role(self.env, PLANNERS)
        if self.filtered(lambda row: row.state == 'applied') and set(values) - {'message_main_attachment_id'}:
            raise UserError(_('An applied schedule import cannot change. Import the next schedule update instead.'))
        if set(values) & {'file', 'project_id'}:
            values = {**values, 'state': 'draft', 'summary': False, 'file_format': False}
        return super().write(values)

    def _read(self):
        self.ensure_one()
        data = self.file.content if self.file else b''
        if not data or len(data) > MAX_BYTES:
            raise UserError(_('Upload a schedule file no larger than 20 MiB.'))
        file_format = detect_format(self.filename, data)
        schedule = parse_schedule(file_format, data)
        if len(schedule['activities']) > MAX_ACTIVITIES:
            raise UserError(_('The schedule has more than %s activities.', MAX_ACTIVITIES))
        return file_format, schedule

    def _match(self, schedule):
        """{node key: jakh.wbs or False} by full code. A schedule that nests the project's codes under its own
        nodes (MAR.SUB-01) matches on the last segment only when that segment is a code, not a number, and is
        unique on both sides."""
        lines = self.env['jakh.wbs'].search([('project_id', '=', self.project_id.id)])
        by_code = {(line.code or '').strip().lower(): line for line in lines}
        last = {}
        for code, _name, _parent in schedule['nodes'].values():
            segment = code.lower().rsplit('.', 1)[-1]
            last[segment] = last.get(segment, 0) + 1
        matched = {}
        for key, (code, _name, _parent) in schedule['nodes'].items():
            code = code.lower()
            segment = code.rsplit('.', 1)[-1]
            fallback = by_code.get(segment) if '.' in code and not segment.replace('-', '').isdigit() and last[segment] == 1 else False
            matched[key] = by_code.get(code) or fallback or False
        return matched

    def action_check(self):
        require_role(self.env, PLANNERS)
        for row in self:
            lock_records(row)
            if row.state == 'applied':
                raise UserError(_('An applied schedule import cannot change. Import the next schedule update instead.'))
            file_format, schedule = row._read()
            matched = row._match(schedule)
            activities = schedule['activities']
            missing = [schedule['nodes'][key][0] for key, line in matched.items() if not line]
            text = [_('%(format)s schedule %(name)s: %(nodes)s WBS nodes, %(activities)s activities, %(critical)s critical.',
                      format=dict(FORMATS)[file_format], name=schedule['name'] or row.filename or '', nodes=len(schedule['nodes']),
                      activities=len(activities), critical=len([item for item in activities if item['critical']])),
                    _('%(matched)s WBS nodes match WBS lines of the project; %(missing)s do not.',
                      matched=len(matched) - len(missing), missing=len(missing))]
            if missing:
                text.append(_('Not matched: %s', ', '.join(missing[:15]) + (' …' if len(missing) > 15 else '')))
            if not schedule['data_date']:
                text.append(_('The file has no data date: enter it to prepare progress updates.'))
            super(ScheduleImport, row).write({'file_format': file_format, 'data_date': row.data_date or schedule['data_date'],
                                              'summary': '\n'.join(text), 'state': 'checked'})
        return True

    def action_apply(self):
        require_role(self.env, PLANNERS)
        Wbs, Activity = self.env['jakh.wbs'], self.env['jakh.schedule.activity'].with_context(active_test=False)
        for row in self:
            lock_records(row)
            if row.state == 'applied':
                continue
            if row.state != 'checked':
                raise UserError(_('Check the file before applying it.'))
            row.project_id._jakh_assert_open()
            file_format, schedule = row._read()
            matched = row._match(schedule)
            if row.create_missing_wbs and not all(matched.values()) and not Wbs.has_access('create'):
                raise UserError(_('Only project managers create WBS lines. Clear "Create missing WBS lines" or ask them to apply the import.'))
            if row.create_missing_wbs:
                pending = [key for key, line in matched.items() if not line]
                # Parents before children.
                while pending:
                    ready = [key for key in pending if not schedule['nodes'][key][2] or matched.get(schedule['nodes'][key][2])]
                    if not ready:
                        ready = pending
                    for key in ready:
                        code, name, parent = schedule['nodes'][key]
                        matched[key] = Wbs.create({'project_id': row.project_id.id, 'code': code[:64] or key, 'name': name or code,
                                                   'parent_id': matched.get(parent).id if matched.get(parent) else False})
                        pending.remove(key)
            existing = {activity.code: activity for activity in Activity.search([('project_id', '=', row.project_id.id)])}
            seen = set()
            for item in schedule['activities']:
                if not item['code'] or item['code'] in seen:
                    continue
                seen.add(item['code'])
                wbs = matched.get(item['wbs_key']) if item['wbs_key'] else False
                values = {'project_id': row.project_id.id, 'wbs_id': wbs.id if wbs else False, 'code': item['code'], 'name': item['name'],
                          'schedule_wbs': schedule['nodes'][item['wbs_key']][0] if item['wbs_key'] else False,
                          'planned_start': item['planned_start'], 'planned_finish': item['planned_finish'], 'start': item['start'],
                          'finish': item['finish'], 'actual_start': item['actual_start'], 'actual_finish': item['actual_finish'],
                          'duration': item['duration'], 'percent_complete': item['percent'], 'total_float': item['total_float'] or 0.0,
                          'critical': item['critical'], 'milestone': item['milestone'], 'predecessors': (item['predecessors'] or '')[:255],
                          'import_id': row.id, 'active': True}
                if item['code'] in existing:
                    existing[item['code']].sudo().write(values)
                else:
                    Activity.sudo().create(values)
            stale = [activity for code, activity in existing.items() if code not in seen and activity.active]
            if stale:
                Activity.browse([activity.id for activity in stale]).sudo().write({'active': False})
            progress = row._prepare_progress(schedule, matched, file_format) if row.create_progress else self.env['jakh.project.schedule.progress']
            super(ScheduleImport, row).write({'file_format': file_format, 'state': 'applied',
                                              'data_date': row.data_date or schedule['data_date']})
            row.message_post(body=_('%(activities)s activities in the schedule register; %(progress)s progress updates prepared.',
                                    activities=len(seen), progress=len(progress)))
        return True

    def _prepare_progress(self, schedule, matched, file_format):
        self.ensure_one()
        day = self.data_date or schedule['data_date']
        Progress = self.env['jakh.project.schedule.progress']
        if not day:
            return Progress
        by_wbs = {}
        for item in schedule['activities']:
            wbs = matched.get(item['wbs_key']) if item['wbs_key'] else False
            if wbs and wbs.state == 'released':
                by_wbs.setdefault(wbs, []).append(item)
        Entry = self.env['jakh.project.control.entry'].sudo()
        source = {'xer': 'p6', 'p6xml': 'p6', 'msp': 'msp'}[file_format]
        created = Progress
        for wbs, items in by_wbs.items():
            weights = [max(item['duration'], 0.0) for item in items]
            if not sum(weights):
                weights = [1.0] * len(items)
            total = sum(weights)
            percent = sum(item['percent'] * weight for item, weight in zip(items, weights)) / total
            planned = sum(planned_fraction(item['planned_start'] or item['start'], item['planned_finish'] or item['finish'], day) * weight
                          for item, weight in zip(items, weights)) / total
            budget = float(Entry._effective_budget(wbs, day)) or wbs.sudo().budget_amount
            finishes = [item['finish'] for item in items if item['finish']]
            created |= Progress.create({
                'name': _('%(source)s %(date)s · %(wbs)s', source=dict(FORMATS)[file_format], date=day, wbs=wbs.display_name),
                'source_system': source, 'external_id': 'schedule:%s:%s' % (self.id, wbs.id), 'source_reference': self.filename or self.name,
                'project_id': self.project_id.id, 'wbs_id': wbs.id, 'as_of_date': day,
                'progress_percent': float_round(percent, 4), 'planned_value': float_round(budget * planned, 2),
                'earned_value': float_round(budget * percent / 100, 2), 'forecast_finish': max(finishes) if finishes else False,
                'schedule_import_id': self.id})
        return created

    def action_open_activities(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.schedule.activity', 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'name': _('Schedule activities'),
                'domain': [('import_id', '=', self.id)]}


class ScheduleProgress(models.Model):
    _inherit = 'jakh.project.schedule.progress'

    source_system = fields.Selection(selection_add=[('msp', 'MS Project schedule')], ondelete={'msp': 'set verified'})
    schedule_import_id = fields.Many2one('jakh.schedule.import', string='Schedule import', readonly=True, index='btree_not_null')


class Project(models.Model):
    _inherit = 'project.project'

    jakh_activity_count = fields.Integer(string='Schedule activities', compute='_compute_jakh_activity_count')

    def _compute_jakh_activity_count(self):
        counts = dict(self.env['jakh.schedule.activity']._read_group([('project_id', 'in', self.ids)], ['project_id'], ['__count']))
        for project in self:
            project.jakh_activity_count = counts.get(project, 0)

    def action_jakh_schedule(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.schedule.activity', 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'name': _('Schedule of %s', self.name),
                'domain': [('project_id', '=', self.id)], 'context': {'search_default_group_wbs': 1}}

    def action_jakh_import_schedule(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.schedule.import', 'view_mode': 'form', 'views': [(False, 'form')], 'name': _('Import schedule'),
                'context': {'default_project_id': self.id}}

    def _jakh_msp_xml(self):
        """The project's WBS as MS Project XML: one summary task per WBS line, in WBS order."""
        self.ensure_one()
        namespace = 'http://schemas.microsoft.com/project'
        root = etree.Element('{%s}Project' % namespace, nsmap={None: namespace})
        def add(parent, tag, text):
            etree.SubElement(parent, '{%s}%s' % (namespace, tag)).text = str(text)
        add(root, 'Name', self.name)
        add(root, 'Title', self.name)
        start = (self.date_start or fields.Date.context_today(self)).isoformat() + 'T08:00:00'
        add(root, 'StartDate', start)
        tasks = etree.SubElement(root, '{%s}Tasks' % namespace)
        lines = self.env['jakh.wbs'].search([('project_id', '=', self.id)])
        children = {}
        for line in lines:
            children.setdefault(line.parent_id.id if line.parent_id in lines else False, []).append(line)
        number = [0]
        def walk(parent_id, outline, level):
            for index, line in enumerate(sorted(children.get(parent_id, []), key=lambda line: (line.code or '', line.id)), 1):
                number[0] += 1
                task = etree.SubElement(tasks, '{%s}Task' % namespace)
                outline_number = '%s.%s' % (outline, index) if outline else str(index)
                add(task, 'UID', number[0])
                add(task, 'ID', number[0])
                add(task, 'Name', line.name)
                add(task, 'WBS', line.code or outline_number)
                add(task, 'OutlineNumber', outline_number)
                add(task, 'OutlineLevel', level)
                add(task, 'Summary', 1 if children.get(line.id) else 0)
                add(task, 'Start', start)
                add(task, 'Finish', start)
                add(task, 'Duration', 'PT8H0M0S')
                walk(line.id, outline_number, level + 1)
        walk(False, '', 1)
        return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)

    def action_jakh_export_wbs(self):
        self.ensure_one()
        require_role(self.env, PLANNERS)
        self.check_access('read')
        # Planners read projects without editing them; the file is attached for this download only.
        attachment = self.env['ir.attachment'].sudo().create({
            'name': '%s WBS.xml' % self.name, 'raw': self._jakh_msp_xml(), 'mimetype': 'application/xml',
            'res_model': self._name, 'res_id': self.id})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % attachment.id, 'target': 'self'}
