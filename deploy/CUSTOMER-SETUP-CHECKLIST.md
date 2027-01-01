# Setting up a new customer's company

Written 29 December 2026. Use it after the server and the empty database are ready (`CUSTOMER-SERVER-RUNBOOK.md`)
and before the go-live decision (`CUSTOMER-ONBOARDING.md`, section 4). Each customer has a separate private
database. It has the same version and apps as the demonstration, and no sample data. Never copy the demonstration
database for a customer.

Work from top to bottom. Each part needs what the part before it created. Write the date and the person beside each
line. The menu names below are the English ones.

## 1. Company and access

- [ ] Legal name, address, currency, time zone, logo and tax number, as the customer gave them in writing
- [ ] Languages: English, Arabic or both, and the default for new users
- [ ] One owner account for the customer. The JAKH support account is agreed in the contract
- [ ] Users, each with one designation (Settings & administration > Users & access)
- [ ] At least two people for every decision that needs a second person:

| Work | First person | Second person |
|---|---|---|
| Quality check of goods | Receives the goods | Checks them |
| Standard design | Submits | Approves |
| Payroll | HR Manager prepares | Another HR Manager approves |
| Stock kept for a project | Asks for the release | Approves it |
| Supplier bill or client invoice | Prepares | Finance posts |

A company with one person in a role must know this before it starts. The system refuses, it does not warn.

## 2. Finance

- [ ] Chart of accounts and taxes, reviewed by the customer's adviser
- [ ] Journals: sales, purchase, bank, cash, general, payroll
- [ ] An expense account on the scrap location. Without it, scrapped stock has no cost account
- [ ] Accounts for retention, advances and work in progress
- [ ] Opening balances agreed with the customer's accountant, and the lock date
- [ ] An approver for the expenses of each employee. A claim without one waits for the people who review all expenses

## 3. Projects and buying

- [ ] Cost codes, disciplines and locations
- [ ] Approval rules with their amounts, tested with one small and one large request
- [ ] Clients, suppliers and subcontractors, without duplicates
- [ ] Open projects with contract, work breakdown and budget
- [ ] Open purchase orders and unpaid bills

## 4. Stores and quality

- [ ] Stores and places: checking area, quarantine, shelves, waste
- [ ] Put-away rules for the main products
- [ ] Opening stock, counted by two people, with lots where they are used
- [ ] Decide whether stock is kept for one project. This is off until the customer turns it on
- [ ] Quality control points. A new database has one simple example for deliveries. Change it to the customer's own questions
- [ ] Limits for measurements, entered by the customer's engineer. JAKH does not suggest them
- [ ] Measuring tools with their certificate and next calibration date

## 5. Workshop, only if the customer makes its own items

- [ ] Work centres with their hours and hourly cost, given by Finance
- [ ] Standard designs with the way each product is made: engineer to order, make to order or make to stock
- [ ] Lowest and highest stock for the items kept on the shelf. Start with a few items
- [ ] Moulds and tools with the uses so far and the next service
- [ ] Curing schedules and strength limits, entered and approved by the responsible engineer
- [ ] Printed labels for the work centres, moulds and lots
- [ ] One day with two real operators at the workshop screen before everyone uses it
- [ ] The waste carrier and its permit, checked against the rules of the municipality

## 6. People

- [ ] Employees with contract, job, manager and document dates
- [ ] Working time, public holidays and leave balances
- [ ] Wages, allowances and the day on which wages are due
- [ ] Camps, beds and bus seats, if used
- [ ] Payroll, wage files and gratuity rules reviewed by the customer's adviser before the first real run

## 7. Before the first working day

- [ ] One full example for each role, done by the person who will do the work, then removed or closed
- [ ] The short guide for each role handed over (`docs/walkthrough/en/guide-roles.md`, `docs/walkthrough/ar/guide-roles.md`)
- [ ] Two hours of training for each role, about one week before the start
- [ ] Health check opened (Reports > Audit & data quality > Health Check) and every finding fixed or accepted with a reason
- [ ] Backup done and restored once as a test, see below

## Backup and restore schedule

| When | What | Who | Evidence |
|---|---|---|---|
| Every night | Backup of database and files to a separate place | Automatic | Backup receipt. A missing one raises an alert |
| Every month | The newest backup is restored on its own and checked | Automatic | Message with the restored backup, users and companies |
| Every three months | A person opens a restored copy, signs in, and compares ten records and the trial balance with the live system | JAKH with the customer | Signed note with the date and the differences |
| Before every update | Backup, then a rehearsal of the update on a copy | JAKH | Rehearsal receipt |
| Within 7 days before the first working day | Restore test of the latest backup | JAKH | Receipt in the go-live file |
| Once before the first working day | The latest backup is put back into the customer's own system (`tenant.py restore`), then undone | JAKH | Both receipts, with the time each took |

The nightly backup and the monthly restore test are the timers that `deploy/offsite/jakh_backup.py` installs. They
work for a customer only after that customer's own install, first backup and first restore test have passed. The
schedule is a plan, not a promise of a recovery time. A recovery time may be promised only after it was measured on
that customer's server.
