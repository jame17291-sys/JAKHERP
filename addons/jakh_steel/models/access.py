"""Who does what with steelwork, with the designations the ERP already has."""
from odoo.addons.jakh_manufacturing.access import require_fabrication
from odoo.addons.jakh_operations.models.procurement import refuse_read_only

OFFICE = ['group_technical', 'group_manager', 'group_production']
APPROVERS = ['group_manager', 'group_technical']
WORKSHOP = 'mrp.group_mrp_user'
DISPATCH = ['group_storekeeper', 'group_production', 'group_manager']
SITE = ['group_project_manager', 'group_storekeeper', 'group_manager']
FLOW = object()  # In-process only: a step of the workflow writes fields that no screen may set.


def require(env, names, workshop=False):
    """The caller holds one of these roles. 'workshop' also lets the people at the machines in."""
    refuse_read_only(env)
    if not (workshop and env.user.has_group(WORKSHOP)):
        require_fabrication(env, names)


def in_flow(record):
    return record.env.context.get('_steel_flow') is FLOW


def flow(records):
    """The same records for the workflow's own reading and writing, after the caller was checked."""
    return records.sudo().with_context(_steel_flow=FLOW)
