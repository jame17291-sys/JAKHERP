"""Jobs no longer carry Managed Agents names (owner's spec change of 19 December 2026).

Jobs run inside JAKH on the Messages API. The unused ``session_id`` column goes, and ``agent_version``
becomes ``job_version`` so the versions that existing jobs started on are kept.
"""


def _column(cr, name):
    cr.execute("SELECT 1 FROM information_schema.columns WHERE table_name = 'jakh_assistant_job' AND column_name = %s",
               (name,))
    return bool(cr.fetchone())


def migrate(cr, version):
    if not version:
        return
    if _column(cr, 'agent_version') and not _column(cr, 'job_version'):
        cr.execute('ALTER TABLE jakh_assistant_job RENAME COLUMN agent_version TO job_version')
    if _column(cr, 'session_id'):
        cr.execute('ALTER TABLE jakh_assistant_job DROP COLUMN session_id')
