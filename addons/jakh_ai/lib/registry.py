"""Which screens an AI review may read, and which family of checks and rubric each one gets.

Data is collected only for models in jakh_mcp's reviewed MODELS list plus REVIEWED_ADDITIONS
below, each added one by one for a contractor's daily work (owner review of the allowlist:
31 October 2026). Every other model, every client action without business data and every
screen of users, settings, security, mail servers, ir.*, integrations, tokens, website
enquiries or AI records goes to the help family: no data is collected and Claude is not called.
"""
from dataclasses import dataclass
import hashlib
from pathlib import Path

from odoo.tools import LazyTranslate

from odoo.addons.jakh_mcp.models.tools import MODELS as MCP_MODELS

_lt = LazyTranslate(__name__)

# Reviewed additions to the jakh_mcp list (business records only; no people, settings or secrets).
REVIEWED_ADDITIONS = (
    # Commercial and change control
    'jakh.claim', 'jakh.change.event', 'jakh.certificate.review', 'jakh.payment.certificate.variation.line',
    'jakh.contract.cash.document', 'jakh.contract.boq.revision', 'jakh.boq.location.budget',
    'jakh.project.forecast', 'jakh.project.control.report', 'jakh.project.threshold.policy',
    # Cost control
    'jakh.wbs.budget.line', 'jakh.cost.snapshot', 'jakh.cost.snapshot.line', 'jakh.cost.allocation', 'jakh.landed.cost',
    'jakh.project.actual.feed',
    # Subcontracts
    'jakh.subcontract.finance.agreement', 'jakh.subcontract.cash.document', 'jakh.subcontract.service.reversal',
    # Programme, site and stores
    'jakh.schedule.activity', 'jakh.schedule.import', 'jakh.material.request.batch',
    # Tender
    'jakh.tender.clarification', 'jakh.estimate.resource',
    # Native business records (sale, purchase, stock, account, project, maintenance, fleet)
    'purchase.requisition', 'stock.move', 'account.bank.statement', 'maintenance.request',
    'fleet.vehicle', 'fleet.vehicle.log.services', 'fleet.vehicle.log.contract', 'jakh.fixed.asset',
)
# Never collected, even if a later edit adds them to a list above (tests enforce it). The employee
# directory and HR records (hr.employee.public: jakh_mcp offers it to assistants) are people, not
# business records: every row title and name is a colleague's name, so it is a help screen here.
FORBIDDEN_PREFIXES = ('ir.', 'res.users', 'res.groups', 'res.config', 'base.', 'bus.', 'mail.', 'jakh.ai.', 'jakh.mcp.',
                      'jakh.integration', 'jakh.access', 'auth.', 'website', 'jakh.website', 'jakh.enquiry',
                      'payment.provider', 'payment.token', 'fetchmail.', 'iap.', 'res.users.apikeys', 'jakh.audit',
                      'hr.', 'res.partner.bank')
ALLOWED_MODELS = tuple(name for name in dict.fromkeys(MCP_MODELS + REVIEWED_ADDITIONS)
                       if not name.startswith(FORBIDDEN_PREFIXES))

VIEW_TYPES = ('form', 'list', 'kanban', 'pivot', 'graph', 'calendar', 'activity', 'hierarchy', 'map', 'gantt', 'cohort')
LIST_TYPES = frozenset(VIEW_TYPES) - {'form'}
COMMERCIAL_EFFORT = 'high'
DEFAULT_EFFORT = 'medium'


@dataclass(frozen=True)
class Family:
    key: str
    models: tuple
    purpose: object        # _lt text in the user's language
    decides: object
    effort: str
    client_tags: tuple = ()
    sends_data: bool = True


FAMILIES = {family.key: family for family in (
    Family('ipc', ('jakh.payment.certificate', 'jakh.payment.certificate.variation.line', 'jakh.certificate.review'),
           _lt('A client interim payment certificate values the work done to date under one contract for one period.'),
           _lt('Whether to approve the certificate, return it for correction or, once approved, invoice it.'),
           COMMERCIAL_EFFORT),
    Family('claim', ('jakh.claim',),
           _lt('A contractual claim with its notice and detailed-claim deadlines, time and money asked and agreed.'),
           _lt('Whether notices are given in time, what to submit next and what the records support.'),
           COMMERCIAL_EFFORT),
    Family('change', ('jakh.change.event',),
           _lt('A change event: an instruction, drawing or letter that may change scope, cost or time.'),
           _lt('Whether the change is in or out of scope, how it is priced, and whether a notice or claim is needed.'),
           COMMERCIAL_EFFORT),
    Family('variation', ('jakh.project.variation',),
           _lt('A variation to the contract or a subcontract: addition or omission, priced, approved and certified.'),
           _lt('Whether to price, approve or certify the variation, and what it does to the contract sum.'),
           COMMERCIAL_EFFORT),
    Family('pr', ('jakh.purchase.request', 'jakh.purchase.request.line'),
           _lt('A purchase requisition charged to a WBS line, waiting for pricing, approval or a purchase order.'),
           _lt('Whether the requisition can be approved within the released budget and ordered in time.'),
           DEFAULT_EFFORT),
    Family('po', ('purchase.order', 'purchase.order.line'),
           _lt('A purchase order: the commitment to a supplier, its WBS charges, deliveries and bills.'),
           _lt('Whether to confirm the order, chase the delivery or match the bill.'),
           DEFAULT_EFFORT),
    Family('wbs', ('jakh.wbs', 'jakh.wbs.budget.line', 'jakh.project.forecast'),
           _lt('A WBS cost line: revised budget, commitments, actual cost, forecast and progress.'),
           _lt('Whether the line is within budget, over-committed or forecast to overrun, and what to correct.'),
           COMMERCIAL_EFFORT),
    Family('project', ('project.project', 'jakh.project.control.report'),
           _lt('A construction project or its cost value reconciliation: budget, cost, forecast, margin, CPI and SPI.'),
           _lt('Where the project stands against budget and programme, and which controls need action.'),
           COMMERCIAL_EFFORT, client_tags=('jakh_dashboard', 'jakh_home', 'jakh_area')),
    Family('approvals', ('jakh.approval.request',),
           _lt('My Approvals: the documents waiting for your decision and your own submissions.'),
           _lt('Which approvals to take first: the overdue, the oldest and the largest.'),
           DEFAULT_EFFORT, client_tags=('jakh_approvals',)),
    Family('assurance', ('jakh.assurance.case', 'jakh.document', 'jakh.document.revision', 'jakh.bank.guarantee'),
           _lt('Quality, safety and document control: cases, drawings and their revisions, and bank guarantees.'),
           _lt('Which cases, reviews and expiring securities need action first.'),
           DEFAULT_EFFORT),
    Family('site', ('jakh.site.diary',),
           _lt('The site diary: the daily record of work, manpower, plant, delays and safety.'),
           _lt('Whether the diary is complete and whether delays are linked to a change event.'),
           DEFAULT_EFFORT),
    Family('schedule', ('jakh.schedule.activity', 'jakh.schedule.import', 'jakh.project.schedule.progress'),
           _lt('The programme: activities, float, critical path and accepted progress.'),
           _lt('Which activities are late or critical and whether progress needs acceptance.'),
           DEFAULT_EFFORT),
    Family('generic', (),
           _lt('A business record in JAKH ERP.'),
           _lt('Whether its dates, approval and completeness need attention.'),
           DEFAULT_EFFORT),
    Family('help', (),
           _lt('A screen without business records to review, such as a guide, a designer or a settings page.'),
           _lt('How to use this screen. No business data is sent and no AI is used here.'),
           'none', client_tags=('jakh_guides', 'jakh_form_designer', 'jakh_report_builder',
                                'jakh_automation_builder', 'jakh_screen_builder', 'jakh_ai_set_key'),
           sends_data=False),
)}

MODEL_FAMILY = {model: family.key for family in FAMILIES.values() for model in family.models}
TAG_FAMILY = {tag: family.key for family in FAMILIES.values() for tag in family.client_tags}

PROMPTS = Path(__file__).resolve().parents[1] / 'prompts'


def prompt_version():
    """First 12 hex characters of the SHA-256 of every prompt file (system, rubrics, examples, schema)."""
    digest = hashlib.sha256()
    for path in sorted(PROMPTS.rglob('*')):
        if path.is_file():
            digest.update(path.relative_to(PROMPTS).as_posix().encode() + b'\0' + path.read_bytes() + b'\0')
    return digest.hexdigest()[:12]


def allowed(env, model):
    """A model whose screen may be reviewed with data. The approval request list is read only
    through the approval inbox (get_inbox rows), never as records."""
    if not isinstance(model, str) or model not in env:
        return False
    if model == 'jakh.approval.request':
        return True
    if model not in ALLOWED_MODELS:
        return False
    # The cost value reconciliation is a wizard: its project is read, the wizard is never created.
    return not env[model]._transient or model == 'jakh.project.control.report'


def resolve(env, kind, model=None, client_tag=None):
    """The family key of a screen: client tag, then model, then generic; help when no data may be read."""
    if kind == 'client':
        return TAG_FAMILY.get(client_tag, 'help')
    if not allowed(env, model):
        return 'help'
    return MODEL_FAMILY.get(model, 'generic')


def effort(family):
    return FAMILIES[family].effort
