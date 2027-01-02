"""Internal induction: material, optional native assessment and reviewed evidence."""
from datetime import timedelta
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import lock_records

MANAGER = 'jakh_resources.group_training_manager'
PROTECTED = {'answer_id', 'completed_at', 'completed_by_id', 'valid_until'}


class Survey(models.Model):
    _inherit = 'survey.survey'
    jakh_company_id = fields.Many2one('res.company', string='Training company', default=lambda self: self.env.company)

    def write(self, values):
        if set(values) & {'title', 'description', 'description_done', 'scoring_type', 'scoring_success_min',
                          'questions_selection', 'questions_layout', 'question_and_page_ids', 'question_ids',
                          'is_attempts_limited', 'attempts_limit', 'jakh_company_id', 'access_mode', 'users_login_required'}:
            _assert_assessment_editable(self.env, self)
        if set(values) & {'jakh_company_id', 'access_mode', 'users_login_required', 'scoring_type'}:
            if self.env['jakh.training.course'].sudo().search_count([('assessment_id', 'in', self.ids), ('published', '=', True)]):
                raise UserError(self.env._('Archive the training course before changing its assessment access or scoring settings.'))
        return super().write(values)


class TrainingCourse(models.Model):
    _name = 'jakh.training.course'
    _description = 'Training and induction course'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True

    name = fields.Char(required=True, translate=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)
    published = fields.Boolean(string='Available for assignment', default=False, tracking=True)
    content = fields.Html(string='Learning material', required=True, sanitize=True, translate=True)
    state = fields.Selection([('draft', 'Editable course'), ('assigned', 'Assigned course')], compute='_compute_course_state', string='Status')
    assignment_ids = fields.One2many('jakh.training.assignment', 'course_id', readonly=True)
    validity_days = fields.Integer(string='Valid for (days)', default=365)
    assessment_id = fields.Many2one('survey.survey', string='Knowledge assessment', ondelete='restrict',
                                   domain="[('jakh_company_id', '=', company_id)]")

    @api.depends('assignment_ids')
    def _compute_course_state(self):
        for row in self: row.state = 'assigned' if row.sudo().assignment_ids else 'draft'

    @api.constrains('assessment_id', 'company_id', 'validity_days', 'published')
    def _check_course(self):
        for course in self:
            if not 1 <= course.validity_days <= 36500:
                raise ValidationError(self.env._('Enter a training validity between 1 and 36500 days.'))
            survey = course.assessment_id
            if survey and (survey.jakh_company_id != course.company_id or survey.access_mode != 'token'
                           or not survey.users_login_required or survey.scoring_type == 'no_scoring'):
                raise ValidationError(self.env._('Use a scored, invitation-only assessment requiring login in the course company.'))

    def write(self, values):
        lock_records(self, touch=True)
        if set(values) & {'content', 'assessment_id', 'validity_days', 'company_id'}:
            if self.env['jakh.training.assignment'].sudo().search_count([('course_id', 'in', self.ids)]):
                raise UserError(self.env._('Assigned learning material is retained. Duplicate the course for a new revision.'))
        return super().write(values)


class TrainingAssignment(models.Model):
    _name = 'jakh.training.assignment'
    _description = 'Employee training and induction'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _rec_name = 'name'
    _order = 'due_date, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    course_id = fields.Many2one('jakh.training.course', required=True, ondelete='restrict', check_company=True)
    company_id = fields.Many2one(related='course_id.company_id', store=True)
    employee_id = fields.Many2one('hr.employee', required=True, ondelete='restrict', check_company=True)
    project_id = fields.Many2one('project.project', string='Site / project', check_company=True, ondelete='restrict')
    due_date = fields.Date(required=True, default=fields.Date.context_today)
    content = fields.Html(related='course_id.content', string='Learning material', readonly=True)
    note = fields.Text(string='Attendance and review notes', tracking=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Attendance evidence', copy=False)
    answer_id = fields.Many2one('survey.user_input', readonly=True, copy=False, ondelete='restrict', groups=MANAGER)
    assessment_passed = fields.Boolean(compute='_compute_assessment', string='Assessment passed')
    has_assessment = fields.Boolean(compute='_compute_assessment', string='Assessment required')
    is_learner = fields.Boolean(compute='_compute_is_learner', string='Assigned learner')
    completed_at = fields.Datetime(readonly=True, copy=False, tracking=True)
    completed_by_id = fields.Many2one('res.users', string='Reviewed by', readonly=True, copy=False)
    valid_until = fields.Date(readonly=True, copy=False, tracking=True)
    state = fields.Selection([('assigned', 'Awaiting completion'), ('completed', 'Reviewed completion')], compute='_compute_state', store=True,
                             tracking=True, string='Status')

    @api.depends('course_id.name', 'employee_id.name')
    def _compute_name(self):
        for row in self: row.name = '%s — %s' % (row.course_id.name or '', row.employee_id.name or '')

    @api.depends('completed_at')
    def _compute_state(self):
        for row in self: row.state = 'completed' if row.completed_at else 'assigned'

    @api.depends('employee_id.user_id')
    @api.depends_context('uid')
    def _compute_is_learner(self):
        for row in self:
            row.is_learner = row.employee_id.user_id == self.env.user

    @api.depends('answer_id.state', 'answer_id.scoring_success', 'course_id.assessment_id')
    def _compute_assessment(self):
        # Return only a Boolean, never another learner's response, score or token.
        for row in self:
            row.has_assessment = bool(row.course_id.assessment_id)
            answer = row.sudo().answer_id
            row.assessment_passed = bool(answer and answer.state == 'done' and answer.scoring_success and not answer.test_entry)

    def _check_scope(self):
        for row in self:
            if row.company_id not in self.env.companies or row.employee_id.company_id != row.company_id:
                raise AccessError(self.env._('The course and employee must belong to the selected company.'))
            if row.project_id:
                row.project_id.check_access('read')
                if row.project_id.company_id != row.company_id:
                    raise ValidationError(self.env._('The induction project must belong to the course company.'))
                row.project_id._jakh_assert_open()

    @api.constrains('course_id', 'employee_id', 'project_id')
    def _check_assignment(self):
        self._check_scope()
        if self.filtered(lambda row: not row.course_id.published):
            raise ValidationError(self.env._('Make the course available before assigning it.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Training managers assign courses.'))
        if any(set(values) & PROTECTED for values in vals_list) or any('default_' + field in self.env.context for field in PROTECTED):
            raise AccessError(self.env._('Assessment and completion details come from the reviewed training workflow.'))
        course_ids = {values.get('course_id', self.env.context.get('default_course_id')) for values in vals_list}
        courses = self.env['jakh.training.course'].browse([value for value in course_ids if value])
        lock_records(courses, budget=True, touch=True)
        if courses.assessment_id:
            lock_records(courses.assessment_id, budget=True, touch=True)
        return super().create(vals_list)

    def write(self, values):
        lock_records(self, touch=True)
        if set(values) & PROTECTED:
            raise AccessError(self.env._('Assessment and completion details come from the reviewed training workflow.'))
        if self.filtered('completed_at'):
            raise UserError(self.env._('Reviewed training stays as evidence. Create a new assignment for renewal.'))
        if not self.env.user.has_group(MANAGER) or set(values) & {'course_id', 'employee_id', 'project_id', 'company_id'}:
            if not self.env.user.has_group(MANAGER):
                raise AccessError(self.env._('Training managers maintain assignments and evidence.'))
            if self.sudo().filtered('answer_id'):
                raise UserError(self.env._('An assessment attempt keeps its original course and learner.'))
        return super().write(values)

    def unlink(self):
        if self.sudo().filtered(lambda row: row.completed_at or row.answer_id):
            raise UserError(self.env._('Training with an assessment attempt or reviewed completion is retained.'))
        return super().unlink()

    def action_start_assessment(self):
        self.ensure_one(); self.check_access('read'); lock_records(self, budget=True, touch=True); self._check_scope()
        if self.employee_id.user_id != self.env.user:
            raise AccessError(self.env._('Only the assigned learner can start this assessment.'))
        if self.completed_at:
            raise UserError(self.env._('This training already has a reviewed completion.'))
        # The learner may not administer Surveys. Elevation is limited to this
        # assigned, company-checked assessment and their own native response.
        survey = self.course_id.sudo().assessment_id
        if not survey:
            raise UserError(self.env._('This course uses reviewed attendance evidence without an online assessment.'))
        self.course_id.sudo()._check_course()
        answer = self.sudo().answer_id
        if not answer or (answer.state == 'done' and not answer.scoring_success):
            answer = survey._create_answer(user=self.env.user, invite_token=answer.invite_token if answer else False)
            super(TrainingAssignment, self.sudo()).write({'answer_id': answer.id})
        if answer.partner_id != self.env.user.partner_id or answer.survey_id != survey:
            raise AccessError(self.env._('The assessment response must belong to this learner and course.'))
        action = survey.action_start_survey(answer=answer)
        # The page names the learner's language. Without it the browser's last website language decided, and someone who signed
        # in once from the Arabic page met the buttons of the test in Arabic.
        offered = self.env['res.lang'].sudo()._get_frontend()
        mine = offered.get(self.env.user.lang)
        if mine and len(offered) > 1 and action['url'].startswith('/'):
            action['url'] = '/%s%s' % (mine.url_code, action['url'])
        return action

    def action_complete(self):
        self.check_access('write'); lock_records(self, touch=True); self._check_scope()
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('A training manager reviews completion.'))
        for row in self:
            if row.completed_at: continue
            if row.employee_id.user_id == self.env.user:
                raise AccessError(self.env._('Another training manager must review your completion.'))
            if not row.note or not row.attachment_ids:
                raise UserError(self.env._('Add attendance notes and supporting evidence before reviewing completion.'))
            for attachment in row.attachment_ids:
                attachment.check_access('read')
                if attachment.res_model != row._name or attachment.res_id != row.id or attachment.type != 'binary':
                    raise ValidationError(self.env._('Upload supporting evidence directly to this training assignment.'))
            if row.course_id.assessment_id and not row.assessment_passed:
                raise UserError(self.env._('The learner must pass the assigned assessment before completion is reviewed.'))
            super(TrainingAssignment, row).write({'completed_at': fields.Datetime.now(),
                'completed_by_id': self.env.uid, 'valid_until': fields.Date.context_today(row) + timedelta(days=row.course_id.validity_days)})
        return True


class TrainingEvidence(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        return {**super()._jakh_controlled_attachment_states(), 'jakh.training.assignment': ('assigned',), 'jakh.training.course': ('draft',)}


def _assert_assessment_editable(env, surveys):
    if surveys:
        lock_records(surveys, budget=True, touch=True)
    if env['jakh.training.course'].sudo().search_count([('assessment_id', 'in', surveys.ids), ('assignment_ids', '!=', False)]):
        raise UserError(env._('Assigned assessment questions are retained. Duplicate the assessment and course for a new revision.'))


class TrainingQuestion(models.Model):
    _inherit = 'survey.question'

    @api.model_create_multi
    def create(self, vals_list):
        ids = [values.get('survey_id', self.env.context.get('default_survey_id')) for values in vals_list]
        _assert_assessment_editable(self.env, self.env['survey.survey'].browse([item for item in ids if item]))
        return super().create(vals_list)

    def write(self, values):
        _assert_assessment_editable(self.env, self.survey_id)
        if values.get('survey_id'):
            _assert_assessment_editable(self.env, self.env['survey.survey'].browse(values['survey_id']))
        return super().write(values)

    def unlink(self):
        _assert_assessment_editable(self.env, self.survey_id)
        return super().unlink()


class TrainingAnswerChoice(models.Model):
    _inherit = 'survey.question.answer'

    @api.model_create_multi
    def create(self, vals_list):
        ids = [values.get('question_id', self.env.context.get('default_question_id')) for values in vals_list]
        _assert_assessment_editable(self.env, self.env['survey.question'].browse([item for item in ids if item]).survey_id)
        return super().create(vals_list)

    def write(self, values):
        _assert_assessment_editable(self.env, self.question_id.survey_id)
        if values.get('question_id'):
            _assert_assessment_editable(self.env, self.env['survey.question'].browse(values['question_id']).survey_id)
        return super().write(values)

    def unlink(self):
        _assert_assessment_editable(self.env, self.question_id.survey_id)
        return super().unlink()
