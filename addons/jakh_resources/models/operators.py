"""Operators of plant bookings, lifting certificates and inspections (1 November 2026, plan E7; owner decisions 2
and 14; critique 38).

A booking says who operates its machine: no operator, our operator or the supplier's (wet hire). Our operator is
an employee (an agency's operator is recorded as an employee of type contractor, with their certificates), and
the booking may also name the labour crew booking that costs the operator's time: an operator is labour, costed
through timesheets or a crew booking, never inside the machine's rate.

Certificates. A machine type or category names the operator licences it needs (hr_skills skills, usually of a
certification type, whose validity dates hr_skills keeps). For lifting equipment (a type or category marked
"Lifting equipment": seeded for Lifting and material handling and for Lifting gear) a booking is not allocated
(owner decision 14) unless our operator is named and holds each licence valid from the booking's first day to
its last, or the supplier's operator works a unit the company does not own or lease under wet hire (that
operator's certificates are the supplier's, under the hire contract). A lifting machine that needs licences is
never allocated without an operator. For other plant a missing or lapsed licence is a warning in the booking's
history. Naming another operator on an allocated booking is checked the same way, from that day, and audited.
Every path that allocates checks it: by hand, Fulfil of an equipment request (whose sourcing names the operator),
a transfer between sites (at approval and at arrival) and a hire-in put on hire.

Whose operator. A unit the company owns or leases, or hires dry (its hire-in leaves the operator out), is
worked by our operator: a lifting machine of that kind is never booked with "the supplier's operator", whether or
not its licences are set up. Licences. Decision 14 checks certificates against the licences a lifting type or
category names; one that names none cannot be checked, so its booking says so in its history and the plant role
centre lists those lifting types until the plant team sets their licences. A certificate renewed in hr_skills is a
new row: rows of one licence that meet or overlap count as one span, so a renewal continues the certificate.

Inspections (critique 38). Lifting equipment may record the date its third-party inspection is valid until; a
booking running past it is refused. The date is optional for now: the inspection and permit register of roadmap
Phase 3 will hold the certificates and make them required. Until then a lifting machine without the date is not
checked. Lifting gear (slings, shackles) has no operator, so its category names no licence; a crane's names the
licences the company requires, which it sets up in Employees (skills of a certification type).
"""
from datetime import UTC, date, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import format_date

from odoo.addons.jakh_operations.models.resource_workflow import ResourceAssignment as BaseAssignment

from .plant import OPERATOR_MODES

OPERATOR_FIELDS = {'operator_mode', 'operator_employee_id', 'operator_assignment_id'}
# Units whose operator is ours: the supplier's operator works only a unit the company does not own or lease.
COMPANY_UNITS = ('owned', 'leased')
# Equipment worked by an operator: lifting machines of these classes need one, lifting gear and tools do not.
OPERATED_CLASSES = ('heavy_plant', 'light_plant', 'vehicle')


def operator_check(env, machine, categories, mode, employee, first, last, ownership, inspected_until=False, dry_hire=False):
    """(refusal, warning) for booking ``machine`` (of ``categories``, its type and category) from ``first`` to
    ``last`` (local days) with this operator. Lifting equipment refuses; other plant needing licences warns. A unit
    the company owns or leases, or hires dry (``dry_hire``), is worked by our operator."""
    _ = env._
    categories = categories.sudo()
    lifting = any(category._jakh_is_lifting() for category in categories)
    if lifting and inspected_until and inspected_until < last:
        return _('%(machine)s is lifting equipment whose inspection is valid until %(day)s, before the booking ends on %(last)s. '
                 'Record its new inspection on the machine, or book it only until then.', machine=machine,
                 day=format_date(env, inspected_until), last=format_date(env, last)), False
    skills = env['hr.skill']
    for category in categories:
        skills |= category._jakh_skills()
    # A lifting machine is worked by an operator whether or not its licences are set up; lifting gear is not.
    operated = lifting and any(category._jakh_is_operated() for category in categories)
    if not skills and not operated:
        return False, False
    if mode == 'supplier':
        if lifting and dry_hire:
            return _('%(machine)s is hired without its operator (dry hire), so its operator is ours: name them. Record an agency\'s '
                     'operator as an employee (of type contractor) with their certificates.', machine=machine), False
        if lifting and ownership in COMPANY_UNITS:
            return _('%(machine)s is company plant, so its operator is ours: name them. Record an agency\'s operator as an employee '
                     '(of type contractor) with their certificates.', machine=machine), False
        return False, False
    if not skills:
        # Nothing to check the operator against: decision 14 needs the licences set up (the plant role centre lists
        # lifting types that name none).
        return False, _('Lifting equipment: %(machine)s\'s type and category name no operator licence, so its operator\'s '
                        'certificates are not checked. The plant team sets the licences on the equipment category.', machine=machine)
    licences = ', '.join(skills.mapped('name'))
    problem = False
    if mode != 'own':
        problem = _('%(machine)s needs an operator holding %(licences)s, and none is named.', machine=machine, licences=licences)
    elif not employee:
        problem = _('%(machine)s is worked by our operator, who is not named yet. Name the operator, who must hold %(licences)s.',
                    machine=machine, licences=licences)
    else:
        gaps = certificate_gaps(env, employee, skills, first, last)
        if gaps:
            problem = _('%(operator)s does not hold %(licences)s valid from %(first)s to %(last)s, which %(machine)s needs. Renew the '
                        'certificate in Employees, name another operator, or book the machine only while it is valid.',
                        operator=employee.sudo().name, licences='; '.join(gaps), first=format_date(env, first),
                        last=format_date(env, last), machine=machine)
    if not problem:
        return False, False
    if lifting:
        return _('Lifting equipment: %s', problem), False
    return False, problem


def certified_spans(rows):
    """The days ``rows`` (one licence's hr.employee.skill rows) cover, as sorted (first, last) spans: a renewal that
    starts by the day after the previous certificate ends continues it. An open start or end is date.min or
    date.max."""
    spans = []
    for start, end in sorted((row.valid_from or date.min, row.valid_to or date.max) for row in rows):
        if spans and (spans[-1][1] == date.max or start <= spans[-1][1] + timedelta(days=1)):
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        else:
            spans.append((start, end))
    return spans


def certificate_gaps(env, employee, skills, first, last):
    """The licences of ``skills`` that ``employee`` does not hold valid every day from ``first`` to ``last``, as text:
    the licence alone, or with the day its certificate lapses or starts. Renewals count together (certified_spans)."""
    _ = env._
    held = env['hr.employee.skill'].sudo().search([('employee_id', '=', employee.id), ('skill_id', 'in', skills.ids)])
    gaps = []
    for skill in skills:
        spans = certified_spans(held.filtered(lambda row, skill=skill: row.skill_id == skill))
        if any(start <= first and end >= last for start, end in spans):
            continue
        current = [end for start, end in spans if start <= first <= end]
        later = [start for start, end in spans if start > first]
        lapsed = [end for start, end in spans if end < first]
        if current:
            gaps.append(_('%(licence)s, valid until %(day)s', licence=skill.name, day=format_date(env, current[0])))
        elif later:
            gaps.append(_('%(licence)s, valid from %(day)s', licence=skill.name, day=format_date(env, min(later))))
        elif lapsed:
            gaps.append(_('%(licence)s, valid until %(day)s', licence=skill.name, day=format_date(env, max(lapsed))))
        else:
            gaps.append(skill.name)
    return gaps


class EquipmentCategory(models.Model):
    _inherit = 'maintenance.equipment.category'

    jakh_lifting = fields.Boolean(string='Lifting equipment',
                                  help='Cranes, hoists and lifting gear: a booking is refused while its operator does not hold the '
                                       'operator licences below, valid over the booking, or the machine\'s inspection has lapsed. '
                                       'A type of a lifting category is lifting equipment too.')

    def _jakh_is_lifting(self):
        """The type, or its category, is lifting equipment."""
        category = self[:1].sudo()
        return bool(category.jakh_lifting or category.jakh_parent_id.jakh_lifting)

    def _jakh_is_operated(self):
        """A machine someone drives or works (heavy or light plant, a vehicle), not gear, a tool or a facility."""
        return self[:1]._jakh_tracking_class() in OPERATED_CLASSES

    @api.model
    def _jakh_lifting_without_licence(self):
        """Lifting machine types and categories (of every company the user reads) that name no operator licence, so
        decision 14 cannot check their operators' certificates (plant role centre)."""
        lifting = self.search(['|', ('jakh_lifting', '=', True), ('jakh_parent_id.jakh_lifting', '=', True)])
        return lifting.filtered(lambda category: category._jakh_is_operated() and not category._jakh_skills())


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_lifting = fields.Boolean(string='Lifting equipment', compute='_compute_jakh_lifting')
    jakh_inspection_valid_until = fields.Date(
        string='Inspection valid until', tracking=True,
        help='For lifting equipment: the day its third-party inspection certificate is valid until. A booking running past it '
             'is refused. Optional until the inspection and permit register (roadmap Phase 3) holds the certificates.')

    @api.depends('category_id.jakh_lifting', 'category_id.jakh_parent_id.jakh_lifting')
    def _compute_jakh_lifting(self):
        for equipment in self:
            equipment.jakh_lifting = equipment.category_id._jakh_is_lifting()


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    operator_mode = fields.Selection(OPERATOR_MODES, string='Operator', required=True, default='none', tracking=True,
                                     help='Our operator is labour, costed through timesheets or a crew booking; under wet hire, the '
                                          'supplier\'s. Lifting equipment needing licences is not booked without an operator.')
    operator_employee_id = fields.Many2one('hr.employee', string='Operator named', check_company=True, ondelete='restrict', tracking=True,
                                           help='Our operator. For lifting equipment they must hold the licences its type and category '
                                                'name, valid over the booking.')
    operator_assignment_id = fields.Many2one('jakh.resource.assignment', string='Operator crew booking', ondelete='restrict',
                                             domain="[('project_id', '=', project_id), ('resource_id.kind', '=', 'labour'), "
                                                    "('state', 'in', ('draft', 'approved'))]",
                                             help='The labour crew booking that costs the operator\'s time on this project, if any.')
    _jakh_allocated_fields = BaseAssignment._jakh_allocated_fields | OPERATOR_FIELDS

    @api.constrains('operator_mode', 'operator_employee_id', 'operator_assignment_id', 'project_id')
    def _check_jakh_operator(self):
        for row in self:
            if row.operator_mode != 'own' and (row.operator_employee_id or row.operator_assignment_id):
                raise ValidationError(self.env._('Name an operator only when the booking says our operator works the machine.'))
            crew = row.operator_assignment_id.sudo()
            if crew and (crew.resource_id.kind != 'labour' or crew.project_id != row.project_id or crew == row):
                raise ValidationError(self.env._('The operator\'s crew booking is a labour crew booking of the same project.'))

    @api.onchange('operator_mode')
    def _onchange_jakh_operator_mode(self):
        if self.operator_mode != 'own':
            self.operator_employee_id = self.operator_assignment_id = False

    def _jakh_local_days(self, since=None):
        """(first, last) local days of the booking, from ``since`` (a moment) when it is later than its start."""
        self.ensure_one()
        zone = self._jakh_calendar()[1]
        start = max(self.start_at, since) if since else self.start_at
        local = lambda moment: moment.replace(tzinfo=UTC).astimezone(zone).date()  # noqa: E731
        return local(start), local(self.end_at - timedelta(microseconds=1))

    def _jakh_operator_issue(self, since=None):
        """(refusal, warning) for this booking's operator and machine (saved or not): see the module docstring."""
        self.ensure_one()
        booking = self.sudo()
        resource = booking.resource_id
        equipment = resource.equipment_id
        if resource.kind != 'plant' or not equipment or not booking.start_at or not booking.end_at:
            return False, False
        first, last = booking._jakh_local_days(since)
        hire = resource.jakh_hire_order_id
        return operator_check(self.env, equipment.display_name, equipment.category_id, booking.operator_mode or 'none',
                              booking.operator_employee_id, first, last, resource.ownership, equipment.jakh_inspection_valid_until,
                              dry_hire=bool(hire) and not hire.operator_included)

    def _jakh_allocate(self, check_budget=True):
        # Every path that allocates checks the operator: by hand, Fulfil, a transfer's arrival and a hire put on hire.
        warnings = {}
        for row in self.filtered(lambda booking: booking.state == 'draft'):
            refusal, warning = row._jakh_operator_issue()
            if refusal:
                raise UserError(refusal)
            if warning:
                warnings[row] = warning
        result = super()._jakh_allocate(check_budget=check_budget)
        for row, warning in warnings.items():
            row.sudo().message_post(body=warning)
        return result

    def write(self, values):
        changed = self.filtered(lambda row: row.state == 'approved') if set(values) & OPERATOR_FIELDS else self.browse()
        result = super().write(values)
        now = fields.Datetime.now()
        for row in changed:
            refusal, warning = row._jakh_operator_issue(since=now)
            if refusal:
                raise UserError(refusal)
            booking = row.sudo()
            self.env['jakh.audit.event']._append(row.company_id, 'resource_allocation.operator_changed', row, {
                'mode': booking.operator_mode, 'employee': booking.operator_employee_id.id,
                'crew_booking': booking.operator_assignment_id.id})
            body = self.env._('Operator changed by %(user)s: %(operator)s.', user=self.env.user.name,
                              operator=booking.operator_employee_id.name or dict(
                                  self._fields['operator_mode']._description_selection(self.env))[booking.operator_mode])
            booking.message_post(body=body + (' ' + warning if warning else ''))
        return result

