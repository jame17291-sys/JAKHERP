from odoo import fields, models


class ApiKeyDescription(models.TransientModel):
    """Preferences, Security, New API key: a key for AI apps that send a header instead of signing in.
    A key with this scope works only at /jakh/mcp, never for the JSON-2 or XML-RPC API."""
    _inherit = 'res.users.apikeys.description'

    scope = fields.Selection(selection_add=[('mcp', 'AI connections (MCP)')], ondelete={'mcp': 'set default'})
