# ERP and database settings by customer server size

`tenant.py` reads them from `deploy/release/server_size.py`: `create` starts PostgreSQL with the
server's row and `serve` starts the ERP with its workers. A new customer starts at 4 vCPU / 16 GB
(`deploy/CUSTOMER-SERVER-RUNBOOK.md`).

| Server | ERP workers | PostgreSQL memory (`shared_buffers`) | Database connections allowed |
|---|---|---|---|
| 2 vCPU / 8 GB (`e2-standard-2`) | 4 | 1 GB | 150 |
| 4 vCPU / 16 GB (`e2-standard-4`) | 8 | 4 GB | 200 |

A larger server gets the largest row until a row for it is measured; a server smaller than the
first row is refused. A release keeps the workers the system runs with. A system that shares its
server with another one, such as those on jakh.net's own server, keeps 3 workers and
PostgreSQL's defaults.

## Measurements

Measured on 30 December 2026 with invented data (200,000 tasks, 40,000 purchase orders) by
`.github/workflows/server-size.yml`, which sets a synthetic customer up with these same tools on a
disposable GitHub machine (4 vCPU / 16 GB, with the containers held to 2 CPUs and 7 GB for the
smaller size). Everyone opened or saved something every 10 seconds on average; the middle columns
are their response times (median, and what the slowest 5% take at least) while a few others
exported 3,000 tasks again and again. The last column is 32 clients that never pause, no exports:

| Server and settings | Users, exporting | Median | Slowest 5% | Most actions per second |
|---|---|---|---|---|
| 2 vCPU, 3 workers, PostgreSQL defaults | 50, 3 | 408 ms | 929 ms | 26 |
| 2 vCPU, 4 workers, its row | 50, 3 | 124 ms | 651 ms | 27 |
| 4 vCPU, 3 workers, PostgreSQL defaults | 100, 5 | 530 ms | 1,022 ms | 49 |
| 4 vCPU, 8 workers, its row | 100, 5 | 89 ms | 392 ms | 52 |

Without exports all settings answer alike (median about 40 ms): extra workers keep the ERP quick
while others run something long, they do not raise the total. The ERP, PostgreSQL and the PDF
service together used at most 2.4 GB, and the ERP at most 73 database connections. Not
measured: Google's own processors and disk, a database larger than memory, real customer data.
Start the workflow again (Actions, "Server size measurement") before changing or adding a row.

## When a server changes size

Changing an existing server's machine type does not change these settings: they are chosen once,
at `create`. There is no stage yet that applies a new size to a running system.
