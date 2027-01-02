"""Published boxes stand where the preview shows them, also on forms published before January 2027.

They were added before the product's own pages arrange their boxes in columns, so a box placed after an original one could
lose its name and its place. See FORM_PRIORITY in models/designer.py. A form that no longer fits keeps its old order; it is
named in the log for the administrator.
"""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.jakh_designer.models.designer import FORM_PRIORITY

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for revision in env['jakh.designer.revision'].search([('view_id', '!=', False)]):
        view = revision.view_id
        try:
            with cr.savepoint():
                view.priority = FORM_PRIORITY
        except Exception as error:  # noqa: BLE001 - an old layout must never stop the update
            _logger.warning('Form layout %s keeps its order: %s', view.name, error)
