# JAKH Form, Screen, Report and Automation Builders

Independent LGPL-3 Community addon. No Enterprise Studio code or assets are used.
This is a deliberately bounded customization tool, not full Studio equivalence.

Settings administrators open **Studio → Form Designer / Report Builder /
Automation Builder / Screen Builder**; Studio's landing page explains each tool in one line. Native
model, record, field and company permissions remain authoritative. Being a Settings administrator
does not grant financial access.

R44 (18 November 2026) adds English/Arabic labels, help and defaults, files, placement inside original
tabs or after original fields, "show in lists" and "add to search filters", renaming/hiding/limiting
original fields a business rule does not need, a read-only preview on a real record, a leave warning,
and screen statuses, numbers, kanban and calendar views and search on every field. See
docs/JAKH-DESIGNER.md for the full behaviour and what is protected.

## Forms

Twelve supported forms: seven JAKH forms— tender studies, contracts, purchase requests, owner
certificates, WBS, controlled documents, quality/HSE—plus native sales orders, purchase orders, projects, opportunities,
and invoices/journal entries. The original form stays
intact. Drag fields, sections and tabs into additional form space; keyboard users
have move arrows and section selectors. Optional text, long text, checkbox,
integer, decimal, date and date-time fields are supported, and three more:

- **Dropdown:** 1 to 30 choices, each with a stable lowercase value and a label.
- **Link:** a choice of one existing record of a reviewed type (contacts, users,
  projects, products, WBS items, cost codes, locations) that is installed and
  readable; no quick-create from the form.
- **Amount:** a monetary field in the form's own currency field (`currency_id` or
  `company_currency_id`); offered only on forms that have one.

Any added field can be shown only when a condition holds (**Show: Only when…**) and made
required always or only when a condition holds (**Required**). A condition looks at one other
added field of the same design, or at the form's status where the form shows one:

- dropdowns, text and dates: is, is not, is filled in, is empty;
- links: is filled in, is empty; checkboxes: is Yes or No;
- numbers and amounts: is, is not; status: is or is not one of the form's own steps.

A field cannot depend on itself, and an internal field cannot depend on a financial one.
Conditions become the native view's `invisible` and `required` expressions; no free-form
expression is accepted, and they can change in later drafts. As in Odoo, a condition applies
in the form: imports and other programs are not checked against it.

New fields can be restricted to the existing financial-data role. Published types,
access groups, dropdown choices and link targets are immutable. There is no arbitrary XML, Python, method, security or approval
editor and no removal/reordering of original business controls.

Save a draft, inspect its blank layout preview, then explicitly confirm the
customer-database scope and publish. Native inherited views and manual fields
are created transactionally. Publication history is immutable. Revert/restore
changes view activation and retains custom field definitions and stored values.
Custom layouts apply across the customer database, not to just one company.

XML export contains inherited-view and manual-field definitions, including field
access groups and copy behavior. It contains no business records. An administrator
must review and package an export before applying it to another installation;
there is no arbitrary XML import button. Use the same metadata identity when
maintaining an exported addon, and test upgrades in isolation.

## Custom screens

**Screen Builder** makes a new kind of record (for example site visitors or toolbox talks) with
its own list, form and menu. A screen is a native custom record type (`x_jakh_s<id>`) with a
title, a company and an archive flag, and the chatter for notes, attachments and to-dos. Its fields are
added in Form Designer like any supported form ("Design its form"): every field type there and
show/require conditions apply; amounts are not offered (a screen has no currency of its own).

- **Menu:** Custom screens (a new JAKH menu, shown only when someone can open a screen in it),
  Quality, HSE & Specifications, Tender & BOQ or Reports: menus that open no screen of their
  own, so a new child never hides a direct link. People also need access to that menu.
- **Access:** for each reviewed JAKH role (or all internal users), whether it can open the
  screen and whether it can add and change records; editing implies opening, at least one role
  adds records, and the read-only auditor only reads. Settings administrators can always open
  it. Nobody deletes: records are archived. One restriction keeps every record inside the
  person's companies; each record belongs to one company, set from the current company.
- **List:** the record title, then up to 8 published fields of its form, in the chosen order;
  financial-only fields show only to the financial data role.

Save a draft, confirm the customer-database scope and publish; publishing again applies a new
name, title label, menu, access or columns. Hiding a screen removes its menu only: records,
access and history stay. History is immutable. A screen is never deleted here, and its record
type never changes. Report Builder and Automation Builder list custom screens under their own
heading (see below). XML export covers the supported business forms only, and Excel import
does not cover custom screens (list export does, like every list).

## Reports

Select a supported business form or a published custom screen, one permitted company, up to 12 accessible scalar
columns, their order, a grouping column and up to eight AND filters. Saved report
definitions are owner-private and company-scoped. Live preview reads at most 200
permitted records; Excel, CSV and printable HTML read at most 1,000 and disclose
truncation. Excel writes numbers, dates and Yes/No as typed cells, text only as
text (never a formula), a currency column beside each amount and an About sheet.
Excel and CSV exports are recorded in Business Audit. Previews and HTML use localized numbers, dates and Yes/No values.
Every monetary value shows the currency from that field's native currency
dependency on that record, including foreign versus company-currency amounts.
CSV retains raw machine values and adds an explicit adjacent currency-code
column for each monetary column. CSV neutralizes spreadsheet formula strings
in cells and headers. Existing financial
field groups are honored through native fields_get and ORM reads. Relational,
HTML, binary and code fields are excluded. This is a tabular operational report
builder, not a financial-statement or pixel-perfect report designer.
Technical chatter, decoration, access-token and process-counter fields are
excluded from the field picker. Created/updated dates and business fields remain.
HTML printing uses its own basic layout and does not configure company branding.

PDF is gated in both the public action and native rendering path until this
specific runtime is accepted. The UI exposes PDF only if an administrator has
recorded `jakh_designer.pdf_accepted=true` after successful bilingual native PDF
validation. HTML print and CSV do not depend on that acceptance flag.

## Automations

Rules are disabled when saved. Explicit enable creates an individual five-minute
schedule whose execution user is the same administrator who owns the rule.
There is no shared root or service-user schedule. Disable stops that schedule.
Native permissions and workflow locks can block an action; a safe audit category
is retained without exception messages or confidential record values.

Triggers: records created after enable; changes to an accessible scalar field;
an accessible date/date-time becoming due. Changed-field rules establish a
baseline on every enable. Polling observes the latest value, not every intermediate
edit between polls. Date triggers deliver once per record/date value, including
existing due records after enable. Receipts prevent duplicate processing. Blocked
receipts are retained rather than retried automatically.

Actions: schedule a native to-do for the rule owner, or update one accessible,
designer-created optional field through native write controls. On a custom screen both actions
change the record, and Settings administrators only read a screen: a rule there is saved and
enabled only by an owner who also holds one of the screen's editing roles. A rule whose checks
no longer pass when it runs (for example a field or that editing role was taken away) pauses
itself and shows why; enable it again after the cause is fixed. Accounting record
updates are excluded; accounting forms/reports retain native access controls. No mail transport,
posting, payment, approval, arbitrary method, deletion or permission actions.
There are no arbitrary conditions or multi-step flows. First-version bounds are
25 enabled rules per administrator and 1,000 accessible records per model/company.
Oversized candidate sets pause the rule. Rule definitions are immutable: disable
an old rule and create a reviewed replacement. Existing actions are not undone
when a rule is disabled. Activity creation may invoke native notifications;
customer mail configuration remains separately governed.

## Verification

Portable:

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p test_designer_schema.py
node tests/test_designer_frontend.mjs
```

Native tagged tests require a NEW marked isolated acceptance database, with no
live/customer data or transports. Install/update `jakh_designer` and run
`--test-tags jakh_designer --stop-after-init`. Portable tests and syntax checks
do not establish native OWL, ORM, bilingual PDF or production acceptance.

Official design references (documentation only):
- https://raw.githubusercontent.com/odoo/documentation/20.0/content/applications/studio.rst
- https://raw.githubusercontent.com/odoo/documentation/20.0/content/applications/studio/views.rst
- https://raw.githubusercontent.com/odoo/odoo/20.0/odoo/addons/base/models/ir_model.py
- https://raw.githubusercontent.com/odoo/odoo/20.0/odoo/addons/base/models/ir_ui_view.py

All upstream provenance and license notices remain unchanged.
