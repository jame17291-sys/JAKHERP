"""Client portal to project memberships (31 October 2026).

The 20.0.1 portal followed the partner on the project. Every client company of a project (the
project's customer and each contract's customer) becomes an Employer party, and each of its portal
users a reviewer member with no end date and the project manager as inviter, so nobody loses the
pages or the answers they had. Existing client responses get their project and the "client
decision" kind. Construction projects leave Odoo's own project sharing (/my/projects).
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['jakh.project.party']._jakh_migrate_portal()
