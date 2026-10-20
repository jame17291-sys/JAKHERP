"""Shared input checks for server-owned workflow values.

Odoo applies context defaults after custom create overrides. Presence matters:
False, zero and empty collections are still caller-supplied protected values.
Keep this module free of framework imports so the boundary can be tested offline.
"""


def has_server_defaults(env, names):
    return any('default_' + name in env.context for name in names)
