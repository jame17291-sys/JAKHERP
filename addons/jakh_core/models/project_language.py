"""Default task label and task stages in both languages (R40 browser check, 16 November 2026).

The engine gives a new project its task label ("Tasks") and four task stages ("New", "In Progress",
"Done", "Cancelled") in the creating person's language and stores only that wording, so Arabic screens
showed "3 Tasks" and English stage columns. JAKH stores each installed language's own wording for these
defaults: for new projects when they are created, for existing ones in the 20.0.2.31.0 upgrade and when
Arabic is switched on later; for any stage created with a default name, the engine's personal stages included, when it
is created, and for existing stages in the 20.0.2.33.0 upgrade.

Text is filled in only while every language still shows one of these default words (as JAKH or the
engine words it, in either language). A label or stage someone typed differently is never changed; a
stage typed as exactly "Done" gets the Arabic of that same word.
"""
from odoo import api, fields, models
from odoo.tools import LazyTranslate
from odoo.tools.translate import get_translation

from ..plural import count_phrase
from .language import SUPPORTED_LANGUAGES

_lt = LazyTranslate(__name__)

# The label follows a count on cards and buttons ("3 Tasks"), so Arabic uses the indefinite plural
# ("3 مهام"), not the heading form ("المهام") the engine catalogue has.
TASK_LABEL = _lt('Tasks')
# The engine's default stages (project.project._default_type_ids), then the sample stages that
# scripts/refine_sales_demo.py adds to demonstration projects without stages, then each person's own columns.
TASK_STAGES = (_lt('New'), _lt('In Progress'), _lt('Done'), _lt('Cancelled'), _lt('To plan'), _lt('In progress'),
               _lt('Inbox'), _lt('Today'), _lt('This Week'), _lt('This Month'), _lt('Later'))
# The open task count on project cards with its singular, dual and plural (demo walkthrough, 17 November 2026:
# "1 Tasks", "1 مهام"), while the label is still the default wording. A typed label keeps "<count> <label>".
TASK_COUNT = {'en': {'one': '{count} Task', 'other': '{count} Tasks'},
              'ar': {'zero': '{count} مهمة', 'one': 'مهمة واحدة', 'two': 'مهمتان', 'few': '{count} مهام',
                     'many': '{count} مهمة', 'other': '{count} مهمة'}}


def installed_languages(env):
    installed = {code for code, _name in env['res.lang'].get_installed()}
    return [code for code in SUPPORTED_LANGUAGES if code == 'en_US' or code in installed]


def default_wording(term, languages):
    """JAKH's wording of ``term`` per language, and every wording that still counts as the untouched default."""
    wording = {lang: term._translate(lang) for lang in languages}
    known = set(wording.values()) | {get_translation('project', lang, term._source, ()) for lang in languages}
    return wording, known


def fill_default_wording(records, field_name, terms, languages=None):
    """Store each language's wording on records whose ``field_name`` is still one of ``terms``.

    Returns the number of records changed.
    """
    languages = languages or installed_languages(records.env)
    if len(languages) < 2:
        return 0
    defaults = [default_wording(term, languages) for term in terms]
    changed = 0
    for record in records:
        stored = record._get_stored_translations(field_name) or {}
        values = {value for value in stored.values() if value}
        for wording, known in defaults:
            if values and values <= known:
                missing = {lang: text for lang, text in wording.items() if stored.get(lang) != text}
                if missing:
                    # Updating just the fallback language can discard an identical
                    # Arabic default cached during Arabic-first stage creation.
                    record.update_field_translations(field_name, dict(wording))
                    changed += 1
                break
    return changed


def fill_all(env):
    """Existing projects and stages (upgrade and language switch-on). Runs as superuser."""
    env = env(su=True)
    languages = installed_languages(env)
    projects = env['project.project'].with_context(active_test=False).search([])
    stages = env['project.task.type'].with_context(active_test=False).search([])
    return {'projects': fill_default_wording(projects, 'label_tasks', (TASK_LABEL,), languages),
            'stages': fill_default_wording(stages, 'name', TASK_STAGES, languages)}


def fill_stages(env):
    """Existing task stages only, personal stages included (the 20.0.2.33.0 upgrade). Never a project's task label.
    Runs as superuser."""
    env = env(su=True)
    stages = env['project.task.type'].with_context(active_test=False).search([])
    return fill_default_wording(stages, 'name', TASK_STAGES, installed_languages(env))


def task_count_text(lang, count, label, default_labels):
    """The card's "3 Tasks" for ``count`` open tasks in ``lang``, given the project's label."""
    if not label or label in default_labels:
        return count_phrase(lang, count, TASK_COUNT)
    return '%d %s' % (count, label)


class Project(models.Model):
    _inherit = 'project.project'

    jakh_open_task_text = fields.Char(string='Open tasks', compute='_compute_jakh_open_task_text')

    @api.depends('open_task_count', 'label_tasks')
    @api.depends_context('lang')
    def _compute_jakh_open_task_text(self):
        lang = self.env.lang or 'en_US'
        default_labels = default_wording(TASK_LABEL, installed_languages(self.env))[1]
        for project in self:
            project.jakh_open_task_text = task_count_text(lang, project.open_task_count, project.label_tasks, default_labels)

    @api.model_create_multi
    def create(self, vals_list):
        projects = super().create(vals_list)
        projects.sudo()._jakh_fill_default_wording()
        return projects

    def _jakh_fill_default_wording(self):
        languages = installed_languages(self.env)
        fill_default_wording(self, 'label_tasks', (TASK_LABEL,), languages)
        fill_default_wording(self.type_ids, 'name', TASK_STAGES, languages)


class TaskStage(models.Model):
    _inherit = 'project.task.type'

    @api.model_create_multi
    def create(self, vals_list):
        """A stage created with a default name reads in both languages: also the personal stages ("Done",
        "Cancelled") the engine makes, in that person's language only, for each person who gets a task
        (R44 rehearsal, 18 November 2026: R43's named colleagues' "Done" read English on Arabic screens)."""
        stages = super().create(vals_list)
        fill_default_wording(stages.sudo(), 'name', TASK_STAGES)
        return stages


class LanguageDefaults(models.Model):
    _inherit = 'res.lang'

    def write(self, vals):
        switched_on = vals.get('active') and self.filtered(lambda lang: not lang.active and lang.code in SUPPORTED_LANGUAGES)
        result = super().write(vals)
        if switched_on:
            fill_all(self.env)
        return result
