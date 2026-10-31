"""Client portal to project memberships (31 October 2026).

The 20.0.1 portal followed the partner on the project. Every client company of a project (the
project's customer and each contract's customer) becomes an Employer party following all its
contracts there, and each of its active portal users a reviewer member with no end date and the
project manager as inviter, with the project's company added to the user, so nobody loses the pages
or the answers they had. Existing client responses get their project and the "client decision" kind.
Construction projects leave Odoo's own project sharing (/my/projects, /my/tasks); the collaborators
removed are kept in the audit. See jakh.project.party._jakh_migrate_portal.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['jakh.project.party']._jakh_migrate_portal()
