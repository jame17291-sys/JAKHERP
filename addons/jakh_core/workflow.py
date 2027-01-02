"""Shared input checks for server-owned workflow values.

Odoo applies context defaults after custom create overrides. Presence matters:
False, zero and empty collections are still caller-supplied protected values.
Keep this module free of framework imports so the boundary can be tested offline.
"""
from datetime import timezone
from zoneinfo import ZoneInfo


def has_server_defaults(env, names):
    return any('default_' + name in env.context for name in names)


def local_moment(company, moment):
    """A stored moment as people in the company read their clock, for a note or a label: "2027-01-02 09:47".

    The server keeps every moment in UTC. Notes that wrote it as it is stored showed 05:47 for a lorry that arrived at 9:47."""
    if not moment:
        return ''
    zone = ZoneInfo(company.tz or 'Asia/Dubai')
    return moment.replace(tzinfo=timezone.utc).astimezone(zone).strftime('%Y-%m-%d %H:%M')
