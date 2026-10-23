# JAKH Designer

JAKH Designer is an independent LGPL addon for controlled form customization,
operational reports and polling automations. It does not include Enterprise
Studio code. Open its three tools under **Administration** in the existing
Modules column. A Settings administrator also needs ordinary access to the
underlying model and company.

## Forms

The reviewed forms are opportunities, sales orders, purchase orders, projects,
invoices/journal entries, tender studies, project contracts, purchase requests,
client certificates, WBS, controlled documents and Quality/HSE cases.

Choose a form, open its design and add optional text, multiline text, number,
integer, checkbox, date or date/time fields. Drag fields, sections and tabs to
reorder them; the move buttons and section selector provide keyboard alternatives.
Choose whether a field follows the record's existing access or additionally
requires the JAKH Financial Data role.

Save the draft and preview it before publishing. The preview contains blank
inputs and does not read or write business records. Publication adds a custom
area to the native form across this customer database, including every company.
The explicit scope checkbox is required. Original fields, required information,
smart buttons, approvals and accounting controls remain in force. Native record
locks can also prevent editing custom values on an approved record.

Publication history supports restoring an earlier layout or the original form.
Removing a field from a layout retains its stored values. Published field types
and access groups cannot be changed through the tool. XML export includes the
published field and inherited-view definitions for reviewed source maintenance.
The editor does not accept arbitrary XML, Python, relationships or permission
changes.

## Reports

Choose a supported model and one selected company, then select accessible scalar
columns, ordering, an optional grouping and bounded AND filters. Native record
and field permissions apply again when each preview or export runs. Definitions
are private to their owner and selected company.

Preview reads up to 200 records; Excel, CSV and printable HTML read at most
1,000 and show truncation when more records match. Excel keeps numbers, dates
and Yes/No as real cells, adds a currency column beside each amount and an
About sheet with the report, company, time and record count. These are operational record reports,
not a replacement for the governed posted-ledger, CVR, cash-flow or statutory
reports. Grouping arranges rows; it does not silently sum different currencies.
CSV text is protected against spreadsheet formula execution, and Excel writes
text only as text. Each Excel or CSV export is recorded in Business Audit.

Native PDF export stays disabled until the exact deployed PDF runtime has been
accepted. The native PDF route enforces the same restriction. HTML printing,
Excel and CSV remain available independently.

## Automations

Rules start disabled. A rule can observe newly created records, a watched field
whose value has changed since the previous check, or a date that has become due.
It can schedule a native activity for its owner or update an accessible,
designer-created optional field. Updating accounting entries is excluded.

Explicitly enabling a rule establishes a baseline and creates a five-minute
schedule running as that same owner in that one company. It never runs as a
root service account. Existing records are not retroactively treated as newly
created. Pausing and resuming establishes a new baseline. Manual checks use the
same permission checks and delivery receipts as scheduled checks.

Polling observes the value present when checked; it is not a log of every
intermediate edit between checks. Receipts prevent repeated delivery for an
already processed trigger. Native workflow or access restrictions can block an
action; the rule history records a safe result category.

This release limits each administrator to 25 enabled rules and each rule's
accessible model/company population to 1,000 records. Exceeding the population
limit pauses the rule. These bounds keep work predictable; extending them needs
measured acceptance. Rules cannot post invoices, approve transactions, pay,
send arbitrary code, call external webhooks or alter security.

## Verification and deployment

Run schema and frontend tests plus native tagged `jakh_designer` tests in a
stopped synthetic acceptance database. Also verify all three screens in the
actual native web client, including drag/drop, preview/publication/revert,
report printing and an owner-scoped automation. Static JavaScript tests alone
do not establish compatibility with the native template compiler.

Install the addon offline in a coordinated, backed-up release. Never run native
installation tests over retained demonstration or customer records. A source
rollback does not remove custom columns, published metadata or recorded values;
retain matched database and filestore recovery evidence.
