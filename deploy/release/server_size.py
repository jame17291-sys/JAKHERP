"""ERP workers and PostgreSQL memory for a customer's own server, by the server's size.

tenant.py create picks the row for the server it runs on, starts the customer's PostgreSQL with it
and records it; serve starts the ERP with the same row's workers, and a release keeps the workers
the system runs with, so the two never drift apart. Only a system alone on its server follows the
size: beside another system (jakh.net's server included) the settings stay as they were, because
these rows give one system the whole server.

Workers: the engine's own rule is (CPUs x 2) + 1 processes, one of them for scheduled jobs, and the
measurement (scripts/measure_server_size.py; results in deploy/CUSTOMER-SERVER-RUNBOOK.md) agrees.
PostgreSQL: its documentation's starting points for a server that also runs the application, on SSD.
"""

# Each row leaves room for Ubuntu, Docker and the tunnel, the PDF service (its container may take 1 GB),
# the scheduled-jobs worker and the notifications process. max_connections covers every worker, plus the
# notifications process with its whole pool of 64 (tests/test_server_size.py).
SIZES = (
    {'name': '2 vCPU / 8 GB', 'cpus': 2, 'memory_gib': 8, 'workers': 4, 'postgres': {
        'max_connections': '150', 'shared_buffers': '1GB', 'effective_cache_size': '3GB', 'work_mem': '16MB',
        'maintenance_work_mem': '256MB', 'autovacuum_work_mem': '128MB', 'max_wal_size': '2GB',
        'random_page_cost': '1.1', 'effective_io_concurrency': '200'}},
    {'name': '4 vCPU / 16 GB', 'cpus': 4, 'memory_gib': 16, 'workers': 8, 'postgres': {
        'max_connections': '200', 'shared_buffers': '4GB', 'effective_cache_size': '8GB', 'work_mem': '32MB',
        'maintenance_work_mem': '512MB', 'autovacuum_work_mem': '256MB', 'max_wal_size': '4GB',
        'random_page_cost': '1.1', 'effective_io_concurrency': '200'}},
)
# A machine sold as 16 GB reports a little less (the kernel keeps some): 90% still counts as 16.
MEMORY_TOLERANCE = 0.9


def for_server(cpus, memory_kib):
    """The largest row this server has both the CPUs and the memory for, or None below the smallest."""
    fitting = [size for size in SIZES
               if cpus >= size['cpus'] and memory_kib >= size['memory_gib'] * MEMORY_TOLERANCE * 1024 * 1024]
    return fitting[-1] if fitting else None
